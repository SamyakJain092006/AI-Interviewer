"""Other ways to ask about a project than its path from start to end, each with the evidence that can settle the answer.

Testers called the questions repetitive: with three projects the same three kinds came three times. Every project now gets another
kind, chosen by what its repository can answer.
"""

from pathlib import PurePosixPath
import re

from . import guide
from .flow import Flow, _base, _calls, _header, project_map, readme_prose
from .general_questions import aside, function_pool, is_part, mostly_prints, peripheral, short_path, weak_name
from .retrieval import SourceExcerpt

ORDER = (("parts", "together", "state", "failure", "limits", "tests"),   # for the second project, the third, and so on
         ("limits", "failure", "tests", "state", "together", "parts"),
         ("together", "state", "parts", "tests", "failure", "limits"))
_LIMIT = re.compile(r"\b(?:limit\w*|not (?:yet )?(?:support\w*|implement\w*|handle\w*|cover\w*|included|built|done|written)|(?:does|do|is|are|has|have|can)(?:n't| not)\b|unsupported|outside"
                    r"|out of scope|known issues?|to-?do|roadmap|future|planned|not yet|still needs?|missing|only supports?|no support|assum\w+)\b", re.I)
_HANDLES = re.compile(r"\bexcept\b|\bcatch\b|\bErr\(|\braise\b|\bthrow\b|return (?:None|null|nil|false|False|-1)\b|err != nil|\bperror\b|\bpanic|\breject\(|ok_or|map_err|errno")
_TYPE = re.compile(r"^\s*(?:(?:pub|public|export|abstract|final|static|data|private|internal)(?:\([^)]*\))?\s+)*(?:class|struct|interface|type|enum)\s+([A-Z]\w{2,})")
_GENERIC = frozenset("add all append clear close copy create delete find get init insert load new next open pop push put read remove reset run save set size start stop update write".split())
TYPE_LINES, BODY_LINES, TEXT_CHARS = 30, 24, 5200


def _cut(text, lines):
    rows = text.splitlines()
    return "\n".join(rows[:lines] + ["    ..."] * (len(rows) > lines))


def _parts(name, sources, pool, by_name, wrote):
    shown = project_map(sources, pool)
    readme = readme_prose(sources)
    if shown.count("\n") < 3 or not pool:
        return None
    first = next((function for function in pool if function.excerpt.source.path == shown.partition(":")[0]), pool[0]).excerpt
    told = f"\n--- what the project's own {readme.source.path} says, where parts may be planned and not built\n{readme.text}" if readme else ""
    return Flow(first.source, first.first, first.last, "--- the main files of the project and what they define\n" + shown + told, (), "", True, readme,
                f"Which main parts does {name} consist of, what is each one responsible for, and how do they depend on each other?",
                f"the author can say which part of {name} does what.", guide.parts(name))


def _limits(name, sources, pool, by_name, wrote):
    readme = next((source for source in sources if PurePosixPath(source.path).stem.casefold() == "readme" and "/" not in source.path), None)
    if readme is None:
        return None
    kept, fenced, inside = [], False, False
    for number, line in enumerate(readme.lines, 1):
        text = line.strip()
        if text.startswith(("```", "~~~")):
            fenced = not fenced
        elif text.startswith("#"):
            inside = _LIMIT.search(text) is not None or re.search(r"\b(?:scope|status|next)\b", text, re.I) is not None
        elif text and not fenced and not text.startswith(("|", "![", "[!", "<")) and (inside or _LIMIT.search(text)) and sum(len(row) for _, row in kept) < 2200:
            kept.append((number, text[:600]))
    text = "\n".join(row for _, row in kept)
    if len(re.findall(r"\w+", text)) < 25:
        return None
    shown = "--- the main files of the project and what they define\n" + project_map(sources, pool)
    source = SourceExcerpt(readme, kept[0][0], kept[-1][0], text)
    return Flow(readme, source.first, source.last, f"{text}\n{shown}", (), "", True, None,
                f"What can {name} not do yet, or where does it reach its limits, and which of these would you change first?",
                f"the author knows the limits of {name} and not only its features.", guide.limits(name))


