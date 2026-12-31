"""Connect current code lines to GitHub-attributed commits."""

from dataclasses import replace
import os
from pathlib import Path
import re
from urllib.parse import quote

from ai_interviewer.assessment import requirement_links
from ai_interviewer.repository import GitLimits, GitReadError, Snapshot, _run_git

from .directory import timestamp
from .imports import own_roots, spellings
from .signals import code_lines, eligible_path, excluded_file, import_lines, language, matches
from .transport import CLONE_BYTES, Incomplete

# The newest 300 commits of the account. Lines from older ones count as uncertain, never as evidence.
COMMIT_PAGES, COMMIT_PAGE = 3, 100
FILES, SOURCE_BYTES, BLAMED_FILES = 400, 6 * 1024 * 1024, 20
BULK = (20, 3000)   # files and added lines of one commit; a policy, not a measurement
BATCH = 4   # files read before GitHub is asked once for the authors of all their cited commits
# Weaker evidence than the project itself, so these files are read last.
_ASIDE = re.compile(r"(?:^|/)(?:tests?|__tests__|spec|examples?|scripts?|benches|benchmarks?|docs?)/|(?:^|/)(?:test_|build\.rs$|setup\.py$|conftest)|[._](?:test|spec)\.", re.I)
PARTIAL = "The project was too large to read in full. A missing requirement may be in the part that was not read."
_SHA = re.compile(r"[0-9a-f]{40}\Z")
_BLAME = re.compile(rb"([0-9a-f]{40}) (\d+) (\d+)(?: \d+)?")
_NOTICE = re.compile(r"\b(?:copyright|authors?|maintainers?)\b", re.I)
_MANIFESTS = {"license", "license.md", "license.txt", "copying", "package.json", "pyproject.toml", "cargo.toml"}


def public(metadata, repo):
    name = metadata.get("full_name")
    return (isinstance(name, str) and name.casefold() == repo.casefold()
            and metadata.get("private") is False and metadata.get("visibility") == "public")


def _snapshot(api, path, repo):
    limits = GitLimits(timeout_seconds=api.seconds(5))
    head = _run_git(path, ("rev-parse", "--is-shallow-repository", "--verify", "HEAD^{commit}"), limits)
    shallow, _, sha = head.decode("ascii").strip().partition("\n")
    if shallow != "false" or not _SHA.fullmatch(sha):
        raise Incomplete("invalid_clone")
    return Snapshot(repo, path, sha, limits, False)


def _blame(api, snapshot, path, count):
    raw = _run_git(snapshot.path, ("blame", "--root", "-w", "-M", "-C", "-C", "-C", "--line-porcelain",
                                  snapshot.commit, "--", path),
                   replace(snapshot.limits, timeout_seconds=api.seconds(5)), max_bytes=1024 * 1024)
    output = []
    header = None
    origin = None
    for line in raw.split(b"\n"):
        match = _BLAME.fullmatch(line)
        if match:
            header = match
            origin = None
        elif line.startswith(b"filename "):
            origin = line[9:].decode("utf-8", errors="replace")
        elif line.startswith(b"\t"):
            if header is None or origin is None or int(header[3]) != len(output) + 1:
                raise Incomplete("invalid_blame")
            output.append((header[1].decode("ascii"), origin))
            header = None
    if len(output) != count:
        raise Incomplete("invalid_blame")
    return output


def _account_id(user):
    if isinstance(user, dict) and type(user.get("id")) is int and user.get("type") == "User":
        return user["id"]
    return None


def _commits(api, repo, account, login, revision):
    """GitHub filters by login. The numeric id of each commit is checked as well, because a login can change hands."""
    commits = {}
    for item in api.pages(f"/repos/{repo}/commits", pages=COMMIT_PAGES, size=COMMIT_PAGE, whole=False, author=login, sha=revision):
        sha = item.get("sha")
        if not isinstance(sha, str) or not _SHA.fullmatch(sha):
            raise Incomplete("invalid_commit")
        if _account_id(item.get("author")) == account:
            try:
                details = item["commit"]
                commits[sha] = (timestamp(details["author"]["date"]), timestamp(details["committer"]["date"]))
            except (KeyError, TypeError, ValueError):
                raise Incomplete("invalid_commit_date") from None
    return commits


