"""Read the projects of a résumé that was laid out for people.

The strict reader in preparation.py expects the link of each repository as text. Most real résumés hide it behind the
word "GitHub", so it exists only as a link annotation of the PDF. They also use other bullet characters, put the date on
the right of the title, wrap lines without indentation, and set headings in small capitals ("P ROJECTS").
Everything here is untrusted text. Links are only compared with the links of the supplied repositories, never opened.
"""

from dataclasses import dataclass
from pathlib import Path
import re
import zlib

MAX_PDF_BYTES = 20 * 1024 * 1024
MAX_STREAMS = 4000
MAX_STREAM_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024
MAX_HEADER_LINES = 12
_URI = re.compile(rb"/URI\s*(?:\(((?:[^\\()]|\\.)*)\)|<([0-9A-Fa-f\s]*)>)", re.S)
_BULLET = re.compile(r"^[-*•–—−●○▪◦‣∙·■□➢➤»]\s+(\S.*)$", re.S)
_LONE_BULLET = re.compile(r"[-*•–—−●○▪◦‣∙·■□➢➤»]")
_FACT = re.compile(r"(?:role|tech\w*|tech stack|tools?|stack|built with|duration|team(?: size)?|links?|guide|mentor|platform)(?: used)?\s*:", re.I)
_PROJECT_HEADING = re.compile(r"(?:[\w&/+-]+ ){0,4}projects?(?: (?:and|&|/) (?:[\w-]+ ?){1,3}| (?:experience|work|undertaken))?"
                              r"|open[- ]source(?: (?:contributions?|projects?|work))?", re.I)
_OTHER_WORDS = {"skills", "education", "achievements", "experience", "certifications", "certificates", "responsibility",
                "responsibilities", "interests", "coursework", "courses", "awards", "honors", "honours", "publications",
                "hobbies", "languages", "leadership", "community", "activities", "extracurriculars", "profile", "profiles", "summary",
                "objective", "references", "declaration", "internship", "internships", "employment", "volunteering", "training",
                "workshops", "hackathons", "solving", "contact", "links", "strengths", "about", "programming", "scholastics"}
_SEPARATOR = re.compile(r"\s+[-–—|•·]\s+|\s*:\s+|\s{3,}|\s+\(")
_LINK_TEXT = re.compile(r"(?:https?://)?(?:www\.)?(?:[\w-]+\.)+[a-z]{2,}/\S*", re.I)
_ABBREVIATION = re.compile(r"\b(?:vs|e\.g|i\.e|etc|approx|incl|fig|no|st|dr)\.$", re.I)
# A line that only says when, or only names a link.
_ASIDE = re.compile(r"\W*(?:(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?|present|ongoing|current|in progress|in development|"
                    r"completed|(?:19|20)\d\d|github|gitlab|link|links|code|source|source code|repo|repository|upstream repository|"
                    r"demo|live|live demo|website|v?\d+(?:\.\d+)+|to)\W*)+", re.I)


@dataclass(frozen=True)
class Block:
    title: str
    header: str
    claims: tuple[tuple[str, str], ...]   # (text, exact quote)

    @property
    def stack(self):
        """The lines under the title: languages, tools and dates, copied exactly."""
        rows = [line.strip() for line in self.header.splitlines() if line.strip() and line.strip() != self.title and not _ASIDE.fullmatch(line.strip())]
        # "Gitlytics | Python, Flask": what follows the bar is no part of the name.
        tail = re.split(r"\s{3,}", self.title.partition("|")[2])[0].strip()
        return "\n".join([tail] * bool(tail) + rows)

    @property
    def name(self):
        plain = re.sub(r"^\s*\d{1,2}[.)]\s+|\[[^\]]*\]\s*$", "", _LINK_TEXT.sub("", self.title))
        return next((part.strip(" *_|,") for part in _SEPARATOR.split(plain) if part.strip(" *_|,")), plain.strip()) or self.title.strip()


def pdf_links(path):
    """The link targets of a PDF in file order. An unreadable file gives none."""
    try:
        path = Path(path)
        if path.stat().st_size > MAX_PDF_BYTES:
            return ()
        data = path.read_bytes()
    except (OSError, TypeError, ValueError):
        return ()
    found, total = [], 0

    def collect(chunk):
        for plain, coded in _URI.findall(chunk):
            try:
                raw = re.sub(rb"\\(.)", rb"\1", plain, flags=re.S) if plain else bytes.fromhex(coded.decode("ascii"))
                found.append(raw.decode("utf-8"))
            except ValueError:
                continue

    collect(data)
    for count, match in enumerate(re.finditer(rb"stream\r?\n", data)):
        if count >= MAX_STREAMS or total >= MAX_TOTAL_BYTES:
            break
        try:
            chunk = zlib.decompressobj().decompress(data[match.end():match.end() + MAX_STREAM_BYTES], MAX_STREAM_BYTES)
        except zlib.error:
            continue
        total += len(chunk)
        collect(chunk)
    return tuple(dict.fromkeys(link for link in found if len(link) <= 2048 and link.isprintable()))


