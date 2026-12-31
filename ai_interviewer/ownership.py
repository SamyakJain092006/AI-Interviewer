"""Derive scoped attribution signals from the pinned repository and résumé."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from pathlib import PurePosixPath
import re
from time import monotonic
import unicodedata
from urllib.parse import unquote, urlsplit

from . import guide
from .general_questions import FUNCTION_SUFFIXES, aside, peripheral, short_path
from .repository import GitReadError
from .resume_layout import contact_lines, link_key

BLAME_SECONDS = 30.0
BLAME_FILES = 200
BLAME_WORKERS = 4
HUNK_SECONDS = 10.0
MIN_HISTORY = 3
MIN_UPDATES = 2
MAJORITY = 0.60
MIN_SCOPED_LINES = 1
BULK_LINES = 200
BULK_SHARE = 0.80
# In 35 repositories (28 December 2026) 7 of 11 well-known open-source ones had such commits, 0 of 22 personal ones.
ODD_DATE_SECONDS = 24 * 3600
PATCH_ATTEMPTS = 24
_CODE_LINE = re.compile(r"[=(){}\[\];]|:$|->|\breturn\b")
_PROBLEM = re.compile(r"\b(?:fix\w*|bugs?|crash\w*|wrong|instead|avoid\w*|prevent\w*|reject\w*|race|leak\w*|overflow|broken|never|handle\w*|"
                      r"reused?|limit\w*|safe\w*)\b", re.I)
_FIX = re.compile(r"\b(?:fix(?:e[sd]|ing)?|bugs?|crash\w*|broken|leak\w*|wrong)\b", re.I)
_SCOPE = re.compile(r"(?:I\s+)?(?:contributed to|worked on)\s+(?:the\s+)?([\w./-]+)(?:\s+module\.?)?", re.I)
_MATERIAL = re.compile(r"\b(?:built|authored|wrote|made|designed|implemented|developed|created|"
                       r"contributed|added|packaged|fixed|owned|worked on)\b", re.I)
_EMAIL = re.compile(r"[\w.!#$%&'*+/=?^\x60{|}~-]+@[\w.-]+\.[a-z]{2,}", re.I)
_NO_REPLY = re.compile(r"(?:\d+[+-])?([\w.-]+)@users\.(?:noreply\.)?[\w.-]+", re.I)   # GitHub, GitLab and similar
_LETTERS = str.maketrans({"ł": "l", "ø": "o", "đ": "d", "ı": "i", "ß": "ss", "æ": "ae", "œ": "oe"})
_PROFILE = re.compile(r"(?:https?://)?(?:[\w-]+\.)+[a-z]+/([\w.-]+)(?=[\s)>|]|$)", re.I)
# The whole project, never one part of it: "I didn't write this project", not "I didn't write this test".
# Pronouns count only when the question itself was about who built the project.
# "from scratch" denies the start and not the work, and a copy "from my old account" is the candidate's own.
_NOT_FROM = r"(?!\s*from (?:scratch|zero|the (?:ground up|beginning|start)|my (?:own|old|other|previous|earlier|first|second|private|personal|college|work|github|gitlab|laptop|computer|account)\b))"
_END = rf"(?: myself| at all)?{_NOT_FROM}(?=\s*(?:[.,;!?]|$|because\b|but\b|and\b|from\b|off\b))"
_NAMED = r"(?:any of |most of |all of )?(?:any|this|the|that|the whole|the entire) (?:project|repo|repository|code|codebase|app)"
_DENIED = (r"\bI (?:did not|didn.t|never|have not|haven.t) (?:actually |really |personally )?"
           r"(?:(?:contributed?|commit(?:ted)?) (?:any code )?to|work(?:ed)? on|wr[io]te|written|buil[dt]|"
           r"created?|code|develop(?:ed)?|author(?:ed)?) ")
_OTHER = (r"\b(?:my (?:friend|teammate|classmate|senior|brother|sister|colleague|roommate|partner)|someone else|"
          r"somebody else)(?: actually| really)? (?:wrote|built|made|created|coded|developed) ")
_COPIED = r"\bI (?:just |only |simply )?(?:copied|cloned|forked|downloaded|took) "
_FOR_ME = r"(?: for me(?=\s*(?:[.,;!?]|$)))?"
_ADMISSION = re.compile(f"(?:{_DENIED}{_NAMED}|{_OTHER}{_NAMED}{_FOR_ME}|{_COPIED}{_NAMED}){_END}", re.I)
_ADMISSION_PRONOUN = re.compile(f"(?:{_DENIED}|{_OTHER})(?:any of |most of |all of )?(?:it|this|that){_END}", re.I)
# "I did not write this project from scratch, I wrote the storage": whoever names own work has not denied the project. To put it on
# the résumé is no work on it.
_OWN_WORK = re.compile(r"\b(?:I|we)(?:.ve| have| had)? (?:(?:also|only|just|mostly|mainly|later|then|still|did|personally|actually|really|myself) ){0,2}"
                       r"(?:wrote|built|made|added|extended|contributed|coded|developed|implemented|designed|created|fixed|changed|modified|rewrote|"
                       r"refactored|improved|worked on|maintain\w*|set up|finished|ported|adapted|write|build|own)\b(?! (?:no|nothing|none)\b)(?! (?:it|this|that|the project)? ?"
                       r"(?:to|on|in|for|into) (?:my|the) (?:r[ée]sum[ée]|cv|portfolio|profile|github|application))"
                       r"|\b(?:is|are|was|were) (?:all |entirely |really )?(?:mine|my (?:own )?(?:work|part|code))\b|\bmy (?:own )?(?:part|contribution|commits?|changes)\b", re.I)
_NOT_DONE = re.compile(r"\b(?:not|never|nothing|none|no|\w+n.t)\b(?:(?!\bbut\b)[^.!?;,]){0,40}$", re.I)
_UNREAL = re.compile(r"\b(?:if|suppose|would|not true|never said|people say|someone might)\b", re.I)


def _identity_key(text):
    return "".join(char for char in unicodedata.normalize("NFKC", text).casefold() if char.isalnum())


def _name_parts(text):
    """The words of a name without case, accents and punctuation."""
    text = unicodedata.normalize("NFKD", text).casefold().translate(_LETTERS)
    text = re.sub(r"[\u0300-\u036f'’`]", "", text)
    # Vowel signs of Indian scripts are not \w, so words are split at separators.
    return [word for word in re.split(r"[\s\-_.,;:/&+()\[\]\"]+", unicodedata.normalize("NFKC", text)) if word]


def compare_names(name, other):
    """"same", "longer" (one has a further name), "possible" (initials, one word, a handle) or None.

    The order of the words does not matter: many people write the family name first. Initials alone are never enough,
    because they confuse different people, and most often people with common Asian names (Kim and Diesner 2015).
    """
    first, second = _name_parts(name), _name_parts(other)
    if not first or not second:
        return None
    if sorted(first) == sorted(second) or "".join(first) == "".join(second):
        return "same"
    short, long = sorted((first, second), key=len)
    rest, full, initials = list(long), 0, 0
    for word in sorted(short, key=len, reverse=True):
        match = next((item for item in rest if item == word), None)
        if match is not None:
            full += len(word) > 1
        else:
            match = next((item for item in rest if min(len(item), len(word)) == 1 and item[0] == word[0]), None)
            if match is None:
                break
            initials += 1
        rest.remove(match)
    else:
        if full >= 2 and not initials:
            return "longer"
        if full:
            return "possible"
    # A handle such as rahulsharma22, sharma-rahul or rsharma.
    if len(short) == 1 and len(long) >= 2:
        handle, ends = re.sub(r"\d+$", "", short[0]), (long[0], long[-1])
        if handle in {a + b for a, b in (ends, ends[::-1])} | {a[0] + b for a, b in (ends, ends[::-1])} | {a + b[0] for a, b in (ends, ends[::-1])}:
            return "possible"
    return None


def _date(entry):
    try:
        return datetime.fromtimestamp(entry.author_time, timezone.utc).date().isoformat()
    except (ValueError, OverflowError, OSError):
        return None


def is_code(path):
    file = PurePosixPath(path.casefold())
    return (file.suffix in FUNCTION_SUFFIXES | {".sql", ".css", ".html", ".sh", ".kt", ".rb"}
            and not {"vendor", "node_modules", "third_party", "dist", "generated"}.intersection(file.parts)
            and not re.search(r"[\x00-\x1f\x7f]", path))


SHOWN = " [The change, "   # starts the part of a question that quotes the change; the judge reads the diff itself


def without_change(question):
    """The question without the quoted lines."""
    return question.partition(SHOWN)[0] if SHOWN in question else question


@dataclass(frozen=True)
class CommitHunk:
    repo: str
    commit: str
    path: str
    text: str
    changed: tuple[str, ...]
    date: str = ""
    fixes: bool = False    # the commit message mentions a problem
    near: str | None = None   # the function whose code changed
    lines: tuple[str, ...] = ()   # the changed lines with their sign, without edited comments and moved code

    def shown(self):
        """The change itself in one sentence. A tester could not remember a commit from its number and date."""
        sides = {sign: [" ".join(line[1:].split()) for line in self.lines if line[:1] == sign] for sign in "-+"}
        words = {sign: set(re.findall(r"\w+", " ".join(side))) for sign, side in sides.items()}

        def telling(sign, other):
            """Up to two lines with the most words that the other version does not have, in their order."""
            found = [line for line in dict.fromkeys(sides[sign]) if not re.match(r"(?:import|from|use|using|package|#include)\b", line)]
            new = {line: len(set(re.findall(r"\w+", line)) - words[other]) for line in found}
            best = sorted(found, key=lambda line: (-min(new[line], 4), found.index(line)))[:2]
            best = [line for line in best if new[line]] or best[:1]
            return " … ".join(line if len(line) <= 80 else line[:79].rsplit(" ", 1)[0] + "…" for line in sorted(best, key=found.index))
        old, new = telling("-", "+"), telling("+", "-")
        parts = ([f"before: {old}"] if old else []) + ([f"now: {new}"] if new else [])
        return f"{SHOWN}{' | '.join(parts)}]" if parts else ""

    def _place(self):
        path = short_path(self.path)
        return (path, f"{path}, near {self.near}" if self.near else path,
                f"On {self.date}, in commit {self.commit[:8]}," if self.date else f"In commit {self.commit[:8]},")

    def questions(self, place=0):
        """Ask for the version that the current code no longer shows, or for the reason code was added."""
        path, where, dated = self._place()
        shown = self.shown()
        follow = f"In that change to {path} ({self.commit[:8]}), what does the new code do for one specific input or state?"
        if re.search(r"(?m)^-.*\w", self.text) and re.search(r"(?m)^\+.*\w", self.text):
            if self.fixes:
                return f"{dated} you fixed a problem in {where}. What was going wrong before, and how did your change solve it?{shown}", follow
            return (f"{dated} you changed {where}. What did that code do before, and why did you change it?",
                    f"{dated} you worked on {where}. What was not good enough before, and what is different now?")[place % 2] + shown, follow
        if re.search(r"(?m)^\+.*\w", self.text):
            return (f"{dated} you added code to {where}. What does it do, and what was missing without it?",
                    f"{dated} you added code to {where}. Which problem did you want to solve there, and how does the new code solve it?")[place % 2] + shown, follow
        return f"{dated} you removed code from {where}. What did it do, and why was it no longer needed?{shown}", follow

    def spoken(self, place=0):
        path, where, dated = self._place()
        replaced, added = (re.search(rf"(?m)^{sign}.*\w", self.text) for sign in ("-", r"\+"))
        lines = self.shown().removeprefix(SHOWN).removesuffix("]")
        return guide.change(dated, where, path, place, replaced, added, self.fixes, lines), guide.change_example(path, self.commit[:8])

    def evidence(self):
        return {"type": "commit", "repo": self.repo, "commit": self.commit}

    def pointer(self):
        location = f"{self.repo}/{self.path}" if self.path else self.repo
        return f"{location} at {self.commit[:8]}"


@dataclass(frozen=True)
class Ownership:
    repo: str
    commits: tuple
    matched: tuple
    updates: tuple
    line_counts: dict
    scoped_path: str | None
    scoped_updates: tuple
    hunk: CommitHunk | None
    identity_known: bool
    material: bool
    complete_history: bool
    complete_blame: bool
    omissions: tuple
    bulk: bool
    scoped_lines: int = 0
    scoped_total: int = 0
    scope_claimed: bool = False
    patch_attempts: int = 0
    scope_quote: str = ""
    material_quote: str = ""
    own_lines: dict = field(default_factory=dict)   # path: line numbers from the candidate's commits, in team projects
    possible: tuple = ()     # commits under a name that could be a shorter form of the candidate's

    @property
    def team(self):
        """Both the candidate and other people committed here."""
        return bool(self.matched) and len(self.matched) < len(self.commits)

    def wrote(self, excerpt):
        """In a team project: are at least half of these lines the candidate's? True when there is nothing to tell apart."""
        if not self.team or excerpt.source.path not in self.own_lines:
            return not self.team
        own = self.own_lines[excerpt.source.path]
        return 2 * sum(line in own for line in range(excerpt.first, excerpt.last + 1)) >= excerpt.last - excerpt.first + 1

    @property
    def commit_share(self):
        return len(self.matched) / len(self.commits) if self.commits else None

    @property
    def lines(self):
        return sum(self.line_counts.values())

    @property
    def matched_lines(self):
        return sum(self.line_counts.get(entry.commit, 0) for entry in self.matched)

    @property
    def line_share(self):
        return self.matched_lines / self.lines if self.lines else None

    def metrics(self):
        def dates(entries):
            return [_date(entry) for entry in sorted(entries, key=lambda item: (item.author_time, item.commit))]

        all_dates = dates(self.commits)
        candidate_dates = dates(self.matched)
        return {
            "commit_share": self.commit_share, "candidate_commits": len(self.matched), "commits": len(self.commits),
            "line_share": self.line_share, "candidate_lines": self.matched_lines, "lines": self.lines,
            "first_commit_date": all_dates[0] if all_dates else None,
            "last_commit_date": all_dates[-1] if all_dates else None,
            "candidate_first_commit_date": candidate_dates[0] if candidate_dates else None,
            "candidate_last_commit_date": candidate_dates[-1] if candidate_dates else None,
            "history_complete": self.complete_history, "blame_complete": self.complete_blame,
            "blame_omissions": list(self.omissions), "claimed_path": self.scoped_path,
            "scope": "explicit component" if self.scope_claimed else "project-wide",
            "weak_import": self.bulk,
        }

    def commit_evidence(self, entries):
        return [{"type": "commit", "repo": self.repo, "commit": entry.commit} for entry in entries]

    def odd_dates(self):
        """Commits written and saved more than a day apart, or written more than a day before a commit they build on."""
        written = {entry.commit: entry.author_time for entry in self.commits}
        return [entry for entry in self.commits if abs(entry.committer_time - entry.author_time) > ODD_DATE_SECONDS
                or any(written.get(parent, 0) - entry.author_time > ODD_DATE_SECONDS for parent in entry.parents)]

    def history_statement(self):
        """Say in plain words whose commits these are. A different name can have an innocent reason."""
        if not self.commits or not self.identity_known:
            return None
        total, own = len(self.commits), len(self.matched)
        scope = "" if self.complete_history else " most recent"
        if own == total:
            text = f"All {total}{scope} commits carry the candidate's name or e-mail."
        elif own:
            text = f"{own} of {total}{scope} commits carry the candidate's name or e-mail."
        else:
            text = f"None of the {total}{scope} commits carries the candidate's full name or e-mail."
            if not self.possible:
                text += " This can have an innocent reason, such as another Git account, so ask about it."
        if self.possible:
            names = sorted({" ".join(entry.author_name.split())[:60] for entry in self.possible})[:3]
            text += (f" {len(self.possible)} {'is' if len(self.possible) == 1 else 'are'} by {', '.join(json.dumps(name, ensure_ascii=False) for name in names)}, "
                     "which could be the candidate under a shorter name. Ask which Git accounts they used.")
        if total == 1:
            text += " The whole project arrived in one commit, so the history shows nothing about how it was built."
        elif self.bulk:
            text += " Most of the code arrived in one large commit."
        days = sorted({day for entry in self.commits if (day := _date(entry)) is not None})
        if self.complete_history and len(days) > 1:
            text += f" The work was committed on {len(days)} days between {days[0]} and {days[-1]}."
        odd = self.odd_dates()
        if odd:
            text += (f" The dates of {len(odd)} {'commit do' if len(odd) == 1 else 'commits do'} not fit together. A rebase or a merge of older work "
                     "does this too, so it proves nothing. Ask how the history came about.")
        cited = [*(self.matched or self.possible or self.commits)[:2], *odd[:1]]
        cited = list(dict.fromkeys(cited))
        return {"text": text.replace("All 1 commits carry", "The only commit carries")
                .replace("None of the 1 commits carries", "The only commit does not carry")
                .replace("All 2 commits", "Both commits"), "evidence": self.commit_evidence(cited)}

    def negative_history(self):
        return (self.material and self.identity_known and not self.possible and self.complete_history and self.complete_blame
                and len(self.commits) >= MIN_HISTORY and not self.bulk
                and self.commit_share == self.line_share == 0)

    def assess(self, corroborated, admissions, own_part=False):
        """`own_part`: in a team project, the code behind every claim is mostly the candidate's."""
        dominant = (not self.scope_claimed and self.commit_share is not None and self.line_share is not None
                    and self.commit_share >= MAJORITY and self.line_share >= MAJORITY
                    and len(self.updates) >= MIN_UPDATES)
        scoped = (self.scoped_path is not None and self.scoped_lines >= MIN_SCOPED_LINES
                  and len(self.scoped_updates) >= MIN_UPDATES)
        eligible = (self.complete_history and not self.bulk
                    and len(self.commits) >= MIN_HISTORY and corroborated)
        own_part = own_part and len(self.updates) >= MIN_UPDATES and self.complete_blame
        if eligible and (scoped or own_part or (dominant and self.complete_blame)):
            evidence = self.commit_evidence(self.scoped_updates[:MIN_UPDATES] if scoped else self.updates[:MIN_UPDATES])
            if scoped:
                evidence.append({"type": "resume", "quote": self.scope_quote})
            return "Author", evidence
        if self.negative_history() and admissions:
            return "Not Author", [*self.commit_evidence(self.commits[:MIN_HISTORY]),
                                  {"type": "resume", "quote": self.material_quote}]
        return "Inconclusive", []

    def open_reason(self, explained, asked):
        """In one phrase, why the project is neither "Author" nor "Not Author"."""
        if not self.commits:
            return "it has no commits"
        if not self.matched:
            return "no commit is under the candidate's name or e-mail"
        if not self.complete_history:
            return "its history is longer than what was read"
        if self.bulk:
            return "most of its code arrived in one commit"
        if len(self.commits) < MIN_HISTORY:
            return f"{len(self.commits)} commit{'s are' if len(self.commits) != 1 else ' is'} too few to show how it was built"
        if (self.commit_share or 0) < MAJORITY or (self.line_share or 0) < MAJORITY:
            return "other people wrote a large part of it"
        if not explained:
            return ("the candidate's commits fit, but no answer about one of their changes was confirmed together with another answer" if asked
                    else "the candidate's commits fit, but no question about it was asked")
        if not self.complete_blame:
            return f"{len(self.omissions)} source file{'s were' if len(self.omissions) != 1 else ' was'} too large or too many to trace to a commit"
        return "the evidence for it is too thin"

    def audit(self):
        def ratio(value):
            return "unavailable" if value is None else value

        return (
            ("Identity matching", len(self.matched), "Exact résumé email, full name in any order, "
             "or exact repository alias corroborated by résumé profile/email", "Commit author fields matched"),
            ("Commit share", ratio(self.commit_share), MAJORITY, "Project-wide threshold"),
            ("Surviving line share", ratio(self.line_share), MAJORITY, "Project-wide threshold on inspected code"),
            ("Claimed component surviving lines", self.scoped_lines if self.scoped_total else "unavailable",
             MIN_SCOPED_LINES, "Corroborates participation in the explicitly named file"),
            ("History size", len(self.commits), MIN_HISTORY, "Minimum project history for a verdict"),
            ("Commits whose dates do not fit together", len(self.odd_dates()), f"{ODD_DATE_SECONDS} s apart",
             "Mentioned in the brief only. No effect on the verdict, a level or the ranking"),
            ("Candidate source updates", len(self.scoped_updates if self.scope_claimed else self.updates), MIN_UPDATES,
             "Minimum non-root, non-merge source updates for positive attribution"),
            ("Surviving lines from largest commit",
             max(self.line_counts.values(), default=0),
             BULK_LINES, "Absolute bulk import cutoff"),
            ("Share of surviving lines from largest commit",
             ratio(max(self.line_counts.values(), default=0) / self.lines if self.lines else None),
             BULK_SHARE, "Relative bulk import cutoff; both import cutoffs must be met"),
            ("Blame coverage", f"{self.lines} lines; {len(self.omissions)} omissions",
             f"{BLAME_FILES} files, {BLAME_SECONDS:g}s", "Unscanned or unknown attribution cannot decide a project-wide verdict"),
            ("Historical diff search", self.patch_attempts, PATCH_ATTEMPTS, "Maximum candidate file diffs inspected"),
            ("Negative history threshold", f"{ratio(self.commit_share)} commit / {ratio(self.line_share)} line share",
             "Both shares at 0 with complete history and blame, plus explicit admission and clarification",
             "History alone leaves attribution inconclusive"),
        )


