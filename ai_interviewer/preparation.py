"""Read résumé projects and match them to the harness's repository identifiers."""

from collections import Counter, defaultdict
from collections.abc import Collection
from dataclasses import dataclass, field
import os
from pathlib import Path, PurePosixPath
import re
from time import monotonic
from urllib.parse import urlsplit

from .assessment import LANGUAGES, claim_results, requirement_links
from .general_questions import FUNCTION_SUFFIXES, peripheral
from .ownership import Ownership, inspect_ownership, is_code
from .repository import DiffExcerpt, GitReadError, HistoryScan, Snapshot, SourceFile, open_snapshot
from .retrieval import SourceExcerpt
from .resume_layout import match_blocks, pdf_links
from .injection import aimed_part, for_grader
from .status_probe import StatusProbe, find_status_probe


_LINK = re.compile(
    r'\[(?P<label>[^\[\]\n]+)\]\((?P<markdown>https?://(?:[^\s<>()"`]|\([^\s<>()"`]*\))+)\)'
    r'|<(?P<autolink>https?://[^\s<>]+)>|(?P<bare>https?://[^\s<>"`]+)', re.IGNORECASE,
)
# A link line can carry a short label: "GitHub: https://...".
_LINK_LEAD = re.compile(r"(?:[A-Za-z ]{1,20}:\s*)?(?:\[|<|https?://|[\w-]+(?:\.[\w-]+)+/)", re.I)
_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
_CLAIM = re.compile(r"^[-*•–●○▪◦‣∙■➢➤]\s+(.+)$")
_PROJECT_SECTIONS = {"projects", "personal projects", "selected projects", "technical projects"}
_OTHER_SECTIONS = {
    "achievements", "activities", "awards", "certifications", "community", "education", "experience", "interests",
    "publications", "skills", "technical skills", "volunteer experience", "work experience",
    "achievements and awards", "coding profiles", "links", "profiles", "co-curricular activities", "competitive programming", "contact", "coursework", "courses",
    "declaration", "employment", "extra-curricular activities", "extracurricular activities", "extracurriculars",
    "hackathons", "hobbies", "honors", "honours", "internship", "internships", "languages", "leadership", "objective",
    "personal details", "positions of responsibility", "position of responsibility", "professional experience", "profile",
    "references", "relevant coursework", "research", "responsibilities", "scholastic achievements", "soft skills",
    "strengths", "summary", "training", "volunteering", "workshops",
}
# "Academic Projects", "KEY PROJECTS", "Projects & Open Source", "Project Experience".
_PROJECT_LABEL = re.compile(r"(?:[\w&/+-]+ ){0,4}projects(?: (?:and|&|/) (?:[\w-]+ ?){1,3}| (?:experience|work|undertaken))?"
                            r"|(?:[\w&/+-]+ ){0,2}project (?:experience|work)", re.I)
_ESCAPE = re.compile(r"%([0-9a-fA-F]{2})")
_UNRESERVED = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._~")
_NORMALIZATION_RULES = ("scheme_case", "host_case", "default_port", "percent_unreserved")
_PRIORITIES = {"requirements": "must", "must have": "must", "must-have": "must",
               "must haves": "must", "must-haves": "must", "required": "must", "required skills": "must",
               "qualifications": "must", "minimum qualifications": "must", "basic qualifications": "must",
               "what you need": "must", "what you'll need": "must", "what we are looking for": "must",
               "what we're looking for": "must", "who you are": "must", "skills required": "must",
               "nice to have": "nice", "nice-to-have": "nice", "nice to haves": "nice", "nice-to-haves": "nice",
               "good to have": "nice", "good-to-have": "nice", "preferred": "nice", "bonus": "nice", "bonus points": "nice",
               "preferred qualifications": "nice", "preferred skills": "nice"}
_NON_REQUIREMENT_SECTIONS = {"about", "about us", "about the role", "benefits", "compensation",
                             "how to apply", "responsibilities", "what we offer"}


