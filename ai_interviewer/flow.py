"""The path through a whole project: where it starts and what it calls next.

An author remembers how a project works from input to result better than what one small function returns. The question asks for that
path, and the judge reads the starting function together with the project's own functions that it calls.
"""

from dataclasses import dataclass
from pathlib import PurePosixPath
import re

from . import guide
from .injection import for_grader
from .general_questions import MAX_BODY_LINES, aside, function_pool, is_part, mostly_prints, peripheral, weak_name
from .retrieval import SourceExcerpt

_START_NAMES = {"main": 3, "run": 2, "serve": 2, "start": 2, "cli": 2, "handle": 1, "loop": 2, "repl": 2, "execute": 1, "app": 1, "game_loop": 2, "solve": 1}
_START_FILES = {"__main__": 3, "main": 3, "app": 2, "server": 2, "cli": 2, "index": 1, "run": 2, "worker": 1, "lib": 0}
CALLED_LINES = 18      # the start of each called function, enough to see what it is for
TOTAL_LINES = 110      # about what fits into the judge's prompt
_NOT_THE_PROGRAM = re.compile(r"^(?:test|bench|demo|example)|(?:test|bench(?:mark)?)s?$", re.I)
README_CHARS, MAP_CHARS, MAP_FILES, START_LINES, WHOLE_CHARS = 2200, 1500, 14, 20, 5600   # what the judge reads for a question about the whole project
_WORKS = re.compile(r"\b(?:how|architecture|overview|design|flow|pipeline|works?|features?|structure|components?|modules?|about|what|fit)\b", re.I)
_SETUP = re.compile(r"\b(?:install\w*|setup|set up|quick ?start|getting started|contribut\w*|licen[sc]e|contents|authors?|credits|requirements|prerequisites|usage|running|troubleshooting|acknowledg\w*|try it|get the code|downloads?|build(?:ing)?|run it|controls|keys|shortcuts|deploy\w*|development|screenshots?|contact)\b", re.I)
OUTLINE_CHARS = 1500
_OLD = re.compile(r"(?:^|[/_-])(?:legacy|old|deprecated|archive[sd]?|prototypes?|rough|experiments?|backup)(?:[/_-]|$)", re.I)
LEAST_CALLED = 2       # a start that calls fewer of the project's own functions shows no path


# "What happens inside X from the moment createApp is called" names one function, but people answer with how the project works.
ASKED_ABOUT_THE_PROJECT = True


@dataclass(frozen=True)
class Flow(SourceExcerpt):
    """The starting function as evidence. `text` also holds the beginnings of the functions it calls."""
    called: tuple[str, ...] = ()
    start: str = ""
    whole: bool = False    # the program starts here, so the question can be about the project as a whole
    readme: SourceExcerpt | None = None   # the part of the README that the judge reads too
    asks: str = ""         # another question than the way from start to end (angles.py)
    reason: str = ""
    wants: str = ""        # what the question is looking for (guide.py)


def _header(function):
    """The line that declares the function, just above its body."""
    lines, first = function.excerpt.source.lines, function.excerpt.first
    return next((lines[number].strip() for number in range(first - 2, max(-1, first - 8), -1)
                 if re.search(rf"\b{re.escape(function.name)}\b", lines[number])), function.name)


def _calls(function, by_name):
    """The project's own functions called here, in the order of the first call."""
    found = {}
    for match in re.finditer(r"(?:\b([A-Za-z_]\w*)\s*(?:::|\.|->)\s*)?\b([A-Za-z_]\w*)\s*(?:::<[^>]*>)?\(", function.excerpt.text):
        module, name = match[1], match[2]
        if name != _base(function) and name in by_name and not weak_name(name):
            found.setdefault(name, _nearest(by_name[name], function.excerpt.source.path, module))
    return list(found.values())


