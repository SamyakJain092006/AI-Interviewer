"""Bounded, read-only access to a repository's pinned main commit."""

from dataclasses import dataclass
import math
import os
from pathlib import Path
import re
from selectors import DefaultSelector, EVENT_READ
import subprocess
from time import monotonic


_OBJECT_ID = re.compile(rb"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
_MAX_EVIDENCE_PATH_BYTES = 4096
_FILE_MODES = {b"100644", b"100755"}
_DIFF_OPTIONS = (
    "--no-color", "--no-ext-diff", "--no-textconv", "--no-relative",
    "--find-renames=50%", "-l200",
)


class GitReadError(RuntimeError):
    def __init__(self, reason: str, *, returncode: int | None = None, partial_output: bytes = b""):
        super().__init__(f"Git read failed ({reason})")
        self.reason = reason
        self.returncode = returncode
        self.partial_output = partial_output


@dataclass(frozen=True)
class GitLimits:
    max_blob_bytes: int = 256 * 1024
    max_command_bytes: int = 1024 * 1024
    max_diff_bytes: int = 256 * 1024
    timeout_seconds: float = 5.0

    def __post_init__(self):
        caps = (self.max_blob_bytes, self.max_command_bytes, self.max_diff_bytes)
        if any(type(cap) is not int or cap < 1 for cap in caps):
            raise ValueError("Git byte limits must be positive integers")
        if not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0:
            raise ValueError("Git timeout must be positive and finite")


@dataclass(frozen=True)
class SourceFile:
    repo: str
    commit: str
    path: str
    text: str

    @property
    def lines(self) -> tuple[str, ...]:
        *terminated, final = self.text.split("\n")
        return tuple(line.removesuffix("\r") for line in terminated) + ((final,) if final else ())


@dataclass(frozen=True)
class HistoryEntry:
    commit: str
    author_time: int
    committer_time: int
    changed_paths: tuple[str, ...]


@dataclass(frozen=True)
class HistoryScan:
    commits: tuple[HistoryEntry, ...]
    complete: bool
    reason: str | None = None


@dataclass(frozen=True)
class DiffExcerpt:
    repo: str
    commit: str
    paths: tuple[str, ...]
    text: str


@dataclass(frozen=True)
class _TreeEntry:
    mode: bytes
    object_id: str
    size: int | None


def _run_git(path: Path, args: tuple[str, ...], limits: GitLimits, *, max_bytes: int | None = None,
             attributes_commit: str | None = None) -> bytes:
    """Bound wall time and bytes retained even if Git keeps writing."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0",
               GIT_CEILING_DIRECTORIES=str(path.parent), GIT_ATTR_NOSYSTEM="1", LC_ALL="C")
    if attributes_commit is not None:
        env["GIT_ATTR_SOURCE"] = attributes_commit
    # A harness mount can have a different owner than the running interviewer.
    command = ("git", "--no-pager", "--no-replace-objects", "--literal-pathspecs", "-C", str(path),
               "-c", "protocol.allow=never", "-c", f"safe.directory={path}", "-c", "core.fsmonitor=false",
               "-c", "core.quotePath=true", "-c", f"core.attributesFile={os.devnull}", *args)
    cap = min(limits.max_command_bytes, max_bytes) if max_bytes is not None else limits.max_command_bytes
    deadline = monotonic() + limits.timeout_seconds
    output = bytearray()
    try:
        with subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as process:
            try:
                with DefaultSelector() as selector:
                    fd = process.stdout.fileno()
                    selector.register(fd, EVENT_READ)
                    while True:
                        remaining = deadline - monotonic()
                        if remaining <= 0 or not selector.select(remaining):
                            raise GitReadError("timeout", partial_output=bytes(output))
                        chunk = os.read(fd, min(65536, cap + 1 - len(output)))
                        if not chunk:
                            break
                        output.extend(chunk)
                        if len(output) > cap:
                            raise GitReadError("output_limit", partial_output=bytes(output[:cap]))
                status = process.wait(timeout=max(0.0, deadline - monotonic()))
                if status != 0:
                    raise GitReadError("command_failed", returncode=status)
            finally:
                if process.poll() is None:
                    process.kill()
    except subprocess.TimeoutExpired as error:
        raise GitReadError("timeout", partial_output=bytes(output)) from error
    except OSError as error:
        raise GitReadError("io_error") from error
    return bytes(output)


def _valid_source_path(path: str) -> bool:
    try:
        length = len(path.encode("utf-8"))
    except UnicodeEncodeError:
        return False
    return (length <= _MAX_EVIDENCE_PATH_BYTES and "\0" not in path
            and all(part not in ("", ".", "..") for part in path.split("/")))


def _tree_entries(path: Path, commit: str, paths: tuple[str, ...], limits: GitLimits) -> dict[str, _TreeEntry]:
    data = _run_git(path, ("ls-tree", "-l", "-z", "--full-tree", commit, "--", *paths), limits)
    entries = {}
    try:
        for record in data.rstrip(b"\0").split(b"\0") if data else ():
            meta, separator, filename = record.partition(b"\t")
            mode, _, object_id, size = meta.split()
            if not separator or not _OBJECT_ID.fullmatch(object_id):
                raise ValueError("invalid tree entry")
            entries[os.fsdecode(filename)] = _TreeEntry(mode, object_id.decode("ascii"),
                                                        None if size == b"-" else int(size))
    except ValueError as error:
        raise GitReadError("invalid_tree") from error
    return entries


def _first_parent(path: Path, commit: str, limits: GitLimits) -> str | None:
    # Read the stored parent so a shallow boundary cannot look like a root commit.
    raw = _run_git(path, ("cat-file", "commit", commit), limits)
    for line in raw.partition(b"\n\n")[0].split(b"\n"):
        if line.startswith(b"parent "):
            parent = line.removeprefix(b"parent ")
            if not _OBJECT_ID.fullmatch(parent):
                raise GitReadError("invalid_commit")
            return parent.decode("ascii")
    return None


def _commits_from_log(data: bytes) -> tuple[HistoryEntry, ...]:
    # Each formatted header starts with NUL. Git separates it from the
    # preceding record's final NUL, so raw filenames can contain whitespace.
    if not data.startswith(b"\0"):
        raise GitReadError("invalid_history")
    commits = []
    try:
        for record in data[1:].split(b"\0\0"):
            commit, author, committer, *changes = record.rstrip(b"\0").split(b"\0")
            if not _OBJECT_ID.fullmatch(commit):
                raise ValueError("invalid history object ID")
            paths = []
            fields = iter(changes)
            for status in fields:
                kind = status.lstrip(b"\n")[:1]
                if kind not in {b"A", b"C", b"D", b"M", b"R", b"T", b"U", b"X", b"B"}:
                    raise ValueError("invalid change status")
                paths.append(os.fsdecode(next(fields)))
                if kind in {b"C", b"R"}:
                    paths.append(os.fsdecode(next(fields)))
            commits.append(HistoryEntry(commit.decode("ascii"), int(author), int(committer),
                                        tuple(dict.fromkeys(paths))))
    except (ValueError, StopIteration) as error:
        raise GitReadError("invalid_history") from error
    return tuple(commits)


@dataclass(frozen=True)
class Snapshot:
    repo: str
    path: Path
    commit: str
    limits: GitLimits
    shallow: bool

    def read_source(self, path: str) -> SourceFile | None:
        if not _valid_source_path(path):
            return None
        entry = _tree_entries(self.path, self.commit, (path,), self.limits).get(path)
        if entry is None or entry.mode not in _FILE_MODES or entry.size is None:
            return None
        if entry.size > min(self.limits.max_blob_bytes, self.limits.max_command_bytes):
            return None
        content = _run_git(self.path, ("cat-file", "blob", entry.object_id), self.limits,
                           max_bytes=self.limits.max_blob_bytes)
        if b"\0" in content:
            return None
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            return None
        return SourceFile(self.repo, self.commit, path, text)

    def scan_history(self, max_commits: int) -> HistoryScan:
        if type(max_commits) is not int or max_commits < 0:
            raise ValueError("max_commits must be a nonnegative integer")
        if max_commits == 0:
            return HistoryScan((), False, "commit_limit")
        try:
            data = _run_git(self.path, (
                "log", "--topo-order", "-z", "--format=%x00%H%x00%at%x00%ct", "--name-status",
                "--root", "--no-decorate", "--no-notes", "--no-show-signature", "--diff-merges=first-parent",
                *_DIFF_OPTIONS,
                f"--max-count={max_commits + 1}", self.commit, "--",
            ), self.limits, attributes_commit=self.commit)
            commits = _commits_from_log(data)
        except GitReadError as error:
            boundary = error.partial_output.rfind(b"\0\0")
            if boundary < 1:
                return HistoryScan((), False, error.reason)
            try:
                observed = _commits_from_log(error.partial_output[:boundary + 1])[:max_commits]
            except GitReadError:
                return HistoryScan((), False, "invalid_history")
            return HistoryScan(observed, False, error.reason)
        if len(commits) > max_commits:
            return HistoryScan(commits[:max_commits], False, "commit_limit")
        if self.shallow:
            return HistoryScan(commits, False, "shallow_history")
        return HistoryScan(commits, True)

    def read_diff(self, commit: str, paths: tuple[str, ...]) -> DiffExcerpt | None:
        if (not paths or not all(_valid_source_path(path) for path in paths)
                or not _OBJECT_ID.fullmatch(commit.encode("utf-8"))):
            return None
        try:
            _run_git(self.path, ("merge-base", "--is-ancestor", commit, self.commit), self.limits)
        except GitReadError as error:
            if error.returncode == 1:
                return None
            raise
        requested = tuple(sorted(set(paths)))
        parent = _first_parent(self.path, commit, self.limits)
        after = _tree_entries(self.path, commit, requested, self.limits)
        before = _tree_entries(self.path, parent, requested, self.limits) if parent else {}
        selected = []
        remaining = self.limits.max_command_bytes
        for path in requested:
            old, new = before.get(path), after.get(path)
            if old == new:
                continue
            versions = tuple(entry for entry in (old, new) if entry is not None)
            if any(entry.mode not in _FILE_MODES or entry.size is None
                   or entry.size > self.limits.max_blob_bytes for entry in versions):
                continue
            total = sum(entry.size for entry in versions if entry.size is not None)
            if total <= remaining:
                selected.append(path)
                remaining -= total
        if not selected:
            return None
        revision_args = ("diff", parent, commit) if parent else ("show", "--root", "--format=", commit)
        diff = _run_git(self.path, (
            *revision_args, "--no-notes", "--no-show-signature", "--diff-algorithm=myers",
            "--no-indent-heuristic", "--unified=3", "--full-index", "--text", "--src-prefix=a/",
            "--dst-prefix=b/", "--inter-hunk-context=0", f"-O{os.devnull}", *_DIFF_OPTIONS, "--", *selected,
        ), self.limits, max_bytes=self.limits.max_diff_bytes, attributes_commit=commit)
        if not diff or b"\0" in diff:
            return None
        try:
            text = diff.decode("utf-8")
        except UnicodeDecodeError:
            return None
        return DiffExcerpt(self.repo, commit, tuple(selected), text)


def open_snapshot(repo_name: str, path: Path, *, limits: GitLimits = GitLimits()) -> Snapshot:
    root = path.resolve()
    result = _run_git(root, ("rev-parse", "--is-shallow-repository", "--verify", "refs/heads/main^{commit}"), limits)
    shallow, _, commit = result.strip().partition(b"\n")
    if shallow not in {b"true", b"false"} or not _OBJECT_ID.fullmatch(commit):
        raise GitReadError("invalid_commit")
    return Snapshot(repo_name, root, commit.decode("ascii"), limits, shallow == b"true")