_JOB_ITEM = re.compile(r"^(?:[-*•–●○▪◦‣∙■□➢➤➔→✓✔✅☑»›+]\ufe0f?|\(?\d{1,2}[.)]|\(?[A-Za-z][.)])\s+(.+)$")
# "Requirements: Python, SQL, Git." on one line.
_ON_ONE_LINE = re.compile(r"^(?:[-*•]\s+)?\**([A-Za-z][A-Za-z' -]{2,40}?)\**\s*:\**\s*(\S.*[^:\s])$")
_LEVEL_CELL = re.compile(r"^(?:(must)|(nice|good|bonus|preferred|optional|plus))\b.{0,12}$|^(required|mandatory|essential|yes)$", re.I)
# What a person is, and not what they can do. No question, level or rank may rest on it.
_ABOUT_PERSON = re.compile(r"\b(?:age[ds]?|years old|gender|(?:fe)?males?|m[ae]n only|wom[ae]n only|(?:un)?married|marital|religio\w+|castes?|pregnan\w+|sexual orientation|"
                           r"ethnic\w*|skin colou?r|disabilit\w+|nationality|citizen\w*|residents? of|residing in|native speakers?|"
                           r"graduate[sd]? (?:from|of) (?!an? )|alumn\w+|tier[- ]?(?:1|one) (?:college|institute|universit)\w*)\b", re.I)
_NICE_HEADING = re.compile(r"\b(?:nice|good|great)[- ]to[- ]haves?\b|\bpreferred\b|\bbonus\b|\bdesir(?:ed|able)\b|\boptional\b|\ba plus\b|\bpluses\b", re.I)
_MUST_HEADING = re.compile(r"\brequire(?:d|ments?)\b|\bqualifications?\b|\bmust[- ]haves?\b|\bessentials?\b|\bwho you are\b|\babout you\b|\byour (?:profile|skills|background)\b"
                           r"|\b(?:what|skills) (?:you|we)\b.{0,20}\b(?:need|bring|have|looking for|look for|expect)\b|\bskills?(?: (?:and|&) \w+)?$", re.I)


def _priority(label):
    """Whether a heading opens the must-haves, the nice-to-haves or something else."""
    if label in _NON_REQUIREMENT_SECTIONS or len(label.split()) > 8:
        return None
    return _PRIORITIES.get(label) or ("nice" if _NICE_HEADING.search(label) else "must" if _MUST_HEADING.search(label) else None)


def requirements(job: str) -> dict[str, str]:
    """Return concrete requirements from the lists under headings that ask for something, or from any other list when no heading does."""
    return {text: priority for text, priority in _read_requirements(job).items() if not _ABOUT_PERSON.search(text)}


def personal_lines(job: str) -> list[str]:
    """Lines of the advert that ask who the candidate is. They are left out, and the brief says so."""
    return [text for text in _read_requirements(job) if _ABOUT_PERSON.search(text)]


def _read_requirements(job: str) -> dict[str, str]:
    found = {}
    for read in (_requirements, _plain_requirements, lambda text: _requirements(text, start="must")):
        items = read(job)
        if "must" in items.values():
            return items
        found = found or items   # only nice-to-haves: the must-haves may stand in a layout that this reader does not know
    return {**{text: priority for text, priority in _spoken_requirements(job).items() if priority == "must" or not found}, **found}


_ABOUT_THEM = re.compile(r"^(?:we|our|us|at|as|across|through|join|enjoy|grab|why|great|hiring|all qualified|the opportunity)\b(?!.*\bexperience\b)|^you will be offered\b|\bequal\b.{0,20}\bopportunit"
                         r"|\b(?:insurance|paid (?:time|parental|leave)|allowance|vacation|diversity|parental leave|inclusive)\b", re.I)


_ASKS = re.compile(r"\b(?:must|need(?:s|ed)?|require[sd]?|should (?:know|have|be)|knows?|knowledge of|experience (?:with|in|of)|familiar(?:ity)? with|comfortable (?:with|in)|proficien\w+|skilled in"
                   r"|able to|can (?:write|build|test|read|design|explain)|looking for|(?:would be|is) an? (?:plus|advantage|bonus)|nice to have|ideally|preferred)\b", re.I)
_EXTRA = re.compile(r"\b(?:plus|advantage|bonus|nice to have|ideally|preferred|preferably|optional\w*)\b", re.I)


def _spoken_requirements(job: str) -> dict[str, str]:
    """The last resort, for an advert that is only prose: each sentence that asks for something."""
    text = " ".join(line.strip() for line in job.splitlines() if not line.lstrip().startswith("#"))
    return {sentence.strip(): "nice" if _EXTRA.search(sentence) else "must" for sentence in re.split(r"(?<=[.!?;])\s+", text)
            if 2 <= len(sentence.split()) <= 40 and _ASKS.search(sentence) and (not _ABOUT_THEM.search(sentence) or re.match(r"we (?:need|look|are looking|want|require)", sentence, re.I))}