def _nearest(functions, caller, module=None):
    """Of several functions with one name the one that a call from this file most likely means.

    First the file that the call names, as window.rs in `window::run()`, then the caller's own file, then the closest folder. One
    project keeps old experiments with the same names next to the program, and the first match by path took those.
    """
    home = PurePosixPath(caller).parent.parts

    def distance(function):
        path = PurePosixPath(function.excerpt.source.path)
        folder = path.parent.parts
        shared = next((i for i, (a, b) in enumerate(zip(home, folder)) if a != b), min(len(home), len(folder)))
        named = module is not None and module.casefold() in {path.stem.casefold(), path.parent.name.casefold()}
        return not named, str(path) != caller, len(home) + len(folder) - 2 * shared, len(folder), str(path), function.excerpt.first

    return min(functions, key=distance)


def _base(function):
    """The function's own name, also for a part of a long one, such as 'the loop "while (true)" in main'."""
    return function.name.rpartition(" in ")[2]


def _reach(function, calls, limit=200):
    """How many of the project's functions run, directly or later, when this one runs."""
    seen, todo = set(), [function]
    while todo and len(seen) < limit:
        for other in calls.get((todo[-1].excerpt.source.path, todo.pop().excerpt.first), ()):
            place = other.excerpt.source.path, other.excerpt.first
            if place not in seen:
                seen.add(place)
                todo.append(other)
    return len(seen)


def _outline(function, by_name):
    """A start of more than MAX_BODY_LINES lines, told by its comments and by the lines that call the project's own functions.

    Only parts of such a function are asked about, and the part that calls most was the `--lint` option of a compiler. An answer about
    the lexer, the parser and the virtual machine cannot fit that.
    """
    source, name, first = function.excerpt.source, _base(function), function.excerpt.first
    lines = source.lines
    header = next((number for number in range(first - 1, -1, -1) if re.search(rf"\b{re.escape(name)}\s*\(", lines[number])
                   and not re.match(r"\s*(?:return|if|while|for)\b|.*;\s*$", lines[number])), None)
    if header is None:
        return None
    indent = len(lines[header]) - len(lines[header].lstrip())
    end = next((number for number in range(max(header + 1, function.excerpt.last), len(lines))
                if lines[number].strip() and len(lines[number]) - len(lines[number].lstrip()) <= indent and not re.match(r"\s*[){]", lines[number])), len(lines))
    calls, comments = {}, {}
    for number in range(header + 1, end):
        text = lines[number].strip()
        if re.match(r"(?://|#|/?\*)", text):
            if len(re.findall(r"[A-Za-z]{3,}", text)) >= 2:
                comments[number] = re.sub(r"[^\w\s.,:;()'\"/<>+=*&-]+", "", text)
        elif any(len(match[1]) > 3 and match[1] in by_name and match[1] != name and not weak_name(match[1]) for match in re.finditer(r"\b([A-Za-z_]\w*)\s*\(", text)):
            calls[number] = text
    if len(calls) < 3:
        return None
    kept, room = {}, OUTLINE_CHARS
    for group in (calls, comments):
        for number, text in group.items():
            if len(text) + 5 <= room:
                kept[number], room = text, room - len(text) - 5
    return "\n".join([lines[header].strip(), *(f"    {kept[number]}" for number in sorted(kept))])


def _short(text, limit):
    return text if len(text) <= limit else text[:limit].rsplit(None, 1)[0] + " ..."


