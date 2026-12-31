"""Bound GitHub reads and clone without checking out a worktree."""

import http.client
import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
import shutil
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
from threading import Thread
from time import monotonic, sleep
from urllib.parse import urlencode

from .directory import repository_name

API_BYTES = 2 * 1024 * 1024
CLONE_BYTES = 32 * 1024 * 1024


class Incomplete(Exception):
    pass


class NotFound(Incomplete):
    pass


def bounded(operation, timeout):
    """Return by the deadline even when the system resolver stalls."""
    result = Queue(maxsize=1)

    def work():
        try:
            result.put((operation(), None))
        except (http.client.HTTPException, OSError, ValueError, RecursionError, Incomplete) as error:
            result.put((None, error if isinstance(error, Incomplete) else Incomplete("api_failure")))

    Thread(target=work, daemon=True).start()
    try:
        value, error = result.get(timeout=timeout)
    except Empty:
        raise Incomplete("timeout") from None
    if error:
        raise error
    return value


def _volatile(path):
    """Check the actual Linux mount containing a scratch directory."""
    path = path.resolve()
    best = (0, "")
    try:
        for line in Path("/proc/self/mountinfo").read_text().splitlines():
            mount, _, kind = line.partition(" - ")
            mount_path = Path(re.sub(r"\\([0-7]{3})", lambda match: chr(int(match[1], 8)), mount.split()[4]))
            if path.is_relative_to(mount_path) and len(mount_path.parts) >= best[0]:
                best = (len(mount_path.parts), kind.split()[0])
    except OSError:
        return False
    return best[1] in {"tmpfs", "ramfs"}


def _limited_command(command, file_bytes):
    setup = """import os, resource, sys
limit = int(sys.argv[1])
resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2, 768 * 1024**2))
os.execv(sys.argv[2], sys.argv[2:])
"""
    return [sys.executable, "-I", "-c", setup, str(file_bytes), *command]


class Transport:
    def workspace(self):
        for root in (Path(gettempdir()), Path("/dev/shm")):
            if _volatile(root):
                try:
                    return TemporaryDirectory(prefix="bonus-clone-", dir=root)
                except OSError:
                    continue
        raise Incomplete("volatile_storage_unavailable")

    def get(self, path, params, timeout):
        if not re.fullmatch(r"/(?:repos/[A-Za-z0-9_./-]+|user/[1-9][0-9]*|search/repositories)", path) or ".." in path.split("/"):
            raise Incomplete("invalid_api_path")
        return bounded(lambda: self._get(path, params, timeout), timeout)

    def query(self, text, variables, timeout):
        """One read-only GraphQL query. GitHub answers these only with a token."""
        if not os.environ.get("BONUS_GITHUB_TOKEN"):
            raise Incomplete("token_needed")
        if not text.startswith("query") or re.search(r"\b(?:mutation|subscription)\b", re.sub(r'"[^"]*"', '""', text)):
            raise Incomplete("invalid_api_path")
        body = json.dumps({"query": text, "variables": variables}).encode()
        return bounded(lambda: self._get("/graphql", {}, timeout, body), timeout)[0]

    def _get(self, path, params, timeout, body=None):
        headers = {"User-Agent": "Python", "Accept": "application/vnd.github+json",
                   "X-GitHub-Api-Version": "2026-03-10"}
        token = os.environ.get("BONUS_GITHUB_TOKEN")
        if token:
            if not re.fullmatch(r"[A-Za-z0-9_]+", token):
                raise Incomplete("invalid_token")
            headers["Authorization"] = "Bearer " + token
        connection = http.client.HTTPSConnection("api.github.com", timeout=timeout)
        try:
            query = "?" + urlencode(params) if params else ""
            connection.request("POST" if body else "GET", path + query, body=body, headers=headers)
            reply = connection.getresponse()
            if reply.status == 404:
                raise NotFound("not_found")
            if reply.status in {403, 429}:
                raise Incomplete("rate_limit")
            if reply.status != 200:
                raise Incomplete("api_failure")
            if reply.getheader("Content-Encoding", "identity") != "identity":
                raise Incomplete("unexpected_encoding")
            length = reply.getheader("Content-Length")
            if length is not None and int(length) > API_BYTES:
                raise Incomplete("api_size_limit")
            data = bytearray()
            deadline = monotonic() + timeout
            while chunk := reply.read1(min(65536, API_BYTES + 1 - len(data))):
                data.extend(chunk)
                if len(data) > API_BYTES:
                    raise Incomplete("api_size_limit")
                if monotonic() >= deadline:
                    raise Incomplete("timeout")
            if length is not None and len(data) != int(length):
                raise Incomplete("truncated_api_response")
            return json.loads(data), bool(re.search(r';\s*rel="next"', reply.getheader("Link", "")))
        finally:
            connection.close()

    def clone(self, repo, destination, timeout):
        if not repository_name(repo):
            raise Incomplete("invalid_repository")
        git = shutil.which("git")
        if not git:
            raise Incomplete("git_unavailable")
        env = {"PATH": os.defpath, "LC_ALL": "C", "HOME": str(destination.parent),
               "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull,
               "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1", "GIT_ATTR_NOSYSTEM": "1"}
        command = [git, "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
                   "-c", "http.followRedirects=false", "-c", f"core.hooksPath={os.devnull}",
                   "-c", "gc.auto=0", "-c", "fetch.fsckObjects=true", "-c", "fetch.unpackLimit=1",
                   "-c", "pack.threads=1", "clone", "--bare",
                   "--single-branch", "--no-tags", "--no-recurse-submodules", "--template=",
                   "--", f"https://github.com/{repo}.git", str(destination)]
        deadline = monotonic() + timeout
        try:
            with subprocess.Popen(_limited_command(command, CLONE_BYTES), env=env,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, start_new_session=True) as process:
                try:
                    while True:
                        status = process.poll()
                        packs = destination / "objects" / "pack"
                        total = sum(item.stat().st_size for item in packs.iterdir()) if packs.is_dir() else 0
                        if total > CLONE_BYTES:
                            raise Incomplete("clone_size_limit")
                        if monotonic() >= deadline:
                            raise Incomplete("timeout")
                        if status is not None:
                            if status:
                                raise Incomplete("clone_failed")
                            return
                        sleep(0.025)
                finally:
                    if process.poll() is None:
                        os.killpg(process.pid, signal.SIGKILL)
        except OSError:
            raise Incomplete("clone_failed") from None


