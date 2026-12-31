"""Select line-preserving function excerpts from prepared, committed sources."""

import ast
from bisect import bisect_right
from dataclasses import dataclass
from functools import lru_cache
from itertools import zip_longest
from pathlib import PurePosixPath
import re

from . import guide
from .retrieval import SourceExcerpt, terms


MIN_BODY_LINES = 5
MAX_BODY_LINES = 80
# A longer function is too much for one question and for the judge's prompt. Its loops and branches of this size are
# asked about instead.
PART_LINES = (6, MAX_BODY_LINES)
MAX_PARTS = 8
FUNCTIONS_PER_PROJECT = 3

_NAME = r"[A-Za-z_$][\w$]*"
_PYTHON = re.compile(rf"^\s*(?:async\s+)?def\s+({_NAME})\s*\(")
_JS = re.compile(
    rf"^[ \t]*(?:export\s+(?:default\s+)?)?(?:async\s+)?function\s*\*?\s*(?P<function>{_NAME})\s*\("
    rf"|^[ \t]*(?:(?:export|const|let|var|async|static|readonly|public|private|protected)\s+)*"
    rf"(?P<arrow>{_NAME})\s*[:=]\s*(?:async\s+)?(?=\(|{_NAME}\s*=>)"
    rf"|^[ \t]*(?:(?:async|static|get|set|public|private|protected|override)\s+)*"
    rf"(?P<method>{_NAME})\s*\(",
    re.M,
)
_GO = re.compile(rf"^[ \t]*func\s+(?:\([^()\n]+\)\s+)?({_NAME})(?:\[[^\n]*?\])?\s*\(", re.M)
_RUST = re.compile(
    rf"^[ \t]*(?:pub(?:\([^\n)]*\))?\s+)?(?:(?:async|unsafe|const|extern)\s+)*"
    rf"fn\s+({_NAME})(?:<[^\n]*?>)?\s*\(", re.M
)
_TYPED = re.compile(
    rf"^[ \t]*(?:(?:(?!(?:return|throw|new|else)\b)[\w:]+(?:<[^;{{}}\n]*?>)?"
    rf"(?:\[\])?[ \t]+)+[&* \t]*)?(?P<name>{_NAME}(?:::{_NAME})*)\s*\(",
    re.M
)
_KOTLIN = re.compile(
    rf"^[ \t]*(?:(?:public|private|protected|internal|override|open|inline|suspend|operator|final|abstract|tailrec|infix)\s+)*"
    rf"fun\s+(?:<[^\n>]*>\s*)?(?:[\w.<>?, ]+\.)?({_NAME})\s*\(", re.M)
_KOTLIN_SUFFIX = re.compile(r"\s*(?::\s*[^={}\n]+)?\s*\{")
_JS_SUFFIX = re.compile(r"\s*(?::\s*[^;{}=\n]+)?\s*(?P<arrow>=>\s*)?\{")
_TYPED_SUFFIX = re.compile(
    r"\s*(?:(?:const|noexcept|override|final)\b\s*|[&]+\s*)*"
    r"(?:(?:throws\s+|->\s*)[^;{}\n]+\s*)?\{"
)
_GO_SUFFIX = re.compile(r"\s*(?:\([^;{}]*?\)|[\w\[\]*., \t]+)?\s*\{")
_RUST_SUFFIX = re.compile(r"\s*(?:->[^;{}]+)?(?:where\s+[^;{}]+)?\s*\{")
_BRACED = {
    **dict.fromkeys((".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"), (_JS, _JS_SUFFIX)),
    **dict.fromkeys((".java", ".cs", ".c", ".h", ".cc", ".cpp", ".cxx", ".hh", ".hpp", ".hxx"),
                    (_TYPED, _TYPED_SUFFIX)),
    ".go": (_GO, _GO_SUFFIX),
    ".rs": (_RUST, _RUST_SUFFIX),
    ".kt": (_KOTLIN, _KOTLIN_SUFFIX),
}
FUNCTION_SUFFIXES = {".py", *_BRACED}
_CONTROL = {"if", "else", "for", "while", "switch", "catch", "with", "try", "do", "synchronized",
            "lock", "using", "foreach", "match", "loop", "when", "return", "throw", "namespace"}