def _substance(changed, subject):
    """How much there is to explain in a change: lines of code on both sides, and a commit that mentions a problem."""
    code = [line for line in changed if _CODE_LINE.search(line) and not re.match(r"(?:import|from|#include|using|package)\b", line)]
    size = len(code) if len(code) <= 30 else 10   # a sweeping change is hard to talk about
    return min(size, 12) + 6 * bool(_PROBLEM.search(subject)) if len(code) >= 3 else len(code) / 3


_DECLARED = re.compile(r"\s*(?:(?:pub|async|static|export|default|public|private|protected|inline|const|unsafe|virtual|constexpr)\s+)*"
                       r"(?:(?:def|fn|func|function)\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)\s*[<(]|[A-Za-z_][\w:<>,*&\s\[\]]*?[\s*&]([A-Za-z_][\w:]*)\s*\([^;]*$)")
_NOT_NAMES = {"if", "for", "while", "switch", "return", "else", "catch", "match", "new", "throw", "await", "with", "elif", "except", "assert", "yield", "del", "print", "not", "and", "or", "using", "lock"}


def _bare(line):
    """A line of code without its comment and spacing, so that an edited comment is no change."""
    line = re.sub(r"^\s*(?:\*(?=\s|/|$)|--\s).*|(?:^|\s)(?://|#(?!include|define|if|endif|pragma)|/\*).*", "", line)
    return " ".join(line.split())