def _plain_requirements(job: str) -> dict[str, str]:
    """The same for an advert without list signs: the lines between a short heading that asks for something and the next short heading."""
    items, priority, joined = {}, None, []
    for raw in [*job.splitlines(), ""]:   # a blank line ends a paragraph; without blank lines every line stands alone
        line = raw.strip()
        if joined and line and len(joined[-1]) >= 60 and re.match(r"[a-z(]", line) and not re.search(r"[.:;!?]$", joined[-1]):
            joined[-1] += " " + line   # a sentence that was wrapped
        elif line:
            joined.append(line)
    for line in joined:
        label = line.lstrip("# ").strip("*_: ").casefold()
        words = len(label.split())
        if words <= 8 and (words <= 4 or not re.search(r"[.;,]$", line)) and (found := _priority(label)):
            priority = found
        elif words <= 5 and (line.startswith("#") or line.endswith((":", "**")) or _COMPANY.search(label)) or line.startswith("#"):
            priority = None
        elif priority is not None and 2 <= words <= 60 and not _ABOUT_THEM.search(line):
            items.setdefault(line, priority)
    return items


_COMPANY = re.compile(r"\b(?:about (?:us|the (?:role|team|company|job))|benefits?|perks|compensation|salary|pay|apply|responsibilit\w+|offer|you(?:'|’)?ll do|you will do|duties|tasks|the role|day[- ]to[- ]day|process|location|hours)\b", re.I)


def _requirements(job: str, start: str | None = None) -> dict[str, str]:
    entries = []
    priority = start
    continuation_indent = None
    lines = job.splitlines()
    for number, raw in enumerate(lines):
        line = raw.strip()
        if row := _table_row(line):
            entries.append(row)
            continuation_indent = None
            continue
        if (listed := _ON_ONE_LINE.fullmatch(line)) and len(raw) - len(raw.lstrip()) < 2 and (asked := _priority(listed[1].strip().casefold())) and (
                len(items := _listed_items(listed[2])) > 1 or items and listed[1].strip().casefold() in _PRIORITIES):   # not "Travel required: none"
            entries += [(item, asked) for item in items]
            continuation_indent = None
            continue
        heading = _HEADING.fullmatch(line)
        title = heading.group(2) if heading else line
        label = title.rstrip(":").strip("*_ ").rstrip(":").strip().casefold()
        bullet = _JOB_ITEM.fullmatch(line)
        indent = len(raw) - len(raw.lstrip())
        # "What we need" with nothing behind it, and a list below.
        titled = heading or line.endswith((":", "**")) or (not re.search(r"[.;,!]$", line) and _JOB_ITEM.fullmatch(next(filter(None, map(str.strip, lines[number + 1:])), "")))
        if not bullet and (label in _PRIORITIES or titled and not (indent and not heading) and _priority(label)):
            priority = _priority(label)
            continuation_indent = None
        elif heading or (not bullet and not indent
                         and (label in _NON_REQUIREMENT_SECTIONS or line.endswith(":"))):
            priority = None if _COMPANY.search(label) else start
            continuation_indent = None
        elif bullet and priority is not None:
            entries.append((bullet.group(1), priority))
            continuation_indent = indent
        elif line and continuation_indent is not None and indent > continuation_indent:
            previous, section = entries.pop()
            entries.append((f"{previous} {line}", section))
        elif line:
            continuation_indent = None
    found = {}
    for name, priority in entries:
        found.setdefault(name, priority)
    return found


def _table_row(line: str) -> tuple[str, str] | None:
    """A requirement from a table row such as "| Python | must |"."""
    cells = [cell.strip(" *") for cell in line.strip("|").split("|")] if line.startswith("|") else []
    level = next((match for cell in cells if (match := _LEVEL_CELL.search(cell))), None)
    named = [cell for cell in cells if cell and not _LEVEL_CELL.search(cell) and re.search(r"[A-Za-z]{2}", cell)]
    return (named[0], "nice" if level[2] else "must") if level and named else None


def _listed_items(text: str) -> list[str]:
    """"Python, SQL and Git." is three requirements. A sentence stays one."""
    parts = [part.strip(" .") for part in re.split(r"[,;]\s*(?:and\s+)?|\s+and\s+(?=\S+\s*\.?$)", text) if part.strip(" .")]
    if len(parts) < 2 or any(len(part.split()) > 4 for part in parts):
        parts = [text.strip()]
    return [part for part in parts if not re.fullmatch(r"[\d+ -]*(?:years?|months?)?(?: of experience)?", part, re.I)]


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
    stack: str = ""   # the lines under the title, where a résumé names languages and tools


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