class GitHub:
    def __init__(self, transport):
        self.transport = transport
        self.calls = 0
        self.deadline = monotonic() + 119

    def seconds(self, cap=8):
        remaining = self.deadline - monotonic()
        if remaining <= 0:
            raise Incomplete("timeout")
        return min(cap, remaining)

    def get(self, path, **params):
        timeout = self.seconds()
        if self.calls >= 50:
            raise Incomplete("api_call_limit")
        self.calls += 1
        return self.transport.get(path, {key: str(value) for key, value in params.items()}, timeout)

    def graph(self, text, **variables):
        """The data of one GraphQL query. Counts as one call."""
        timeout = self.seconds(15)
        if self.calls >= 50:
            raise Incomplete("api_call_limit")
        self.calls += 1
        reply = self.transport.query(text, variables, timeout)
        if not isinstance(reply, dict) or not isinstance(reply.get("data"), dict):
            limited = isinstance(reply, dict) and any("RATE" in str(error.get("type", "")) for error in reply.get("errors") or [] if isinstance(error, dict))
            raise Incomplete("rate_limit" if limited else "invalid_api_response")
        return reply["data"]

    def authors(self, repo, shas):
        """{sha: (account id, author date, committer date)} for up to 100 commits in one call."""
        owner, name = repo.split("/")
        fields = " ".join(f'c{number}: object(oid: "{sha}") {{ ... on Commit {{ authoredDate committedDate author {{ user {{ databaseId }} }} }} }}'
                          for number, sha in enumerate(shas))
        found = self.graph(f"query($owner: String!, $name: String!) {{ repository(owner: $owner, name: $name) {{ {fields} }} }}",
                           owner=owner, name=name).get("repository")
        if not isinstance(found, dict):
            raise Incomplete("invalid_api_response")
        out = {}
        for number, sha in enumerate(shas):
            commit = found.get(f"c{number}") or {}
            user = (commit.get("author") or {}).get("user") or {}
            out[sha] = (user.get("databaseId"), commit.get("authoredDate"), commit.get("committedDate"))
        return out

    def object(self, path, **params):
        item, more = self.get(path, **params)
        if more and not params or not isinstance(item, dict):
            raise Incomplete("invalid_api_response")
        return item

    def pages(self, path, *, pages=2, size=30, whole=True, **params):
        """Items of a list. `whole`: a list that goes on after the last page is an error, not a shorter list."""
        for page in range(1, pages + 1):
            items, more = self.get(path, page=page, per_page=size, **params)
            if not isinstance(items, list) or len(items) > size or not all(isinstance(item, dict) for item in items):
                raise Incomplete("invalid_api_response")
            yield from items
            if not more:
                return
        if whole:
            raise Incomplete("page_limit")

    def workspace(self):
        return self.transport.workspace()

    def clone(self, repo, destination: Path):
        self.transport.clone(repo, destination, self.seconds(20))