class Authorship:
    """Which commits belong to the account.

    With a token GitHub is asked for the author of exactly the commits behind the cited lines, so the length of the history does not matter.
    Without one the newest commits of the account are listed, and older lines stay uncertain.
    """

    def __init__(self, api, repo, record, revision):
        self.api, self.repo, self.account = api, repo, record.account
        self.exact = bool(os.environ.get("BONUS_GITHUB_TOKEN")) and hasattr(api.transport, "query")
        self.own = {} if self.exact else _commits(api, repo, record.account, record.login, revision)
        self.asked = set()

    def learn(self, shas):
        if not self.exact:
            return
        new = sorted(set(shas) - self.asked)
        self.asked.update(new)
        for start in range(0, len(new), 100):
            for sha, (account, authored, committed) in self.api.authors(self.repo, new[start:start + 100]).items():
                if account == self.account:
                    try:
                        self.own[sha] = (timestamp(authored), timestamp(committed))
                    except ValueError:
                        raise Incomplete("invalid_commit_date") from None


def _bulk(api, snapshot, sha):
    """Did the commit bring in a whole project at once? Then the lines may have been written elsewhere, by somebody else."""
    raw = _run_git(snapshot.path, ("show", "--shortstat", "--format=", "--no-renames", sha), replace(snapshot.limits, timeout_seconds=api.seconds(5))).decode("ascii", "replace")
    files, added = re.search(r"(\d+) files? changed", raw), re.search(r"(\d+) insertions?", raw)
    return bool(files and added and int(files[1]) >= BULK[0] and int(added[1]) >= BULK[1])


def _merged(api, repo, sha, account):
    for item in api.pages(f"/repos/{repo}/commits/{sha}/pulls", pages=1):
        number = item.get("number")
        if type(number) is not int or number <= 0:
            raise Incomplete("invalid_pull_request")
        pull = api.object(f"/repos/{repo}/pulls/{number}")
        base = pull.get("base")
        base = base.get("repo") if isinstance(base, dict) else None
        if (pull.get("merged") is True and _account_id(pull.get("user")) == account
                and isinstance(base, dict) and str(base.get("full_name", "")).casefold() == repo.casefold()):
            try:
                timestamp(pull.get("merged_at"))
            except ValueError:
                raise Incomplete("invalid_pull_request_date") from None
            return f"https://github.com/{repo}/pull/{number}"
    return None


def _notes(commits, created, account_created):
    messages = set()
    for authored, committed in commits.values():
        if authored > committed:
            messages.add("An author date is later than its committer date.")
        if min(authored, committed) < created:
            messages.add("A commit date predates repository creation.")
        if min(authored, committed) < account_created:
            messages.add("A commit date predates account creation.")
    return messages


def _tops(snapshot, paths):
    """Names that an import of the project's own code can start with."""
    names, modules = set(), 0
    for path in sorted(paths, key=lambda path: path.count("/")):
        parts = path.split("/")
        if parts[-1].endswith((".py", ".rs", ".rb")):
            names.update(part.replace("-", "_") for part in parts[:-1])
            names.add(parts[-1].rsplit(".", 1)[0])
        elif parts[-1] == "go.mod" and modules < 10:
            modules += 1
            source = snapshot.read_source(path)
            found = re.search(r"^module\s+(\S+)", source.text, re.M) if source else None
            if found:
                names.add(found[1])
    return names - {"src", "lib", "test", "tests", "__init__", "main", "mod"}