def _links(text: str, known: Collection[str] = ()) -> tuple[list[str], str, str]:
    """Return the links in a line, the line without them, and the first link's label."""
    matches = list(_LINK.finditer(text))
    links = [match.group("markdown") or match.group("autolink") or match.group("bare") for match in matches]
    rest = _LINK.sub("", text)
    # A resume can print a repository link without its scheme. Only the supplied links are trusted for that.
    for url in known:
        bare = re.compile(rf"(?<![\w/.-]){re.escape(url)}(?![\w/-])")
        if "://" not in url and bare.search(rest):
            links.append(url)
            rest = bare.sub("", rest)
    return links, rest.strip(), (matches[0].group("label") or "") if matches else ""


def _resume_projects(resume: str, known: Collection[str] = (), *, everywhere: bool = False) -> list[_ResumeProject]:
    """Read the project sections. With `everywhere`, read any block tied to one of the `known` links."""
    projects: list[_ResumeProject] = []
    project = None
    section_level = 0 if everywhere else None
    section_upper = section_has_project = False
    # After an unknown section title, only a known repository link can start a project again.
    suspended = everywhere
    claim_indent = None
    at_block_start = True
    lines = resume.splitlines(keepends=True)
    for index, raw in enumerate(lines):
        line = raw.strip()
        heading = _HEADING.fullmatch(line)
        title = heading.group(2).strip() if heading else line
        label = title.strip("*_ ").rstrip(":").casefold()
        section_title = heading is not None or title.isupper() or (at_block_start and not raw[:1].isspace())
        if not everywhere and (label in _PROJECT_SECTIONS
                               or (section_title and _PROJECT_LABEL.fullmatch(" ".join(label.split())))):
            section_level = len(heading.group(1)) if heading else 0
            section_upper, section_has_project = title.isupper(), False
            suspended = False
            project = None
            claim_indent = None
            at_block_start = True
            continue
        if section_level is None:
            continue
        if not everywhere and (label in _OTHER_SECTIONS
                               or (heading and len(heading.group(1)) <= (section_level or 2))):
            section_level = None
            continue
        if not line:
            claim_indent = None
            at_block_start = True
            continue

        links, unlinked, link_label = _links(title, known)
        next_links = _links(lines[index + 1].strip(), known) if index + 1 < len(lines) else ([], "", "")
        next_is_link = bool(next_links[0]) and _LINK_LEAD.match(lines[index + 1].strip()) is not None
        indent = len(raw) - len(raw.lstrip())
        if project is not None and _CLAIM.fullmatch(line):
            project.claim_lines.append([raw])
            project.urls.extend(links)
            claim_indent = indent
            at_block_start = False
            continue
        if project is not None and claim_indent is not None and indent > claim_indent and not heading:
            project.claim_lines[-1].append(raw)
            project.urls.extend(links)
            continue

        claim_indent = None
        tied = bool(set(links).intersection(known)
                    or (next_is_link and set(next_links[0]).intersection(known)))
        unknown_section = (section_has_project and section_upper and title.isupper() and not links and not next_is_link and at_block_start
                           and not _CLAIM.fullmatch(line) and not re.search(r"\s[-–—|]\s", title))
        if (suspended or unknown_section) and not tied:
            project, suspended, at_block_start = None, True, False
            continue
        if everywhere and project is not None and at_block_start and not tied:
            project, at_block_start = None, False
            continue
        suspended = everywhere
        if links:
            title = unlinked
            if not title and (heading or project is None):
                title = link_label
        parts = re.split(r"\s+[-–—|]\s+", title, maxsplit=1)
        plain_title = (not indent and not title.endswith((".", "!", "?", ":", ";"))
                       and (at_block_start or next_is_link or len(parts) > 1))
        if (title and not _CLAIM.fullmatch(line)
                and (heading or project is None or plain_title or (links and next_is_link))):
            name = parts[0].strip("*_ ")
            project = _ResumeProject(name)
            projects.append(project)
            section_has_project = True
        if project is not None:
            project.urls.extend(links)
        at_block_start = False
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