_NON_SOURCE_DIRS = {
    "test", "tests", "__tests__", "testdata", "spec", "specs", "__mocks__", "vendor", "vendors",
    "vendored", "node_modules", "third_party", "third-party", "thirdparty", "external", "deps",
    "generated", "gen", "dist", "build", "target", "obj",
}
_NON_SOURCE_NAME = re.compile(
    r"(?:^(?:test|spec|generated)[_.-]|[_.-](?:test|spec|min|generated|gen|g|designer|pb)\.[^.]+$)",
    re.I,
)
_TEST_CLASS = re.compile(r"(?:^Test[A-Z]|(?:Test|Tests|Spec|Specs)\.[^.]+$)")
_GENERATED = re.compile(r"(?im)^\s*(?://+|#|/\*+|\*)[^\n]*(?:@generated|auto.generated|"
                        r"automatically generated|code generated|do not edit)")

# Mask comments and literals before matching delimiters. Preserve character
# offsets so conditions and excerpts can be copied from the original source.
_PERIPHERAL_DIRS = {"demo", "demos", "scripts", "example", "examples", "sample", "samples", "bench", "benches",
                    "benchmark", "benchmarks", "test", "tests", "doc", "docs", "tutorial", "tutorials", "fixtures",
                    "extras", "tools", ".github"}
_ASIDE = re.compile(r"(?:^|[-_ ])(?:old|legacy|rough|experiments?|prototypes?|playground|examples?|demos?|red ?team|bench(?:mark)?s?|scripts?|tools?|sandbox|archive|attic"
                    r"|tutorials?|practice|labs?|drafts?|rehearsal|scratch|samples?|misc|tests?)(?:$|[-_ ])", re.I)
_PERIPHERAL_STEMS = ("demo", "bench", "__init__", "test", "conf", "setup")
# Entry points and boilerplate say little about how a project works.
_WEAK_NAME = re.compile(r"(?:main|__\w+__|build_parser|make_parser|parse_args|usage|print_help|toString|equals|hashCode)\Z")
_LITERAL = re.compile(
    r"//[^\n]*|/\*[\s\S]*?\*/|\"(?:\\[\s\S]|[^\"\\])*\""
    r"|'(?:\\[^\n]|[^'\\\n])'|`(?:\\[\s\S]|[^`\\])*`"
)
_IF = re.compile(r"\bif\s*")
_DELIMITER = re.compile(r"[(){}]")


@dataclass(frozen=True)
class Function:
    name: str
    condition: str
    excerpt: SourceExcerpt

    def questions(self, place=0):
        """The question and its follow-up. `place` chooses between wordings, so that an interview does not repeat one sentence."""
        path = short_path(self.excerpt.source.path)
        primary = (f"In {path}, what does {self.name} do, and how does it do it?",
                   f"Take {self.name} in {path}. What is its job, and which steps does it go through?",
                   f"Which part of the work does {self.name} in {path} do, and how?")[place % 3]
        if self.condition:
            follow = f"In {path}, what happens in {self.name} when {self.condition}?"
        else:
            follow = f"In {path}, what does {self.name} return or change, and why?"
        return primary, follow

    def spoken(self, place=0):
        """The question and its follow-up as they are asked."""
        path = short_path(self.excerpt.source.path)
        return (guide.function(self.name, path, place),
                guide.case(self.name, path, self.condition) if self.condition else guide.result(self.name, path))


def short_path(path):
    """A file as people say it: with its folder, but without the whole way to it. The evidence has the full path."""
    parts = " ".join(path.split()).split("/")
    return "/".join(parts if len(parts) <= 3 and len("/".join(parts)) <= 40 else parts[-2:] if len("/".join(parts[-2:])) <= 40 else parts[-1:])


def peripheral(path):
    """Sort key that puts a project's own source before its examples, docs, scripts and tests."""
    file = PurePosixPath(path.casefold())
    return (bool(_PERIPHERAL_DIRS.intersection(file.parts[:-1])
                 or file.stem.startswith(_PERIPHERAL_STEMS)), path)


