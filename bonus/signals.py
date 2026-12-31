"""Limit evidence to concrete code and configuration signals."""

from functools import lru_cache
import ast
from io import StringIO
from pathlib import PurePosixPath
import re
import tokenize

from ai_interviewer.assessment import LANGUAGES, demonstrates

from .imports import shows
from .privacy import EMAIL
from .vocabulary import entry_for

_IGNORED = {"vendor", "vendors", "vendored", "third_party", "third-party", "node_modules", "dist",
            "build", "generated", "external", "dependencies", "deps", "target"}
_MARKED = re.compile(r"\b(?:generated (?:by|from|code|file)|(?:auto|code)[ -]?generated|do not edit)\b", re.I)
_COPIED = re.compile(r"\b(?:copied|mirrored|vendored|imported verbatim) from\b", re.I)
_LICENSE = re.compile(r"\b(?:copyright|SPDX-License-Identifier|licensed under)\b", re.I)
_FRAMEWORKS = {
    "flask": r"\bFlask\s*\(|\bfrom flask import\b",
    "django": r"\bfrom django[. ]|\bdjango\.setup\(",
    "fastapi": r"\bFastAPI\s*\(|\bfrom fastapi import\b",
    "react": r"""\bfrom ['"]react['"]|\bReact\.(?:useState|createElement)\b""",
    "express": r"\bexpress\s*\(",
    "pytest": r"\bpytest\.(?:fixture|raises|mark)\b",
    "unittest": r"\bunittest\.(?:TestCase|main)\b",
    "postgresql": r"\b(?:psycopg\w*|pg_connect|CREATE\s+EXTENSION)\b",
    "sqlite": r"\b(?:sqlite3|sqlite\.connect)\b",
    "terraform": r'^\s*(?:resource|provider|module)\s+"\w+',
    "kubernetes": r"^\s*apiVersion:\s*(?:apps/|batch/)?v\d",
    "github actions": r"^\s*(?:-\s*)?(?:uses|run):\s*\S",
    "ci/cd": r"^\s*(?:-\s*)?(?:uses|run):\s*\S",
}
_CONFIG = {".tf", ".yaml", ".yml"}
# Topics that patterns in the code can show. Only a whole term counts: "dom-accessibility-api" is a library, not an API.
_TOPIC = re.compile(r"(?:docker|containers?|(?:unit |automated |integration )?test(?:s|ing)|(?:rest(?:ful)?|web|http) ?(?:apis?|services?)?|http|sql|sqlite|postgresql|(?:relational|sql) databases?|etl|csv|"
                    r"data (?:quality|validation|cleaning|structures?)|request validation|validation|storage|object[- ]oriented(?: programming| design)?|oop|redis|html|css|responsive.*|algorithms?|"
                    r"concurrency|multi-?threading|parallel\w*|async\w*|operating systems?|systems programming|posix|unix|command line|machine learning|deep learning|neural networks?|json|front-?end|back-?end|dom)", re.I)
# Languages that the interview system does not read, but whose files say plainly which language they are.
MORE = {".php", ".swift", ".scala", ".dart", ".lua", ".ex", ".exs", ".r", ".hs", ".jl", ".vue", ".svelte", ".kts", ".erl", ".clj", ".ps1", ".sol", ".zig",
        ".nim", ".groovy", ".pyi", ".graphql", ".proto"}
CODE = LANGUAGES.keys() | MORE


@lru_cache(maxsize=1024)
def language(term):
    """The file endings of a programming language, or None for anything else."""
    entry = entry_for(term)
    if entry is None or entry["kind"] != "language":
        return None
    known = {suffix for suffix, name in LANGUAGES.items() if name.casefold() == entry["name"].casefold()}
    return known or {suffix.casefold() for suffix in entry["extensions"]} & MORE or None


# Named in many ads, but no line of code shows them reliably. A person has to ask.
_NOT_IN_CODE = re.compile(r"(?:git|github|gitlab|windows|macos|linux|linux mint|android studio|azure devops|visual studio.*|intellij.*|figma|sap|salesforce|tableau|power bi|splunk|datadog|"
                          r"design patterns?|micro-?services?|serverless|distributed systems?|embedded systems?|real[- ]time systems?|networking|tcp/ip|version control|code reviews?|"
                          r"functional programming|event[- ]driven|continuous .*|test[- ]driven development|tdd|bdd|end-to-end tests?|data (?:pipelines?|mode(?:l|ll)ing)|computer (?:vision|graphics)|"
                          r"image processing|natural language processing|nlp|mlops|gis|rtos|fpga|cryptography|infrastructure as code|responsive.*|cross[- ]browser.*|message queues?|soap|tls|ssl|"
                          r"s3|ec2|ecs|eks|rds|lambda|fargate|step functions)", re.I)