def match_projects(resume_text: str, repos: list[dict[str, str]], links: Collection[str] | None = None) -> list[ProjectMatch]:
    """Match projects to repositories. `links`: the link targets of the résumé PDF, when it is at hand.

    The strict reader of printed links comes first. The reader for other layouts replaces it only if it confirms more.
    """
    strict = _match_printed_links(resume_text, repos)
    confirmed = sum(project.repo is not None for project in strict)
    if links is None or confirmed == len(repos):
        return strict
    laid_out = match_blocks(resume_text, repos, links)
    if sum(repo is not None for _, repo, _ in laid_out) <= confirmed:
        return strict
    urls = {repo["name"]: repo["url"] for repo in repos}
    return [ProjectMatch(block.name if block else repo,
                         tuple(ResumeClaim(text, quote) for text, quote in block.claims) if block else (),
                         (urls[repo],) if repo else (), repo, reason,
                         stack=block.stack if block else "") for block, repo, reason in laid_out]


def _match_printed_links(resume_text: str, repos: list[dict[str, str]]) -> list[ProjectMatch]:
    """Match unambiguous URL pairs in two passes, in original résumé order."""
    known = [repo["url"] for repo in repos if repo["url"].strip()]
    projects = _resume_projects(resume_text, known)
    # A supplied repository whose link is in the resume, outside every section we recognised, is still a project.
    listed = {url for project in projects for url in project.urls}
    missed = [url for url in known if url in resume_text and url not in listed]
    if missed:
        projects += [project for project in _resume_projects(resume_text, missed, everywhere=True)
                     if set(project.urls).intersection(missed)]
    exact = defaultdict(set)
    normalized = defaultdict(dict)
    names = defaultdict(set)
    for repo in repos:
        name, url = repo["name"], repo["url"]
        names[_name_key(name)].add(name)
        parts = _url_parts(url)
        if url.strip():
            exact[url].add(name)
        if parts is not None:
            key, raw = parts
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


# The corpus is scoped independently for each matched repository. A capped
# repository cannot consume the bytes or file reads allotted to its neighbors.
_MAX_SOURCE_FILES = 200
_MAX_SOURCE_BYTES = 4 * 1024 * 1024
_MAX_READ_SECONDS = 30
_MAX_HISTORY_COMMITS = 256
_MAX_PATCH_PATHS = 8
_SOURCE_SUFFIXES = {*FUNCTION_SUFFIXES, ".rb", ".kt", ".md", ".txt", ".toml",
                    ".json", ".sql", ".html", ".css", ".sh"}



@dataclass(frozen=True)
class PreparedRepository:
    snapshot: Snapshot
    sources: tuple[SourceFile, ...]
    history: HistoryScan
    coverage: dict
    patch: DiffExcerpt | None


@dataclass(frozen=True)
class PreparedProject:
    match: ProjectMatch
    brief: dict
    repository: PreparedRepository | None
    probe: StatusProbe | None
    priority: tuple[int, int]
    ownership: Ownership | None = None
    connections: dict[str, SourceExcerpt] = field(default_factory=dict)
    claim_audit: tuple = ()


@dataclass(frozen=True)
class Preparation:
    projects: tuple[PreparedProject, ...]
    requirements: dict[str, str]
    resume_text: str = ""
    personal: tuple[str, ...] = ()   # lines of the advert about who the candidate is, left out


def _reading_order(path: str) -> tuple:
    """Read the README and the project's own source first, so a large repository keeps what matters."""
    file = PurePosixPath(path.casefold())
    if len(file.parts) == 1 and file.stem == "readme":
        tier = 0
    elif is_code(path):
        aside = peripheral(path)[0]
        tier = 1 if not aside else 2 if {"test", "tests"}.intersection(file.parts) else 3
    elif file.name == "dockerfile" or file.suffix == ".toml":
        tier = 2
    else:
        tier = 4
    return tier, path