def aside(path):
    """A folder that is named as something next to the program, such as experiments, benchmarks or an older version.

    It may still hold all the code there is, so this only orders files and never leaves one out.
    """
    return any(_ASIDE.search(part.replace("redteam", "red team")) for part in PurePosixPath(path).parent.parts)


def is_part(name):
    """A loop or branch inside a long function, as _part_name writes it."""
    return name.startswith("the ") and '"' in name


def weak_name(name):
    if is_part(name):
        name = name.rpartition('" in ')[2]
    return _WEAK_NAME.match(name.rpartition("::")[2]) is not None


def _part_name(kind, header, function):
    """The loop "while (i < count)" in parse_tokens. Named by its code, which its author remembers better than a line."""
    header = " ".join(header.split()).rstrip(" {:").replace('"', "'")
    if len(header) > 70:
        header = header[:69].rsplit(" ", 1)[0] + "…"
    noun = "loop" if kind in {"for", "while", "loop"} else "branch" if kind == "if" else "block"
    return f'the {noun} "{header}" in {function}'


def _outermost(parts):
    """Of nested parts the largest that fits, in reading order."""
    low, high = PART_LINES
    fitting = sorted((part for part in parts if low <= part[2] - part[1] + 1 <= high), key=lambda part: (part[1], -part[2]))
    chosen = []
    for part in fitting:
        if not chosen or part[1] > chosen[-1][2]:
            chosen.append(part)
    # The same header can stand twice in one function.
    order, names = {}, [part[0] for part in chosen]
    named = []
    for name, *place in chosen:
        order[name] = order.get(name, 0) + 1
        if names.count(name) > 1:
            if order[name] > 3:
                continue
            name = f"the {('first', 'second', 'third')[order[name] - 1]} {name.removeprefix('the ')}"
        named.append((name, *place))
    return named[:MAX_PARTS]


def _python_parts(source, lines, function):
    parts = []
    for node in ast.walk(function):
        kind = {ast.For: "for", ast.AsyncFor: "for", ast.While: "while", ast.If: "if"}.get(type(node))
        header = lines[node.lineno - 1].strip() if kind else ""
        if not kind or not header.endswith(":") or not re.match(r"(?:async\s+for|for|while|if)\b", header):
            continue
        inner = min((child for child in ast.walk(node) if isinstance(child, ast.If) and child is not node),
                    key=lambda child: (child.lineno, child.col_offset), default=None)
        parts.append((_part_name(kind, header, function.name), node.lineno, node.end_lineno,
                      ast.get_source_segment(source.text, inner.test) if inner else ""))
    return _outermost(parts)


_PART = re.compile(r"\b(for|while|if|switch|match|loop)\b")


def _braced_parts(code, original, pairs, newlines, function, start, stop, bare):
    parts = []
    for match in _PART.finditer(code, start, stop):
        kind, place = match[1], match.end()
        while place < stop and code[place].isspace():
            place += 1
        if not bare or code[place:place + 1] == "(" and kind != "match":
            end = pairs.get(place)
            opening = -1 if end is None else end + 1
            while 0 <= opening < stop and code[opening].isspace():
                opening += 1
            if bare and code[opening:opening + 1] != "{":   # Go and Rust: "if (a) && b {"
                opening = code.find("{", place, stop)
        else:
            opening = code.find("{", match.end(), stop)
        closing = pairs.get(opening) if opening >= 0 and code[opening:opening + 1] == "{" else None
        if closing is None or closing > stop or opening - match.start() > 300:
            continue
        first, last = bisect_right(newlines, match.start()) + 1, bisect_right(newlines, closing) + 1
        parts.append((_part_name(kind, original[match.start():opening], function), first, last,
                      _brace_condition(code, original, pairs, opening + 1, closing, bare)))
    return _outermost(parts)