def _real_changes(blocks):
    """For each block of a diff the changed lines whose code differs: not a comment, and not only moved within the file."""
    sides = {sign: Counter(_bare(line[1:]) for block in blocks for line in block.split("\n")[1:] if line[:1] == sign) for sign in "+-"}
    return [[(number, line) for number, line in enumerate(block.split("\n")) if number and line[:1] in {"+", "-"}
             and (code := _bare(line[1:])) and re.search(r"[A-Za-z_]\w*", code) and sides[line[0]][code] > sides["-" if line[0] == "+" else "+"][code]]
            for block in blocks]


def _function_at(block, number):
    """The function that holds this line of the block: the last one declared above it, or the one in the block's heading."""
    lines = block.split("\n")
    heading = re.match(r"@@[^@\n]*@@[^\n]*?([A-Za-z_][\w:]*)\s*\(", lines[0])
    for line in reversed(lines[1:number + 1]):
        if line[:1] == "+" and any(other[:1] == "-" for other in lines[1:]):
            continue   # the question is about the code before, where a new function had no name yet
        declared = _DECLARED.match(line[1:])
        name = declared and (declared[1] or declared[2])
        if name and name not in _NOT_NAMES and line[1:].split()[0] not in _NOT_NAMES:
            return name
    return heading[1] if heading and heading[1] not in _NOT_NAMES else None