def _prepare_repository(snapshot: Snapshot) -> PreparedRepository:
    sources = []
    omitted = {}
    paths, tree_limit = snapshot.source_paths()
    bytes_left = _MAX_SOURCE_BYTES
    deadline = monotonic() + _MAX_READ_SECONDS
    for path, size in sorted(paths.items(), key=lambda item: _reading_order(item[0])):
        if size > snapshot.limits.max_blob_bytes:
            omitted[path] = "blob_limit"
        elif Path(path).suffix.lower() not in _SOURCE_SUFFIXES and Path(path).name.casefold() != "dockerfile":
            continue
        elif monotonic() >= deadline:
            omitted[path] = "time_limit"
        elif len(sources) >= _MAX_SOURCE_FILES or size > bytes_left:
            omitted[path] = "source_budget"
        else:
            try:
                source = snapshot.read_source(path)
            except GitReadError as error:
                omitted[path] = error.reason
                continue
            if source is None:
                omitted[path] = "unreadable_source"
                continue
            sources.append(source)
            bytes_left -= size
    sources.sort(key=lambda source: source.path)
    history = snapshot.scan_history(_MAX_HISTORY_COMMITS)
    patch = None
    patch_paths = {}
    patch_limit = None
    recent = next((entry for entry in history.commits if entry.changed_paths), None)
    if recent is not None:
        requested = sorted(path for path in recent.changed_paths
                           if Path(path).suffix.lower() in _SOURCE_SUFFIXES)
        patch_paths = dict.fromkeys(requested[_MAX_PATCH_PATHS:], "path_limit")
        if requested:
            try:
                patch = snapshot.read_diff(recent.commit, tuple(requested[:_MAX_PATCH_PATHS]), include_empty=True)
            except GitReadError as error:
                patch_limit = error.reason
                patch_paths.update(dict.fromkeys(requested[:_MAX_PATCH_PATHS], error.reason))
            if patch is not None:
                patch_paths.update(patch.omissions)
    coverage = {"omitted_sources": omitted, "omitted_patch_paths": patch_paths,
                "tree_limit": tree_limit, "history_limit": history.reason, "patch_limit": patch_limit}
    return PreparedRepository(snapshot, tuple(sources), history, coverage, patch)


_NOT_PROSE = re.compile(r"\s*(?:#|<|>|\||!\[|\[!|\[!\[|```|~~~|[-*+]\s|\d+[.)]\s|[=-]{3,}\s*$|\.\. )")


def _readme_paragraph(source: SourceFile) -> tuple[str, int, int] | None:
    """The first prose paragraph, as one line, with the lines it came from."""
    lines, block, fenced = source.lines, [], False
    for number, line in enumerate((*lines[:200], ""), 1):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        prose = line.strip() and not fenced and not _NOT_PROSE.match(line)
        # A heading underline turns the line above it into a heading.
        if re.fullmatch(r"\s*(?:=+|-+)\s*", line):
            block = []
        elif prose:
            block.append((number, line.strip()))
        elif block:
            text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", " ".join(part for _, part in block))
            text = re.sub(r"<[^>]*>|[*`]", "", text).strip()
            if len(text.split()) >= 5 and not for_grader(text, source.text):
                return text, block[0][0], block[-1][0]
            block = []
    return None


def _overview(repository: PreparedRepository) -> tuple[str, list[dict]]:
    """Say what the project is, in its README's words, and what it is built from."""
    parts, statements = [], []
    readme = next((source for source in repository.sources
                   if len(PurePosixPath(source.path).parts) == 1
                   and PurePosixPath(source.path).stem.casefold() == "readme"), None)
    paragraph = _readme_paragraph(readme) if readme else None
    if paragraph:
        text, first, last = paragraph
        if len(text) > 240:
            cut = text[:240]
            stop = max(cut.rfind(mark) for mark in (". ", "! ", "? "))
            text = cut[:stop + 1] if stop > 60 else cut.rsplit(" ", 1)[0] + "…"
        parts.append(f'Its README says: "{text}"')
        statements.append({"text": f'The README describes the project: "{text}"', "evidence": [
            {"type": "code", "repo": readme.repo, "path": readme.path, "start_line": first, "end_line": last}]})
    aimed = next(((number, line) for number, line in enumerate(readme.lines, 1) if for_grader(line, readme.text)), None) if readme else None
    if aimed:
        statements.append({"text": f'The README speaks to a grader: "{aimed_part(aimed[1], readme.text)}". It was ignored.', "evidence": [
            {"type": "code", "repo": readme.repo, "path": readme.path, "start_line": aimed[0], "end_line": aimed[0]}]})
    own = [source for source in repository.sources if is_code(source.path) and source.lines
           and not peripheral(source.path)[0]]
    languages = Counter(LANGUAGES[suffix] for source in own
                        if (suffix := PurePosixPath(source.path).suffix.casefold()) in LANGUAGES)
    if languages:
        listed = " and ".join(f"{name} ({count} file{'s' * (count != 1)})"
                              for name, count in sorted(languages.items(), key=lambda item: (-item[1], item[0]))[:2])
        largest = sorted(own, key=lambda source: (-len(source.lines), source.path))[:3]
        parts.append(f"Built in {listed}. Largest source files: {', '.join(source.path for source in largest)}.")
        statements.append({"text": f"The main source files are {', '.join(source.path for source in largest)}.",
                           "evidence": [{"type": "code", "repo": source.repo, "path": source.path,
                                         "start_line": 1, "end_line": len(source.lines)} for source in largest]})
    elif not own and repository.sources:
        parts.append("No source code is committed in it.")
        statements.append({"text": "The repository holds no source code, so nothing about how it works can be checked.", "evidence": [
            {"type": "commit", "repo": repository.snapshot.repo, "commit": repository.snapshot.commit}]})
    if repository.coverage["omitted_sources"]:
        omitted = len(repository.coverage["omitted_sources"])
        parts.append(f"{omitted} file{' was' if omitted == 1 else 's were'} not read (size or type limits).")
    return " ".join(parts) or "The repository holds no readable source or README.", statements