def _mentioning(api, snapshot, wanted):
    """Files that contain a wanted name. A large project is read only in part, and this part should be the right one."""
    words = sorted({word for term in wanted if language(term) is None for word in spellings(term)})[:200]
    if not words:
        return set()
    try:
        raw = _run_git(snapshot.path, ("grep", "-l", "-z", "-i", "-I", "-F", *(part for word in words for part in ("-e", word)), snapshot.commit),
                       replace(snapshot.limits, timeout_seconds=api.seconds(5)), max_bytes=1024 * 1024)
    except GitReadError:   # git also says so when nothing is found
        return set()
    return {name.partition(":")[2] for name in raw.decode("utf-8", "replace").split("\0") if name}


def _candidates(api, snapshot, wanted, paths, login, notes, found, learn):
    # Yield literal current line numbers with ownership by blame, using the shared matcher
    # to prefer a place inside relevant code when several lines demonstrate the same thing.
    checked = [path for path in paths if eligible_path(path) or path.casefold() in _MANIFESTS]
    places = []
    tops = _tops(snapshot, paths)
    files, size = 0, 0
    mentioned = _mentioning(api, snapshot, wanted) if len(checked) > FILES // 4 else set()
    for path in sorted(checked, key=lambda path: (path.casefold() not in _MANIFESTS, path not in mentioned, bool(_ASIDE.search(path)), path)):
        if paths[path] > snapshot.limits.max_blob_bytes or files == FILES or size + paths[path] > SOURCE_BYTES:
            notes.add(PARTIAL)
            continue
        files, size = files + 1, size + paths[path]
        source = replace(snapshot, limits=replace(snapshot.limits, timeout_seconds=api.seconds(5))).read_source(path)
        if source is None:
            # Non-text regular files supply no interpretable code evidence.
            continue
        if path.casefold() in _MANIFESTS:
            if any(_NOTICE.search(line) and login.casefold() not in line.casefold() for line in source.lines[:80]):
                notes.add("A licence or package file names an author that may differ from the account.")
            continue
        lines = source.lines
        if len(lines) > 3000:
            notes.add(PARTIAL)
            continue
        excluded = excluded_file(lines)
        if excluded and excluded != "copied":
            continue
        visible = code_lines(path, source.text)
        workflow = path.startswith(".github/workflows/") and any(line.rstrip() == "jobs:" for line in visible)
        signals, roots, imports = [], own_roots(path, source.text, tops), import_lines(path, visible)
        for number, line in enumerate(visible, 1):
            api.seconds()
            signals.extend((number, term) for term in wanted
                           if matches(term, path, line, workflow=workflow, raw=lines[number - 1] if number in imports and number <= len(lines) else "", roots=roots))
        if not signals:
            continue
        if excluded == "copied":
            yield path, 0, "", "", "", False
            continue
        places.append((bool(_ASIDE.search(path)), -len({term for _, term in signals}), path, source, signals))
    # Always the file that shows most of what is still open. Blame is slow, so it stops when everything has a good place.
    blamed, places = 0, sorted(places, key=lambda place: place[:3])
    while places:
        places.sort(key=lambda place: (-len({term for _, term in place[4]} - found), place[:3]))
        chosen = [place for place in places[:BATCH] if any(term not in found for _, term in place[4])]
        if not chosen:
            return
        if blamed >= BLAMED_FILES:
            notes.add(PARTIAL)
            return
        blamed += len(chosen)
        del places[:len(chosen)]
        read = []
        for *_, path, source, signals in chosen:
            try:
                read.append((path, source, signals, _blame(api, snapshot, path, len(source.lines))))
            except GitReadError:   # one slow file says nothing about the others
                notes.add(PARTIAL)
        learn({ownership[number - 1][0] for _, _, signals, ownership in read for number, _ in signals})
        for path, source, signals, ownership in read:
            preferred = requirement_links(dict.fromkeys(wanted, "must"), [source])
            for number, term in signals:
                commit, origin = ownership[number - 1]
                hint = preferred.get(term)
                yield path, number, term, commit, origin, bool(hint and hint.first <= number <= hint.last)