# A copy of a library that is too large to read is nobody's own work, so it leaves no doubt about the rest.
_LIBRARY = re.compile(r"\.min\.(?:js|css)$|(?:^|/)(?:jquery|bootstrap|lodash|moment|three|d3|chart|p5|react|vue|angular)(?:[.-][\w.-]*)?\.(?:js|css)$", re.I)


def _find_hunk(snapshot, entries, scope):
    """The change of the candidate with the most to explain. Before/after code comes before added code."""
    paths = [(entry, path) for entry in entries for path in sorted(entry.changed_paths)
             if is_code(path) and (scope is None or scope == path)]
    try:
        subjects = snapshot.subjects(entries)
    except GitReadError:
        subjects = {}
    # Commits that mention a problem first, then the newest. The first commit of a project has no earlier version.
    paths.sort(key=lambda item: (not item[0].parents, peripheral(item[1])[0], aside(item[1]), not _PROBLEM.search(subjects.get(item[0].commit, ""))))
    best = None
    attempted = 0
    deadline = monotonic() + HUNK_SECONDS
    for entry, path in paths[:PATCH_ATTEMPTS]:
        if monotonic() >= deadline:
            break
        attempted += 1
        try:
            patch = snapshot.read_diff(entry.commit, (path,))
        except GitReadError:
            continue
        if patch is None:
            continue
        blocks = re.split(r"(?m)(?=^@@ )", patch.text)[1:]
        for block, real in zip(blocks, _real_changes(blocks)):
            changed = tuple(line[1:].strip() for _, line in real)
            if not changed:
                continue
            both = re.search(r"(?m)^-[^-]", block) and re.search(r"(?m)^\+[^+]", block)
            rank = (bool(entry.parents), not peripheral(path)[0], not aside(path), bool(both), _substance(changed, subjects.get(entry.commit, "")))
            if best is None or rank > best[0]:   # equal rank keeps the earlier, newer change
                best = rank, CommitHunk(snapshot.repo, entry.commit, path, block, changed, _date(entry) or "",
                                         bool(_FIX.search(subjects.get(entry.commit, ""))), _function_at(block, real[0][0]), tuple(line for _, line in real))
    return best[1] if best else None, attempted