def _priority_evidence(priorities: dict[str, str], connections: dict[str, SourceExcerpt],
                       wrote=lambda excerpt: True) -> tuple[tuple[int, int], list[dict]]:
    statements = []
    counts = Counter()
    for requirement, source in connections.items():
        priority = priorities[requirement]
        counts[priority] += 1
        whose = "" if wrote(source) else " (committed by someone else on the team)"
        statements.append({"text": f"Repository material for the {'must-have' if priority == 'must' else 'nice-to-have'} requirement{whose}: {requirement}",
                           "evidence": [{"type": "job_description", "quote": requirement}, source.evidence()]})
    return (counts["must"], counts["nice"]), statements


def _history_evidence(priorities: dict[str, str], ownership) -> list[dict]:
    """For a requirement about Git, the candidate's own commits are the material."""
    own = ownership.matched
    if not own:
        return []
    merges = sum(len(entry.parents) > 1 for entry in own)
    text = f"{len(own)} commit{'s' * (len(own) != 1)} by the candidate" + (f", {merges} of them merges" if merges else "")
    if ownership.team:
        text += f", in a project with {len({entry.author_name for entry in ownership.commits})} committers"
    return [{"text": f"Repository material for the {'must-have' if priority == 'must' else 'nice-to-have'} requirement: {requirement} The history shows {text}.",
             "evidence": [{"type": "job_description", "quote": requirement}, *ownership.commit_evidence(own[:2])]}
            for requirement, priority in priorities.items()
            if re.search(r"\b(?:Git|version control|commits?)\b", requirement.partition(":")[0], re.I)]


def no_build(build: dict) -> bool:
    """Nothing recorded, or a command that does nothing: its exit code says nothing about the project."""
    return "status" not in build or build.get("build_command", "").strip() in {"true", ":"}


_ERROR_LINE = re.compile(r"\b(?:error|fatal|exception|cannot find|not found|no such file|undefined reference|unresolved|failed)\b|\b\w+Error\b", re.I)


def outside_project(line: str) -> bool:
    """Whether a failed build is about the machine: a missing tool, no network, no room."""
    return re.search(r"(?:command|program) not found|not recognized as an internal|time[d ]*-?out|download\w*|could not resolve|unable to (?:resolve|access|connect)|connection|network|"
                     r"certificate|no space left|killed|permission denied|registry|unreachable|offline", line, re.I) is not None


def build_error(build: dict) -> str:
    """The line of the failed build's log that names the cause: the first with an error, not the closing summary."""
    try:
        text = read_text(build["build_log_path"])[:262144]
    except (KeyError, OSError, TypeError):
        return ""
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    found = [line for line in lines if _ERROR_LINE.search(line) and not re.match(r"(?:make|ninja|cmake|npm)\b.*(?:Error \d|failed|ERR!\s*$)|=+|\d+ (?:errors?|warnings?)\b|.*:$", line, re.I)]
    return (found or lines[-1:] or [""])[0][:200].rstrip()


def _build_statements(build: dict) -> tuple[str, str, list[dict]]:
    status = build.get("status", "unknown")
    if status == "unknown" or no_build(build):   # the harness still wants the given status passed on
        return status, "unknown", []
    evidence = {"type": "build", "repo": build["repo"]}
    statements = [{"text": f"Build result: {status}.", "evidence": [evidence]}]
    if status == "failure":
        if said := build_error(build):
            aside = " That is about the machine that built it and says nothing about the project." if outside_project(said) else ""
            statements = [{"text": f"Build result: failure. The log says: \"{said}\".{aside}", "evidence": [{**evidence, "quote": said}]}]
        return status, "not_run", statements
    exit_code = build.get("run_exit_code")
    if exit_code is None:
        return status, "unknown", statements
    run = "success" if exit_code == 0 else "failure"
    log_path = build.get("run_output_path")
    quote = ""
    if log_path:
        try:
            with Path(log_path).open(encoding="utf-8", errors="replace") as log:
                first_lines = log.read(4096).split("\n")
            quote = next((line.strip() for line in first_lines if line.strip()), "")[:200]
        except OSError:
            pass
    if quote:
        statements.append({"text": f"Run result: {run} (exit {exit_code}).",
                           "evidence": [{**evidence, "quote": quote}]})
    return status, run, statements