def readme_prose(sources):
    """What the README says about how the project works, in its own order. None when there is little.

    Sentences and lists only: no pictures, badges, tables, commands or code. The opening and the sections about the way it works
    come before the rest, and sections about setup or people are left out.
    """
    readme = next((source for source in sources if PurePosixPath(source.path).stem.casefold() == "readme" and "/" not in source.path), None)
    if readme is None:
        return None
    sections, fenced = [[1, []]], False   # (rank, numbered lines)
    for number, line in enumerate(readme.lines, 1):
        text = line.strip()
        if text.startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if text.startswith("|") and not fenced:   # a table of components often says best what the parts are
            cells = [cell.strip() for cell in text.strip("|").split("|")]
            text = "" if not re.search(r"[A-Za-z]{3}", text) or set(cells[0]) <= set("-: ") else "- " + ", ".join(filter(None, cells))
        if fenced or not text or len(text) > 1200 or for_grader(text, readme.text) or re.match(r"\||!\[|\[!\[|<|\$ |---|===", text):
            continue
        text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)|<[^>]*>|[*`]", lambda match: match[1] or "", text)
        if heading := re.match(r"#+\s+(.*)", text):
            if len(sections) > 1 or sections[0][1]:   # the title itself opens the first section
                sections.append([4 if _SETUP.search(heading[1]) else 2 if _WORKS.search(heading[1]) else 3, []])
            sections[-1][1].append((number, heading[1]))
        else:
            sections[-1][1].append((number, text))
    kept, room = [], README_CHARS
    for rank, lines in sorted(sections, key=lambda section: section[0]):
        for number, text in lines if rank < 4 and len(lines) > (rank > 1) else ():
            if len(text) > room:
                break
            room -= len(text) + 1
            kept.append((number, text))
    text = "\n".join(text for _, text in sorted(kept))
    return SourceExcerpt(readme, min(kept)[0], max(kept)[0], text) if len(re.findall(r"\w+", text)) >= 30 else None


def project_map(sources, pool, start=""):
    """One line per main file: what it says about itself and the names it defines."""
    names, files, seen = {}, [], set()
    for function in pool:
        base = _base(function)
        if not weak_name(base) and not base.startswith("_"):
            names.setdefault(function.excerpt.source.path, {}).setdefault(base, None)
    top = PurePosixPath(start).parts[:1] if "/" in start else ()   # the program's own folder before others, such as old experiments
    for source in sorted((source for source in sources if source.path in names),
                         key=lambda source: (aside(source.path), PurePosixPath(source.path).parts[:len(top)] != top, -len(names[source.path]), source.path)):
        same = PurePosixPath(source.path).name, tuple(names[source.path])
        if same not in seen:   # a copied file says nothing new
            seen.add(same)
            files.append(source)
    lines, room = [], MAP_CHARS
    for source in files[:MAP_FILES]:
        about = next((text for line in source.lines[:12]
                      if (match := re.match(r"""\s*(?:"{3}|'{3}|//[!/]?|/?\*+|#(?!!|\[|include|pragma|ifndef|define))\s*(.{12,})""", line))
                      and len(re.findall(r"[A-Za-z]{2,}", text := match[1].strip(' "*/=-\u2500\u2550'))) >= 2), "")
        line = f"{source.path}: {_short(about, 90) + ' ' if about else ''}[{', '.join(list(names[source.path])[:5])}]"
        if len(line) + 1 <= room:
            room -= len(line) + 1
            lines.append(line)
    return "\n".join(sorted(lines))


def project_flow(sources, wrote=lambda excerpt: True):
    """The best starting point of a project with what it calls, or None when no path can be seen."""
    pool = [function for source in sources if not peripheral(source.path)[0] for function in function_pool(source, min_lines=1)]
    by_name = {}
    for function in pool:
        by_name.setdefault(_base(function), []).append(function)
    calls = {(function.excerpt.source.path, function.excerpt.first): _calls(function, by_name) for function in pool}
    ranked = []
    for function in pool:
        excerpt, name = function.excerpt, _base(function)
        called = calls[excerpt.source.path, excerpt.first]
        if (not wrote(excerpt) or mostly_prints(excerpt) or _NOT_THE_PROGRAM.search(name)
                or any(_NOT_THE_PROGRAM.search(other.name) for other in called)
                or _NOT_THE_PROGRAM.search(PurePosixPath(excerpt.source.path).stem)):
            continue
        if len(called) == 1:   # a thin start, such as main calling only the loop: what the loop calls belongs to the path
            called = called + [other for other in calls[called[0].excerpt.source.path, called[0].excerpt.first] if other is not function]
        stem = PurePosixPath(excerpt.source.path.casefold()).stem
        start = _START_NAMES.get(name.casefold(), 0) + _START_FILES.get(stem, 0)
        if len(called) >= LEAST_CALLED and start:
            whole = _START_NAMES.get(name.casefold(), 0) >= 2
            ranked.append((not whole, aside(excerpt.source.path), -_reach(function, calls) * (1 + start), excerpt.source.path.count("/"), excerpt.source.path, excerpt.first, function, called, whole))
    if not ranked:
        return None
    *_, function, called, whole = min(ranked, key=lambda item: item[:6])
    parts, room = [function.excerpt.text], TOTAL_LINES - min(MAX_BODY_LINES, len(function.excerpt.text.splitlines()))
    shown = []
    for other in called:
        lines = other.excerpt.text.splitlines()
        cut = lines[:CALLED_LINES]
        if room < len(cut) + 2:
            break
        room -= len(cut) + 2
        shown.append(other.name)
        parts.append("\n".join([f"--- called from there: {other.name} in {other.excerpt.source.path}", _header(other), *cut, *(["    ..."] if len(lines) > len(cut) else [])]))
    source, readme = function.excerpt, None
    if whole or ASKED_ABOUT_THE_PROJECT:
        # The question is about the project, so the answer is compared with the project. With the start alone, right answers of
        # the third tester about two whole projects got 5 and 0 of 100: one start was a side experiment, one a small check.
        readme, start = readme_prose(sources), source.text.splitlines()
        wide = "--- the main files of the project and what they define\n" + project_map(sources, pool, source.source.path)
        outline = _outline(function, by_name) if is_part(function.name) else None
        if outline is not None:   # the whole start in short, and the beginnings of what it calls
            start = outline.splitlines()
            long = [other for name in dict.fromkeys(re.findall(r"\b([A-Za-z_]\w*)\s*\(", outline)) if len(name) > 3 and name in by_name and name != _base(function) and not weak_name(name)
                    for other in [_nearest(by_name[name], source.source.path)]]
            shown = [other.name for other in long]
            parts[1:] = ["\n".join([f"--- called from there: {other.name} in {other.excerpt.source.path}", _header(other), *other.excerpt.text.splitlines()[:8], "    ..."]) for other in long]
        limit = len(start) if outline is not None else START_LINES if whole else 2 * START_LINES
        begins = "\n".join(start[:limit] + ["    ..."] * (len(start) > limit))
        if readme is not None and whole:
            # People tell the project as its README does. A start in an old folder is a small check of its own, not the program.
            told = f"What the project's own {readme.source.path} says, where parts may be planned and not built:\n{readme.text}"
            old = aside(source.source.path) or _OLD.search(source.source.path)
            parts = [told, wide] if old else [told, wide, f"--- where the program starts: {_base(function)} in {source.source.path}\n{begins}", *parts[1:]]
            shown = [] if old else shown
        elif readme is not None:
            told = f"--- what the project's own {readme.source.path} says, where parts may be planned and not built\n{readme.text}"
            parts[:1] = [begins, told, wide]
        else:
            parts[:1] = [begins, wide]
        while len(parts) > 2 and sum(map(len, parts)) > WHOLE_CHARS:   # the called functions fill the room that is left
            parts.pop()
    return Flow(source.source, source.first, source.last, "\n".join(parts), tuple(shown), _base(function), whole, readme)


# The same question in other words, so that two projects do not sound alike. The project's place in the interview chooses.
_WHOLE = (
    "Walk me through {name}: when it runs, what happens inside it, step by step, from the input to the result?",
    "Imagine a new teammate joins {name}. How would you explain what the program does first, what comes next, and what comes out at the end?",
    "Take one typical use of {name}. What happens inside the program from the moment it starts until the user has the result?",
)
_ACTION = (
    "What happens inside {name}, step by step, from the moment {start} is called until it is done?",
    "Follow one {start} call through {name}. Which parts of the project does it go through, and what comes out?",
    "Explain {start} in {name} to a new teammate: what comes in, which steps follow, and what is the result?",
)


def flow_wants(flow):
    return flow.wants or (guide.WHOLE if flow.whole else guide.path_through(flow.start))


def flow_question(name, flow, place):
    asks = _WHOLE if flow.whole else _ACTION
    return asks[place % len(asks)].format(name=name, start=flow.start)