def named_hunk(snapshot, entry, question):
    """The change of one commit that a question is about: the file and the function that it names, else the change with the most to explain."""
    paths = sorted(path for path in entry.changed_paths if is_code(path))
    named = [path for path in paths if path in question] or [path for path in paths if PurePosixPath(path).name in question]
    words = set(re.findall(r"\w+", question))
    best = None
    for path in (named or paths)[:4]:
        try:
            patch = snapshot.read_diff(entry.commit, (path,))
        except GitReadError:
            continue
        blocks = re.split(r"(?m)(?=^@@ )", patch.text)[1:] if patch is not None else []
        for block, real in zip(blocks, _real_changes(blocks)):
            if real:
                changed, near = tuple(line[1:].strip() for _, line in real), _function_at(block, real[0][0])
                rank = near in words, sum(name in words for name in set(re.findall(r"\w{4,}", block))), _substance(changed, "")
                if best is None or rank > best[0]:
                    best = rank, CommitHunk(snapshot.repo, entry.commit, path, block, changed, _date(entry) or "", False, near, tuple(line for _, line in real))
    return best[1] if best else None


def _plain_name(text):
    """Drop pronouns, titles and degrees, which say nothing about who made a commit."""
    text = re.sub(r"\([^)]*\)|\b(?:she|he|they)\s*/\s*(?:her|him|them)(?:\s*/\s*\w+)?\b", " ", text, flags=re.I)
    text = re.sub(r"^\s*(?:mr|mrs|ms|miss|mx|dr|shri|smt|kumari)\.?\s+", "", text, flags=re.I)
    return " ".join(text.split(",", 1)[0].split())