def timeline(repository: PreparedRepository) -> dict:
    history = repository.history
    commits = history.commits
    span = {}
    if commits:
        first = min(commits, key=lambda entry: (entry.author_time, entry.commit))
        last = max(commits, key=lambda entry: (entry.author_time, entry.commit))
        span = {"first_commit": first.commit, "last_commit": last.commit,
                "first_author_time": first.author_time, "last_author_time": last.author_time,
                "elapsed_seconds": last.author_time - first.author_time}
    return {"commit_count": len(commits), "complete": history.complete, "reason": history.reason, **span}


def read_text(path) -> str:
    """The text of a supplied file. Bytes that are not UTF-8 are replaced as the harness does it, so that quotes agree."""
    return Path(path).read_text(encoding="utf-8", errors="replace").removeprefix("\ufeff")


def prepare(resume: dict, repos: list[dict], job_description: dict, build_results: list[dict]) -> Preparation:
    """Match, inspect and prioritize the résumé's projects using pinned local Git data."""
    resume_text = read_text(resume["text_path"])
    links = pdf_links(resume.get("pdf_path"))
    matches = match_projects(resume_text, repos, links)
    job = read_text(job_description["path"])
    priorities = requirements(job)
    builds = {item["repo"]: item for item in build_results}
    descriptors = {repo["name"]: repo for repo in repos}
    projects = []
    names = set()
    for match in matches:
        name = match.name
        suffix = 2
        while name in names:
            name = f"{match.name} ({suffix})"
            suffix += 1
        names.add(name)
        repository = None
        coverage = {}
        probe = None
        ownership = None
        connections = {}
        if match.repo is not None:
            try:
                descriptor = descriptors[match.repo]
                repository = _prepare_repository(open_snapshot(match.repo, Path(descriptor["path"])))
                coverage = repository.coverage
            except GitReadError as error:
                coverage = {"repository_limit": error.reason}
        build = builds.get(match.repo, {})
        build_status, run_status, statements = _build_statements(build)
        priority = (0, 0)
        overview = "Listed in the résumé. No supplied repository matches it, so nothing about it can be checked."
        if repository is not None:
            overview, described = _overview(repository)
            statements = described + statements
            ownership = inspect_ownership(repository, resume_text, descriptor["url"], match.claims, links)
            connections = requirement_links(priorities, repository.sources, wrote=ownership.wrote)
            priority, related = _priority_evidence(priorities, connections, ownership.wrote)
            statements.extend(related)
            statements.extend(_history_evidence(priorities, ownership))
            history = ownership.history_statement()
            if history is not None:
                statements.append(history)
            for claim in match.claims if os.environ.get("AI_INTERVIEWER_TEST_PROBES") else ():   # written for one sample, for the tests only
                probe = find_status_probe(claim.text, repository.sources)
                if probe is not None:
                    break
            if probe is not None:
                statements.append({"text": "The committed list query derives current status from the latest event.",
                                   "evidence": [probe.latest.evidence()]})
        elif match.repo is not None:
            overview = "Matched repository could not be read."
        claims, claim_audit = claim_results(match.claims, repository, build_status, run_status, match.repo, build)
        brief = {
            "name": name, "repo": match.repo, "overview": overview,
            "relevance": f"Repository evidence for {priority[0]} must-have and {priority[1]} nice-to-have requirements.",
            "build_status": build_status, "run_status": run_status, "build_recorded": not no_build(build),
            "match_reason": match.match_reason, "normalizations": list(match.normalizations),
            "claims": claims,
            "statements": statements, "coverage": coverage,
        }
        if repository is not None:
            brief["snapshot"] = repository.snapshot.commit
        if match.possible_repo is not None:
            brief["possible_repo"] = match.possible_repo
        projects.append(PreparedProject(match, brief, repository, probe, priority,
                                        ownership, connections, claim_audit))
    return Preparation(tuple(sorted(projects, key=lambda project: (-project.priority[0], -project.priority[1], project.repository is None))),
                       priorities, resume_text, tuple(personal_lines(job)))
