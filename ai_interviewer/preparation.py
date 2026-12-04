"""Read résumé projects and match them to the harness's repository identifiers."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import re
from urllib.parse import urlsplit


_LINK = re.compile(
    r'\[(?P<label>[^\[\]\n]+)\]\((?P<markdown>https?://(?:[^\s<>()"`]|\([^\s<>()"`]*\))+)\)'
    r'|<(?P<autolink>https?://[^\s<>]+)>|(?P<bare>https?://[^\s<>"`]+)', re.IGNORECASE,
)
_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
_CLAIM = re.compile(r"^[-*•]\s+(.+)$")
_PROJECT_SECTIONS = {"projects", "personal projects", "selected projects", "technical projects"}
_OTHER_SECTIONS = {
    "achievements", "activities", "awards", "certifications", "education", "experience", "interests",
    "publications", "skills", "technical skills", "volunteer experience", "work experience",
}
_ESCAPE = re.compile(r"%([0-9a-fA-F]{2})")
_UNRESERVED = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._~")
_NORMALIZATION_RULES = ("scheme_case", "host_case", "default_port", "percent_unreserved")


@dataclass(frozen=True)
class ResumeClaim:
    text: str
    quote: str


@dataclass(frozen=True)
class ProjectMatch:
    name: str
    claims: tuple[ResumeClaim, ...]
    urls: tuple[str, ...]
    repo: str | None = None
    match_reason: str = "unmatched"
    normalizations: tuple[str, ...] = ()
    possible_repo: str | None = None


@dataclass
class _ResumeProject:
    name: str
    urls: list[str] = field(default_factory=list)
    claim_lines: list[list[str]] = field(default_factory=list)

    def claims(self) -> tuple[ResumeClaim, ...]:
        claims = []
        for lines in self.claim_lines:
            content = _CLAIM.fullmatch(lines[0].strip()).group(1)
            text = " ".join([content, *(line.strip() for line in lines[1:])])
            claims.append(ResumeClaim(text, "".join(lines).rstrip("\r\n")))
        return tuple(claims)


def _resume_projects(resume: str) -> list[_ResumeProject]:
    projects: list[_ResumeProject] = []
    project = None
    section_level = None
    claim_indent = None
    for raw in resume.splitlines(keepends=True):
        line = raw.strip()
        heading = _HEADING.fullmatch(line)
        title = heading.group(2).strip() if heading else line
        label = title.strip("*_ ").rstrip(":").casefold()
        if label in _PROJECT_SECTIONS:
            section_level = len(heading.group(1)) if heading else 0
            continue
        if section_level is None:
            continue
        if label in _OTHER_SECTIONS or (heading and section_level and len(heading.group(1)) <= section_level):
            break
        if not line:
            claim_indent = None
            continue

        matches = tuple(_LINK.finditer(title))
        links = [match.group("markdown") or match.group("autolink") or match.group("bare") for match in matches]
        indent = len(raw) - len(raw.lstrip())
        if project is not None and _CLAIM.fullmatch(line):
            project.claim_lines.append([raw])
            project.urls.extend(links)
            claim_indent = indent
            continue
        if project is not None and claim_indent is not None and indent > claim_indent and not heading:
            project.claim_lines[-1].append(raw)
            project.urls.extend(links)
            continue

        claim_indent = None
        if links:
            title = _LINK.sub("", title).strip()
            if not title and (heading or project is None):
                title = matches[0].group("label") or ""
        if title:
            name = re.split(r"\s+[-–—|]\s+", title, maxsplit=1)[0].strip("*_ ")
            project = _ResumeProject(name)
            projects.append(project)
        if project is not None:
            project.urls.extend(links)
    return projects


def _normalize_path(path: str) -> str:
    def unescape(match: re.Match) -> str:
        character = chr(int(match.group(1), 16))
        return character if character in _UNRESERVED else match.group(0)

    segments = []
    for segment in path.split("/"):
        decoded = _ESCAPE.sub(unescape, segment)
        segments.append(segment if decoded in {".", ".."} else decoded)
    return "/".join(segments)


def _url_parts(url: str) -> tuple[tuple[str, ...], tuple[str, ...]] | None:
    """Return comparable and original components without fetching the URL."""
    if any(character.isspace() or ord(character) < 32 for character in url):
        return None
    try:
        parsed = urlsplit(url)
        port_number = parsed.port
    except ValueError:
        return None
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username is not None:
        return None

    authority = parsed.netloc
    if authority.startswith("["):
        host, _, port_text = authority.partition("]")
        host += "]"
        if port_text and not port_text.startswith(":"):
            return None
    else:
        host, separator, port = authority.partition(":")
        port_text = separator + port
    default_port = {"http": 80, "https": 443}[parsed.scheme]
    # Keep the query and fragment delimiters, including explicit empty ones.
    suffix = url[len(url.split("#", 1)[0].split("?", 1)[0]):]
    raw = (url.split(":", 1)[0], host, port_text, parsed.path)
    key = (parsed.scheme, host.lower(), "" if port_number == default_port else port_text,
           _normalize_path(parsed.path), suffix)
    return key, raw


def _name_key(name: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", name.casefold()))


def match_projects(resume_text: str, repos: list[dict[str, str]]) -> list[ProjectMatch]:
    """Match unambiguous URL pairs in two passes, in original résumé order."""
    projects = _resume_projects(resume_text)
    exact = defaultdict(set)
    normalized = defaultdict(dict)
    names = defaultdict(set)
    for repo in repos:
        name, url = repo["name"], repo["url"]
        names[_name_key(name)].add(name)
        parts = _url_parts(url)
        if parts is not None:
            key, raw = parts
            exact[url].add(name)
            normalized[key][name] = raw

    # Count demand by link first. Many projects can reference the same ambiguous
    # link without each allocating or walking its full set of repositories.
    exact_matches = [tuple(url for url in dict.fromkeys(project.urls) if url in exact) for project in projects]
    exact_demand: Counter[str] = Counter()
    for url, count in Counter(url for options in exact_matches for url in options).items():
        for name in exact[url]:
            exact_demand[name] += count

    normalized_matches: list[dict[tuple[str, ...], list[tuple[str, ...]]]] = []
    for project, exact_options in zip(projects, exact_matches):
        options = defaultdict(list)
        if not exact_options:
            for url in dict.fromkeys(project.urls):
                parts = _url_parts(url)
                if parts is None:
                    continue
                key, raw = parts
                if key in normalized:
                    options[key].append(raw)
        normalized_matches.append(options)
    normalized_demand: Counter[str] = Counter()
    for key, count in Counter(key for options in normalized_matches for key in options).items():
        for name in normalized[key]:
            normalized_demand[name] += count

    result = []
    for project, exact_options, normalized_options in zip(projects, exact_matches, normalized_matches):
        confirmed = None
        possible = None
        reason = "unmatched"
        rules: tuple[str, ...] = ()
        if exact_options or normalized_options:
            reason = "ambiguous_url"
            if len(exact_options) == 1 and len(exact[exact_options[0]]) == 1:
                name, = exact[exact_options[0]]
                if exact_demand[name] == 1:
                    confirmed, reason = name, "exact_url"
            elif not exact_options and len(normalized_options) == 1:
                key, = normalized_options
                if len(normalized[key]) == 1:
                    (name, repo_raw), = normalized[key].items()
                    if exact_demand[name] == 0 and normalized_demand[name] == 1:
                        confirmed, reason = name, "normalized_url"
                        rules = tuple(rule for index, rule in enumerate(_NORMALIZATION_RULES)
                                      if any(raw[index] != repo_raw[index] for raw in normalized_options[key]))
        elif not project.urls:
            same_name = names.get(_name_key(project.name), ())
            if len(same_name) == 1:
                possible, = same_name
                reason = "name_only"
        result.append(ProjectMatch(project.name, project.claims(), tuple(dict.fromkeys(project.urls)),
                                   confirmed, reason, rules, possible))
    return result