def link_key(url):
    """Host and path without scheme, "www.", letter case, ".git" and a final slash; None when it is no such link."""
    match = re.fullmatch(r"(?:https?://)?(?:www\.)?((?:[\w-]+\.)+[a-z]{2,}(?::\d+)?/[^\s?#]+)(?:[?#]\S*)?", url.strip(), re.I)
    return re.sub(r"(?:\.git)?/*$", "", match[1].casefold()) if match else None


def text_links(text):
    return {key for found in _LINK_TEXT.findall(text) if (key := link_key(found.rstrip(".,;:)]>|")))}


def _heading(line):
    """A heading in lower case. PDF text of small capitals reads "T ECHNICAL S KILLS"."""
    line = re.sub(r"^#{1,6}\s+", "", line.strip()).strip("*_ ").rstrip(":").strip()
    if line.isupper():
        line = re.sub(r"\b([A-Z]) (?=[A-Z]{2,}\b)", r"\1", line)
    return " ".join(line.casefold().split())


def section(line):
    """"projects", "other" or None for a line that is not a known kind of heading."""
    label = _heading(line)
    if not label or len(label.split()) > 7 or _BULLET.match(line.strip()) or re.search(r"[|.;!?@\d]", label):
        return None
    if _PROJECT_HEADING.fullmatch(label):
        return "projects"
    parts = [part.split() for part in re.split(r"\s*(?:&|/|,|\band\b)\s*", label) if part.strip()]
    # "Positions of responsibility", "Technical skills and interests", "Competitive programming & achievements".
    return "other" if parts and all(part[-1] in _OTHER_WORDS and len(part) <= 4 for part in parts) else None


def contact_lines(resume):
    """The lines above the first section: name, e-mail, phone and profiles."""
    lines = [line for line in resume.splitlines() if line.strip()]
    return lines[:next((index for index, line in enumerate(lines[:MAX_HEADER_LINES]) if index and section(line)), min(len(lines), MAX_HEADER_LINES))]