def _together(name, sources, pool, by_name, wrote):
    """Two functions of which one calls the other. How the work is divided is a decision, a single function is not."""
    pairs = []
    for function in pool:
        if weak_name(function.name) or is_part(function.name) or not wrote(function.excerpt) or function.excerpt.text.count("\n") < 4:
            continue
        for other in _calls(function, by_name):
            lines = other.excerpt.text.count("\n") + 1
            direct = re.search(rf"(?:^|[^.\w>:])(?:self\.|this\.|this->|Self::|{re.escape(PurePosixPath(other.excerpt.source.path).stem)}(?:::|\.))?{re.escape(_base(other))}\s*\(",
                               function.excerpt.text, re.M)   # not a method of some other object with the same name
            if direct and _base(other).casefold() not in _GENERIC and other is not function and lines >= 5 and not weak_name(other.name) and not is_part(other.name) and not mostly_prints(other.excerpt):
                pairs.append((aside(function.excerpt.source.path), function.excerpt.source.path == other.excerpt.source.path, -min(lines, 20),
                              function.excerpt.source.path, function.excerpt.first, function, other))
    if not pairs:
        return None
    *_, function, other = min(pairs, key=lambda pair: pair[:5])
    place = short_path(function.excerpt.source.path)
    text = "\n".join([_cut(function.excerpt.text, 2 * BODY_LINES), f"--- called from there: {other.name} in {other.excerpt.source.path}", _header(other), _cut(other.excerpt.text, 2 * BODY_LINES)])
    source = function.excerpt
    return Flow(source.source, source.first, source.last, text[:TEXT_CHARS], (other.name,), function.name, False, None,
                f"In {place} of {name}, {function.name} calls {other.name}. How do the two divide the work, and what goes from one to the other and back?",
                "the author can explain how two parts work together, and not only one of them.", guide.together(place, name, function.name, other.name))


def _state(name, sources, pool, by_name, wrote):
    """A type of the project with the functions that use it."""
    found = []
    for source in sources:
        if peripheral(source.path)[0]:
            continue
        for number, line in enumerate(source.lines, 1):
            match = _TYPE.match(line)
            if match is None or re.search(r"Error|Exception", line) or re.search(r"(?:Error|Exception|Status|Result|Kind|Tests?)$", match[1]):   # little to hold
                continue
            own = SourceExcerpt(source, number, min(len(source.lines), number + TYPE_LINES - 1), "\n".join(source.lines[number - 1:number + TYPE_LINES - 1]))
            users = [function for function in pool if re.search(rf"\b{match[1]}\b", function.excerpt.text + _header(function)) and not weak_name(function.name)]
            if len(users) >= 2 and wrote(own):
                found.append((aside(source.path), -min(len(users), 8), source.path, number, match[1], own, users))
    if not found:
        return None
    *_, type_name, own, users = min(found, key=lambda item: item[:4])
    text = "\n".join([own.text, *(f"--- used in {user.name} in {user.excerpt.source.path}\n{_header(user)}\n{_cut(user.excerpt.text, 12)}" for user in users[:5])])
    return Flow(own.source, own.first, own.last, text[:TEXT_CHARS], (), type_name, False, None,
                f"{short_path(own.source.path)} of {name} defines {type_name}. What does it hold, who creates or changes it, and what would go wrong if two parts disagreed about it?",
                f"the author knows which data {name} keeps and who is responsible for it.", guide.state(short_path(own.source.path), name, type_name))