def can_show(term):
    """Is there a kind of line that would show this? Otherwise a person decides."""
    return not _NOT_IN_CODE.fullmatch(term)


def eligible_path(path):
    file = PurePosixPath(path)
    parts = file.as_posix().casefold().split("/")
    return (not EMAIL.search(path) and not any(ord(char) < 32 or ord(char) == 127 for char in path)
            and not _IGNORED.intersection(parts)
            and not re.search(r"(?:^|[._-])(?:generated|min|bundle)(?:[._-]|$)", parts[-1])
            and (file.suffix.casefold() in CODE | _CONFIG
                 or file.name.casefold().startswith("dockerfile") or file.suffix.casefold() == ".dockerfile"))


def excluded_file(lines):
    header = "\n".join(lines[:20])
    if _COPIED.search(header):
        return "copied"
    if _MARKED.search(header) or header.startswith("version https://git-lfs.github.com/spec/"):
        return "generated"
    if any(len(line) > 500 for line in lines) and len(lines) < 8:
        return "minified"
    return None


def code_lines(path, text):
    """Mask non-code without shifting the cited line numbers."""
    suffix = PurePosixPath(path).suffix.casefold()
    if suffix == ".py":
        lines = [list(line) for line in text.split("\n")]
        try:
            ast.parse(text)   # notes saved as .py are not Python
            for token in tokenize.generate_tokens(StringIO(text).readline):
                if tokenize.tok_name[token.type] not in {"COMMENT", "STRING", "FSTRING_MIDDLE", "TSTRING_MIDDLE"}:
                    continue
                first, start = token.start
                last, end = token.end
                for row in range(first - 1, last):
                    left = start if row == first - 1 else 0
                    right = end if row == last - 1 else len(lines[row])
                    lines[row][left:right] = [" "] * (right - left)
        except (tokenize.TokenError, SyntaxError, ValueError, RecursionError, MemoryError):
            return []
        return ["".join(line) for line in lines]
    if suffix in {".yaml", ".yml", ".tf"} or PurePosixPath(path).name.casefold().startswith("dockerfile"):
        return text.split("\n")
    non_code = re.compile(
        r"""/\*[\s\S]*?(?:\*/|\Z)|<!--[\s\S]*?(?:-->|\Z)|"""
        r"""//[^\n]*|^\s*--[^\n]*|"(?:[^"\\]|\\[\s\S])*"|"""
        r"""'(?:[^'\\]|\\[\s\S])*'|`[^`]*`""", re.M
    )
    return non_code.sub(lambda item: "".join("\n" if char == "\n" else " " for char in item[0]), text).split("\n")


def substantive(line):
    stripped = line.strip()
    return (bool(re.search(r"[A-Za-z0-9]", stripped))
            and not stripped.startswith(("#", "//", "/*", "*", "--", "<!--", "'''", '"""'))
            and not _LICENSE.search(stripped))


_KEYWORD = re.compile(r"\b(?:import|export|require|from|use|using|extern|gem)\b|#\s*include\b")


def import_lines(path, visible):
    """Numbers of the lines that really import something. The masked text decides, so an import shown inside a string does not count."""
    if not path.endswith(".go"):
        return {number for number, line in enumerate(visible, 1) if _KEYWORD.search(line)}
    found, inside = set(), False
    for number, line in enumerate(visible, 1):
        if inside or re.match(r"\s*import\b", line):
            found.add(number)
        inside = (inside or bool(re.match(r"\s*import\s*\(", line))) and not line.strip().startswith(")")
    return found


def matches(term, path, line, *, workflow=False, raw="", roots=frozenset()):
    """`line` has its strings and comments masked. `raw` is the same line as written when it is an import, for the name in it."""
    suffix = PurePosixPath(path).suffix.casefold()
    endings = language(term)
    if endings is not None:
        return suffix in endings and substantive(line)
    if raw and shows(term, path, raw, roots):
        return True
    if not substantive(line) or not (term.casefold() in _FRAMEWORKS or _TOPIC.fullmatch(term)):
        return False
    key = term.casefold()
    if key in {"github actions", "ci/cd"} and not workflow:
        return False
    if key in _FRAMEWORKS:
        return re.search(_FRAMEWORKS[key], line) is not None
    if key in {"docker", "containers"}:
        return demonstrates(term, path, line) and bool(re.match(
            r"\s*(?:FROM|RUN|COPY|ADD|ENTRYPOINT|CMD|WORKDIR|ENV|USER|EXPOSE)\s+\S", line, re.I))
    return demonstrates(term, path, line)