def _python_bodies(source, lines, min_lines):
    try:
        tree = ast.parse(source.text)
    except (SyntaxError, ValueError, RecursionError):
        return
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not _PYTHON.match(lines[node.lineno - 1]):
            continue
        first, last = node.body[0].lineno, node.end_lineno
        if last - first + 1 > MAX_BODY_LINES:
            yield from _python_parts(source, lines, node)
        if not min_lines <= last - first + 1 <= MAX_BODY_LINES:
            continue
        branch = min((child for child in ast.walk(node) if isinstance(child, ast.If)),
                     key=lambda child: (child.lineno, child.col_offset), default=None)
        condition = ast.get_source_segment(source.text, branch.test) if branch else ""
        yield node.name, first, last, condition


def _closing_delimiters(code):
    stacks = {"(": [], "{": []}
    closing = {")": "(", "}": "{"}
    pairs = {}
    for match in _DELIMITER.finditer(code):
        char = match[0]
        if char in stacks:
            stacks[char].append(match.start())
        elif stacks[closing[char]]:
            pairs[stacks[closing[char]].pop()] = match.start()
    return pairs


def _brace_condition(code, original, pairs, start, stop, bare_conditions):
    for branch in _IF.finditer(code, start, stop):
        begin = branch.end()
        if bare_conditions:
            end = code.find("{", begin, stop)
            if end != -1:
                return original[begin:end]
        elif code[begin:begin + 1] == "(":
            end = pairs.get(begin, stop)
            if end < stop:
                return original[begin + 1:end]
    return ""


def _braced_bodies(source, suffix, min_lines):
    original = source.text
    code = _LITERAL.sub(lambda match: re.sub(r"[^\n]", " ", match[0]), original)
    pairs = _closing_delimiters(code)
    newlines = [match.start() for match in re.finditer("\n", code)]
    declaration, ending = _BRACED[suffix]
    for match in declaration.finditer(code):
        name = match[match.lastgroup or 1]
        if name in _CONTROL:
            continue
        parameters = match.end() if match.lastgroup == "arrow" else match.end() - 1
        if match.lastgroup == "arrow" and code[parameters:parameters + 1] != "(":
            parameter = re.match(_NAME, code[parameters:])
            after_parameters = parameters + parameter.end() if parameter else None
        else:
            end = pairs.get(parameters)
            after_parameters = end + 1 if end is not None else None
        if after_parameters is None:
            continue
        header_end = ending.match(code, after_parameters)
        if header_end is None or (declaration is _JS
                                  and bool(header_end["arrow"]) != (match.lastgroup == "arrow")):
            continue
        opening = header_end.end() - 1
        closing = pairs.get(opening)
        if closing is None:
            continue
        body = original[opening + 1:closing]
        start = opening + 1 + len(body) - len(body.lstrip())
        stop = opening + len(body.rstrip())
        if start > stop:
            continue
        first = bisect_right(newlines, start) + 1
        last = bisect_right(newlines, stop) + 1
        if last - first + 1 > MAX_BODY_LINES:
            yield from _braced_parts(code, original, pairs, newlines, name, start, closing, suffix in {".go", ".rs"})
        if min_lines <= last - first + 1 <= MAX_BODY_LINES:
            condition = _brace_condition(code, original, pairs, start, closing, suffix in {".go", ".rs"})
            yield name, first, last, condition


@lru_cache(maxsize=4096)
def _bodies(source, min_lines):
    """(name, first, last, condition) of each function in a file. Parsed once, because many questions look here."""
    suffix = PurePosixPath(source.path.casefold()).suffix
    return tuple(_python_bodies(source, source.lines, min_lines) if suffix == ".py" else _braced_bodies(source, suffix, min_lines))


def enclosing_function(source, line):
    """Return the smallest function that contains a line, also in test files."""
    suffix = PurePosixPath(source.path.casefold()).suffix
    if suffix not in FUNCTION_SUFFIXES or any("\r" in text for text in source.lines):
        return None
    around = [body for body in _bodies(source, 1) if body[1] <= line <= body[2]]
    if not around:
        return None
    name, first, last, condition = min(around, key=lambda body: (body[2] - body[1], body[1]))
    return Function(name, " ".join((condition or "").split()),
                    SourceExcerpt(source, first, last, "\n".join(source.lines[first - 1:last])))