def blocks(resume):
    """Every project: its title, the lines under the title and its claims."""
    lines = resume.splitlines(keepends=True)
    # Some PDFs give the bullet and its text on two lines.
    joined, waiting = [], ""
    for line in lines:
        if _LONE_BULLET.fullmatch(line.strip()):
            waiting = line
        elif waiting and line.strip():
            joined.append(waiting + line)
            waiting = ""
        elif not waiting:
            joined.append(line)
    lines = joined
    # The usual length of a full line. The upper quarter of the bullet lines also fits a narrow column.
    lengths = sorted(len(line.strip()) for line in lines if _BULLET.match(line.strip()))
    width = max(40, lengths[3 * len(lengths) // 4]) if lengths else 40
    found, header, claims, inside, blank = [], [], [], False, False

    def close():
        title = next((line for line in header if not _ASIDE.fullmatch(line.strip()) and not _FACT.match(line.strip())), None)
        if title is not None:
            made, prose = [], []
            if claims:
                for group in claims:
                    words = [_BULLET.match(group[0].strip())[1], *(line.strip() for line in group[1:])]
                    made.append((" ".join(words), "".join(group).rstrip("\r\n")))
            else:   # a description without bullets
                rest = header[header.index(title) + 1:]
                start = next((index for index, line in enumerate(rest) if len(line.split()) >= 9 and "|" not in line), None)
                prose = rest[start:] if start is not None else []
                for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", " ".join(line.strip() for line in prose)):
                    if len(sentence.split()) >= 4:
                        made.append((sentence, sentence))
            top = header[:len(header) - len(prose)] if prose else header
            found.append(Block(title.strip(), "".join(top), tuple(made)))
        header.clear()
        claims.clear()

    for raw in lines:
        line = raw.strip()
        if not line:
            blank = True
            continue
        kind = section(line)
        if kind:
            close()
            inside = kind == "projects"
        elif inside:
            if _BULLET.match(line):
                if header:
                    claims.append([raw])
            elif claims:
                last = claims[-1][-1].strip()
                # A wrapped line goes on in the middle of a sentence, or follows a line that is full.
                wrapped = line[0].islower() or (not blank and (not last.endswith((".", "!", "?")) or _ABBREVIATION.search(last))
                                                and (len(last) >= 0.75 * width or raw[:1].isspace())
                                                and (last.endswith(",") or not _LINK_TEXT.search(line)))
                if wrapped:
                    claims[-1].append(raw)
                elif not _ASIDE.fullmatch(line):
                    close()
                    header.append(raw)
            else:
                header.append(raw)
        blank = False
    close()
    return found


def _words(text):
    text = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)
    return [word for word in re.findall(r"[^\W_]+", text.casefold())]


def likeness(repo, title):
    """How much of a repository's name is in a title: 1.0 for all of it."""
    joined = lambda text: "".join(re.findall(r"[^\W_]+", text.casefold()))
    compact, words = joined(repo), _words(title)
    if len(compact) >= 4 and compact in joined(title):
        return 1.0
    alike = lambda one, two: one == two or (min(len(one), len(two)) >= 5 and one[:min(len(one), len(two)) - 1] == two[:min(len(one), len(two)) - 1])
    own = _words(repo)
    return sum(len(word) for word in own if any(alike(word, other) for other in words)) / max(1, sum(map(len, own)))


_LINK_WORD = re.compile(r"^(?P<title>\S.*?)\W+(?:github|gitlab|source code|repository)\W*$", re.I)


def _linked_entry(resume, key, links):
    """The entry of any section that carries the link, such as a project under "Events", or None.

    The PDF text shows only the word "GitHub" there. The links come in the order of the page, so the third repository link belongs
    to the third such word. Used only when there are as many words as links.
    """
    targets = [found for link in links if (found := link_key(link)) and found.count("/") == 2
               and found.split("/")[0] == key.split("/")[0]]
    lines = resume.splitlines(keepends=True)
    marked = [index for index, line in enumerate(lines) if (match := _LINK_WORD.match(line.strip()))
              and not _BULLET.match(line.strip()) and ":" not in match["title"] and re.search(r"\w{3}", match["title"])]
    if len(marked) != len(targets) or key not in targets:
        return None
    start = marked[targets.index(key)]
    entry = next(iter(blocks("Projects\n" + "".join(lines[start:]))), None)
    if entry is None or not entry.claims:
        return None
    title = _LINK_WORD.match(entry.title)
    return Block(title["title"].strip(" §|") if title else entry.title, entry.header, entry.claims)


def match_blocks(resume, repos, links):
    """(block or None, repo name or None, reason) for every project, for résumés the strict reader cannot match.

    A repository needs a link in the résumé, to itself or to the profile that holds it. A name alone is not enough.
    """
    found = blocks(resume)
    linked = {key for link in links if (key := link_key(link))} | text_links(resume)
    keys = {}
    for repo in repos:
        if key := link_key(repo["url"]):
            keys.setdefault(key, []).append(repo["name"])
    unique = {names[0]: key for key, names in keys.items() if len(names) == 1}
    taken = {}
    for name, key in unique.items():
        holders = [index for index, block in enumerate(found)
                   if key in text_links(block.header + "\n" + "\n".join(quote for _, quote in block.claims))]
        if len(holders) == 1 and holders[0] not in taken:
            taken[holders[0]] = name, "text_link"
    placed = {name for name, _ in taken.values()}
    scores = []
    for name, key in unique.items():
        reason = "pdf_link" if key in linked else "profile_link" if key.rsplit("/", 1)[0] in linked else None
        if name in placed or reason is None:
            continue
        for index, block in enumerate(found):
            other = text_links(block.header) - {key} & keys.keys()
            if index not in taken and not other and (score := likeness(name, block.title)) >= 0.6:
                scores.append((score, index, name, reason))
    for score, index, name, reason in sorted(scores, key=lambda item: (-item[0], item[1])):
        rivals = [item for item in scores if item[0] == score and (item[1] == index) != (item[2] == name)
                  and item[1] not in taken and item[2] not in placed]
        if index not in taken and name not in placed and not rivals:
            taken[index] = name, reason
            placed.add(name)
    result = [(block, *taken.get(index, (None, "unmatched"))) for index, block in enumerate(found)]
    # The résumé links it, but no project title fits: it is still the candidate's project.
    return result + [(_linked_entry(resume, key, links), name, "pdf_link") for name, key in unique.items() if name not in placed and key in linked]