def verify_repository(api, record, repo, wanted, account_created, *, accept=None, least=None):
    """Return evidence options, attribution uncertainty, eligibility, and advisory notes.

    accept: says from the file list whether the project is looked at at all. least: how many own lines a term needs.
    """
    metadata = api.object(f"/repos/{repo}")
    if not public(metadata, repo) or metadata.get("fork") is not False:
        return {}, False, False, set()
    size = metadata.get("size")
    owner = _account_id(metadata.get("owner"))
    if type(size) is not int or size < 0 or size * 1024 > CLONE_BYTES:
        raise Incomplete("clone_size_limit")
    repo_owner = metadata.get("owner")
    if not isinstance(repo_owner, dict) or type(repo_owner.get("id")) is not int:
        raise Incomplete("invalid_repository_owner")
    try:
        created = timestamp(metadata.get("created_at"))
    except ValueError:
        raise Incomplete("invalid_repository_date") from None
    options = {}
    uncertain = False
    corroboration = {}
    lines_found = {}
    bulk, in_bulk = {}, {}
    enough = set()
    with api.workspace() as folder:
        path = Path(folder) / "repository"
        api.clone(repo, path)
        try:
            snapshot = _snapshot(api, path, repo)
            authorship = Authorship(api, repo, record, snapshot.commit)
            commits, notes = authorship.own, set()
            paths, problem = replace(
                snapshot, limits=replace(snapshot.limits, timeout_seconds=api.seconds(5))).source_paths()
            if problem:
                raise Incomplete(problem)
            if accept is not None and not accept(paths):
                return {}, False, False, set()
            for file, number, term, sha, origin, preferred in _candidates(api, snapshot, wanted, paths, record.login, notes, enough, authorship.learn):
                if not number or sha not in commits or not eligible_path(origin):
                    uncertain = True
                    continue
                pull = None
                if owner != record.account:
                    if sha not in corroboration:
                        corroboration[sha] = _merged(api, repo, sha, record.account)
                    pull = corroboration[sha]
                    if pull is None:
                        uncertain = True
                        continue
                if pull is None:
                    if sha not in bulk:
                        bulk[sha] = _bulk(api, snapshot, sha)
                    if bulk[sha]:
                        uncertain = True
                        notes.add("Lines that arrived in one very large commit are not counted. They may have been written elsewhere.")
                        in_bulk.setdefault(term, []).append((file, number, sha))
                        continue
                lines_found[term] = lines_found.get(term, 0) + 1
                weight = (bool(pull), not _ASIDE.search(file), preferred)
                if preferred and lines_found[term] >= (least(term) if least else 1):
                    enough.add(term)
                if term not in options or weight > options[term][0]:
                    link = f"https://github.com/{repo}/blob/{snapshot.commit}/{quote(file)}"
                    evidence = {"file": file, "first_line": number, "last_line": number,
                                "commit": sha, "revision": snapshot.commit, "url": f"{link}#L{number}-L{number}",
                                "date": commits[sha][0].date().isoformat(),
                                "attribution": "merged_pull_request" if pull else "own_repository"}
                    if pull:
                        evidence["pull_request"] = pull
                    options[term] = (weight, evidence)
            notes |= _notes(commits, created, account_created)
        except (GitReadError, UnicodeError) as error:
            raise Incomplete("git_read_failed") from error
    for term, (_, evidence) in options.items():
        evidence["own_lines_seen"] = lines_found[term]
    if least is not None:
        options = {term: option for term, option in options.items() if lines_found[term] >= least(term)}
    for term, places in in_bulk.items():
        if term not in options and len(places) >= (least(term) if least else 1):
            file, number, sha = places[0]
            options[term] = ((-1, False, False), {
                "file": file, "first_line": number, "last_line": number, "commit": sha, "revision": snapshot.commit, "date": commits[sha][0].date().isoformat(),
                "url": f"https://github.com/{repo}/blob/{snapshot.commit}/{quote(file)}#L{number}-L{number}", "attribution": "one_very_large_commit", "own_lines_seen": len(places)})
    return options, uncertain, True, notes