def _failure(name, sources, pool, by_name, wrote):
    found = [(aside(function.excerpt.source.path), -min(len(_HANDLES.findall(function.excerpt.text)), 6), function.excerpt.source.path, function.excerpt.first, function)
             for function in pool if wrote(function.excerpt) and not weak_name(function.name) and not is_part(function.name)
             and len(_HANDLES.findall(function.excerpt.text)) >= 2 and function.excerpt.text.count("\n") >= 5]
    if not found:
        return None
    function = min(found, key=lambda item: item[:4])[-1]
    source, parts = function.excerpt, []
    for other in _calls(function, by_name):   # a failure often starts in a function that this one calls
        part = f"--- called from there: {other.name} in {other.excerpt.source.path}\n{_header(other)}\n{_cut(other.excerpt.text, BODY_LINES)}"
        if len(source.text) + sum(map(len, parts)) + len(part) < TEXT_CHARS:
            parts.append(part)
    return Flow(source.source, source.first, source.last, "\n".join([source.text, *parts[:4]]), (), function.name, False, None,
                f"What can go wrong in {function.name} ({short_path(source.source.path)} of {name}), and what does the program do in each of these cases?",
                "the author has thought about failures and not only about the normal case.", guide.failure(short_path(source.source.path), name, function.name))


def _tests(name, sources, pool, by_name, wrote):
    names, first, places = [], None, []
    for source in sources:
        for number, line in enumerate(source.lines, 1):
            match = re.search(r"\b(?:def|fn|func|void)\s+(test_?\w{3,}|Test[A-Z]\w+)\s*\(|\b(?:it|test)\(\s*['\"`]([^'\"`]{8,90})", line)
            before = "\n".join(source.lines[max(0, number - 4):number - 1])
            plain = re.search(r"\bfn\s+(\w{4,})\s*\(", line) if "#[test]" in before else None
            label = match[1] or match[2] if match else plain[1] if plain else None
            if label and label not in names:
                names.append(label)
                places.append((source, number))
                first = first or (source, number)
    if len(names) < 4:
        return None
    source, number = first
    last = min(len(source.lines), number + 25)
    own = SourceExcerpt(source, number, last, "\n".join(source.lines[number - 1:last]))
    if not wrote(own):
        return None
    # The names alone left 44% of written answers unsettled for a second reader, so the judge sees what the tests do.
    starts = {(item.path, line) for item, line in places}
    shown, room = [], TEXT_CHARS - 1200
    spread = places[::max(1, len(places) // 14)] if len(places) > 14 else places
    for item, line in spread:
        rows = []
        for near in range(line, min(len(item.lines), line + 16) + 1):
            text = item.lines[near - 1]
            if near > line and ((item.path, near) in starts or text.strip() and not text.startswith((" ", "\t"))):
                break   # the next test, or the end of this one
            if item.lines[near - 1].strip():
                rows.append(item.lines[near - 1][:160])
        block = "\n".join(rows)
        if len(block) > room:
            break
        room -= len(block) + 1
        shown.append(block)
    text = "--- what the project's tests do\n" + "\n".join(shown) + "\n--- the names of all tests\n" + ", ".join(names[:60])[:1100]
    return Flow(source, number, last, text[:TEXT_CHARS], (), "", True, None,
                f"What do the tests of {name} check, which of them protects you most, and what do they leave out?",
                f"the author can say what makes them trust {name}.", guide.tests(name))


_KINDS = {"parts": _parts, "limits": _limits, "together": _together, "state": _state, "failure": _failure, "tests": _tests}


def angles(name, sources, wrote=lambda excerpt: True, place=0):
    """Up to two questions of other kinds, as (kind, Flow). The project's place in the interview chooses which come first."""
    pool = [function for source in sources if not peripheral(source.path)[0] for function in function_pool(source, min_lines=1)]
    by_name = {}
    for function in pool:
        by_name.setdefault(_base(function), []).append(function)
    for kind in ORDER[place % len(ORDER)]:
        found = _KINDS[kind](name, sources, pool, by_name, wrote)
        if found is not None:
            yield kind, found