def contact(resume_text, links=()):
    """(name, e-mails, profile aliases) from the top of the résumé. `links`: the link targets of its PDF."""
    header = contact_lines(resume_text)
    # In a laid-out résumé the phone number can stand on the right of the name.
    first = re.split(r"\s{3,}", header[0].strip(), maxsplit=1)[0] if header else ""
    name = _plain_name(re.sub(r"^\s*#+\s*", "", first).split("|", 1)[0])
    text = "\n".join(header)
    emails = {item.casefold() for item in _EMAIL.findall(text)}
    if not emails:   # an icon can hide the address; several hidden addresses could belong to referees
        hidden = {link[7:].split("?", 1)[0].casefold() for link in links if link.casefold().startswith("mailto:")}
        emails = {item for item in hidden if _EMAIL.fullmatch(item)} if len(hidden) == 1 else set()
    aliases = {_identity_key(item) for item in _PROFILE.findall(text)}
    # github.com/someone, but not github.com/someone/project
    aliases.update(_identity_key(key.split("/")[1]) for link in links if (key := link_key(link)) and key.count("/") == 1)
    aliases.update(_identity_key(email.split("@", 1)[0]) for email in emails)
    return name, emails, aliases


def inspect_ownership(repository, resume_text, url, claims, links=()):
    snapshot = repository.snapshot
    complete_history = repository.history.complete
    try:
        commits = snapshot.with_authors(repository.history.commits)
    except GitReadError:
        commits = repository.history.commits
        complete_history = False
    name, emails, aliases = contact(resume_text, links)
    # Many people have one name only. It counts when the commits carry exactly that name and no longer one like it.
    name_key = _identity_key(name) if re.fullmatch(r"[^@|:/]+", name) and len(_identity_key(name)) >= 2 else ""
    try:
        parts = urlsplit(url).path.strip("/").split("/")
        owner = _identity_key(unquote(parts[-2])) if len(parts) >= 2 else ""
    except ValueError:
        owner = ""
    aliases = {owner} if owner and owner in aliases else set()
    # One person often commits from several addresses, so several addresses do not make a name ambiguous.
    # A longer or shorter form counts only when it is the only such name in the history.
    alike = {author: compare_names(name, author) if name_key else None for author in {entry.author_name for entry in commits}}
    longer = {tuple(sorted(_name_parts(author))) for author, how in alike.items() if how == "longer"}
    accepted = {"same"} if "same" in alike.values() or len(longer) != 1 else {"longer"}
    if len(_name_parts(name)) == 1 and "possible" in alike.values():
        accepted = set()   # "Karthik" beside "Karthik Rao": two people, or one. Ask.

    def matches(entry):
        email = entry.author_email.strip().casefold()
        no_reply = _NO_REPLY.fullmatch(email)
        return (email in emails or alike[entry.author_name] in accepted
                or (no_reply and _identity_key(no_reply.group(1)) in aliases)
                or (_identity_key(entry.author_name) in aliases and (not email or no_reply)))

    matched = tuple(entry for entry in commits if matches(entry))
    own_names, own = {entry.author_name for entry in matched}, {entry.commit for entry in matched}
    possible = tuple(entry for entry in commits if entry.commit not in own and (alike[entry.author_name] or entry.author_name in own_names))
    updates = tuple(entry for entry in matched if len(entry.parents) == 1 and any(map(is_code, entry.changed_paths)))
    scope = _SCOPE.fullmatch(claims[0].text) if len(claims) == 1 else None
    sources = [source for source in repository.sources if is_code(source.path)]
    token = scope.group(1).rstrip(".").casefold() if scope else None
    scoped = [source.path for source in sources if token in {source.path.casefold(), PurePosixPath(source.path).stem.casefold()}]
    scoped_path = scoped[0] if len(scoped) == 1 else None
    scoped_updates = tuple(entry for entry in updates if scoped_path in entry.changed_paths)
    omissions = [path for path in repository.coverage.get("omitted_sources", {}) if is_code(path) and not _LIBRARY.search(path)]
    if repository.coverage.get("tree_limit"):
        omissions.append("tree listing incomplete")
    identities = {entry.commit for entry in commits}
    candidate_ids = {entry.commit for entry in matched}
    counts, own_lines = Counter(), {}
    scoped_lines = scoped_total = 0
    deadline = monotonic() + BLAME_SECONDS

    def blamed(entry):
        index, source = entry
        remaining = deadline - monotonic()
        if index >= BLAME_FILES or remaining <= 0 or not source.lines:
            return None
        try:
            return snapshot.blame_lines(source, timeout=remaining)
        except GitReadError:
            return None

    # Each blame is a Git process of its own, so a few run side by side. The results are read in the fixed file order.
    with ThreadPoolExecutor(BLAME_WORKERS) as pool:
        attributions = list(pool.map(blamed, enumerate(sources)))
    for source, lines in zip(sources, attributions):
        if not source.lines:
            continue
        if lines is None:
            omissions.append(source.path)
            continue
        blame = Counter(lines.values())
        counts.update(blame)
        own_lines[source.path] = frozenset(line for line, commit in lines.items() if commit in candidate_ids)
        if blame.keys() - identities:
            omissions.append(source.path)
            continue
        if source.path == scoped_path:
            scoped_lines = sum(blame.get(commit, 0) for commit in candidate_ids)
            scoped_total = sum(blame.values())
    largest = max(counts.values(), default=0)
    total = sum(counts.values())
    bulk = len(commits) == 1 or (largest >= BULK_LINES and largest >= BULK_SHARE * total)
    hunk, attempted = _find_hunk(snapshot, matched, scoped_path)
    material_quote = next((claim.quote for claim in claims if _MATERIAL.search(claim.text)), "")
    return Ownership(snapshot.repo, commits, matched, updates, dict(counts), scoped_path,
                     scoped_updates, hunk, bool(name_key or emails or aliases),
                     bool(material_quote),
                     complete_history, bool(total) and not omissions,
                     tuple(sorted(set(omissions))), bulk, scoped_lines, scoped_total, bool(scope), attempted,
                     claims[0].quote if scope else "", material_quote, own_lines, possible)