def function_pool(source, *, min_lines=MIN_BODY_LINES):
    path = PurePosixPath(source.path.casefold())
    if (path.suffix not in FUNCTION_SUFFIXES or _NON_SOURCE_DIRS.intersection(path.parts[:-1])
            or _NON_SOURCE_NAME.search(path.name) or _TEST_CLASS.search(PurePosixPath(source.path).name)
            or _GENERATED.search(source.text[:4096])
            or re.search(r"[\x00-\x1f\x7f]", source.path)):
        return
    lines = source.lines
    # Python accepts bare CR as a newline. Snapshot evidence counts LF lines.
    if any("\r" in line for line in lines):
        return
    for name, first, last, condition in _bodies(source, min_lines):
        if path.suffix == ".rs" and any(re.search(r"#\[[\w:]*test\b", line) for line in lines[max(0, first - 5):first]):
            continue   # Rust keeps unit tests next to the code
        excerpt = SourceExcerpt(source, first, last, "\n".join(lines[first - 1:last]))
        yield Function(name, " ".join((condition or "").split()), excerpt)


def _whole_script(sources):
    """For a project without any function, ask about its main file as a whole."""
    scripts = [source for source in sources if source.lines and not any("\r" in line for line in source.lines)
               and PurePosixPath(source.path.casefold()).suffix in FUNCTION_SUFFIXES | {".sh", ".sql", ".rb"}
               and not re.search(r"[\x00-\x1f\x7f]", source.path)]
    if not scripts:
        return []
    source = min(scripts, key=lambda item: (peripheral(item.path)[0], -len(item.lines), item.path))
    last = min(len(source.lines), MAX_BODY_LINES)
    return [Function("the script", "", SourceExcerpt(source, 1, last, "\n".join(source.lines[:last])))]


_PRINTS = re.compile(r"^\s*(?:\w+(?:\.|::|->))*(?:e?print(?:ln|f)?!?|fprintf|fputs|puts|echo|write_?line|console\.\w+|cout\b)\W", re.I)


def mostly_prints(excerpt):
    """A help text or a banner. There is nothing in it to explain."""
    lines = [line for line in excerpt.text.splitlines() if re.search(r"\w", line)]
    return bool(lines) and 2 * sum(bool(_PRINTS.match(line)) for line in lines) > len(lines)


def select_functions(preparation, *, max_pairs, reserved_questions=()):
    """Round-robin through ranked functions in preparation's project order."""
    if max_pairs <= 0:
        return []
    ranked = []
    for project in preparation.projects:
        if project.repository is None:
            continue
        query = terms(" ".join([*(claim.text for claim in project.match.claims),
                                *preparation.requirements])).keys()

        # In a team project, ask about the candidate's own code before a teammate's.
        wrote = project.ownership.wrote if project.ownership is not None else lambda excerpt: True

        def rank(function):
            excerpt = function.excerpt
            overlap = query & terms(f"{function.name} {excerpt.text}").keys()
            return (not wrote(excerpt), peripheral(excerpt.source.path)[0], aside(excerpt.source.path), weak_name(function.name), mostly_prints(excerpt), -len(overlap),
                    excerpt.source.path, excerpt.first)

        functions = sorted((function for source in project.repository.sources
                            for function in function_pool(source)), key=rank)
        functions = (functions or [function for source in project.repository.sources
                                   for function in function_pool(source, min_lines=1)]
                     or _whole_script(project.repository.sources))
        functions = [function for function in functions if wrote(function.excerpt)] or functions
        # Overloads and cross-repo paths can produce identical question text.
        # Deduplicate before the per-project cap so asked() can bind each pair.
        # A copied file (backups, one folder for each release) has the same functions again: one question is enough.
        unique = {}
        for function in functions:
            unique.setdefault((function.name.casefold(), function.excerpt.source.path.rpartition("/")[2].casefold()), function)
        ranked.append(list(unique.values())[:FUNCTIONS_PER_PROJECT])
    selected = []
    seen = {" ".join(question.split()).casefold() for question in reserved_questions}
    for row in zip_longest(*ranked):
        for function in row:
            if function is None:
                continue
            keys = {question.casefold() for question in function.questions()}
            if keys & seen:
                continue
            selected.append(function)
            seen.update(keys)
            if len(selected) == max_pairs:
                return selected
    return selected