_ALONE = re.compile(r"\b(?:alone|by myself|on my own|solo|single-?handed(?:ly)?|(?:wrote|built|did|made|coded|developed) (?:it all|everything|all of it|"
                    r"(?:the|this) (?:whole|entire|complete) (?:thing|project|code|app|system|repo\w*)))\b", re.I)
_NEGATED = re.compile(r"\b(?:not|never|nobody|no one|\w+n.t)\b", re.I)


def account_against_history(answer, details):
    """What the commits say about "I built it alone", with a commit that shows it. None when nothing can be said."""
    if details is None or not details.identity_known or not details.complete_history:
        return None
    if not any(_ALONE.search(sentence) and not _NEGATED.search(sentence) and not _UNREAL.search(sentence)
               for sentence in re.split(r"(?<=[.!?])\s+", " ".join(answer.split()))):
        return None
    known = {entry.commit for entry in (*details.matched, *details.possible)}
    total, others = len(details.commits), [entry for entry in details.commits if entry.commit not in known]
    if details.matched and not others and not details.possible:
        text = f"The candidate says they built it alone, and all {total} commits carry their name or e-mail."
        return text.replace("all 1 commits carry", "the only commit carries").replace("all 2 commits", "both commits"), details.matched[0].commit
    if details.matched and others:
        return (f"The candidate says they built it alone, but {len(others)} of the {total} commits {'is' if len(others) == 1 else 'are'} by other "
                "people. Pair work or a shared computer can explain this, so ask who did what."), others[0].commit
    return None


def explicit_admission(answer, *, about_authorship=True):
    """A first-person statement, in one sentence, that the candidate did not write the project. None when they name work of their own."""
    patterns = (_ADMISSION, _ADMISSION_PRONOUN) if about_authorship else (_ADMISSION,)
    text = " ".join(answer.split())
    if any(not _NOT_DONE.search(text[:found.start()]) for found in _OWN_WORK.finditer(text)):
        return False
    return any(not _UNREAL.search(sentence) and any(pattern.search(sentence) for pattern in patterns)
               for sentence in re.split(r"(?<=[.!?])\s+", text))
