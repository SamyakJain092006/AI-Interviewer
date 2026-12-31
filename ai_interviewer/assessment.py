"""Committed-code signals for design probes, requirement links and résumé claims."""

import ast
from dataclasses import dataclass
from pathlib import PurePosixPath
import re

from . import guide
from .general_questions import MIN_BODY_LINES, aside, enclosing_function, function_pool, is_part, mostly_prints, peripheral, short_path, weak_name
from .ownership import is_code
from .retrieval import SourceExcerpt, terms


LANGUAGES = {".py": "Python", ".java": "Java", ".cs": "C#", ".js": "JavaScript", ".mjs": "JavaScript",
             ".cjs": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript", ".jsx": "JavaScript",
             ".go": "Go", ".rs": "Rust", ".kt": "Kotlin", ".rb": "Ruby", ".c": "C", ".cc": "C++", ".cpp": "C++", ".cxx": "C++",
             ".hpp": "C++", ".hh": "C++", ".hxx": "C++",
             ".sql": "SQL", ".html": "HTML", ".css": "CSS", ".sh": "Shell"}
_REQUIREMENT_PATTERNS = (
    (r"\b(?:testing|unit tests?|automated tests?)\b",
     r"\b(?:assert\w*|expect)!?\s*\(|^\s*assert\b|\bt\.(?:Error|Fatal)f?\(|(?-i:\b(?:CHECK|EXPECT|REQUIRE|ASSERT)(?:_[A-Z_]+)?\()"),
    (r"\b(?:REST|HTTP|Node\.js)\b", r"\b(?:do_GET|do_POST|createServer|send_response|HttpServer|http\.server)\b"),
    (r"\b(?:SQL|SQLite|PostgreSQL|relational database)\b", r"\b(?:SELECT.+FROM|CREATE\s+TABLE|sqlite3|psycopg)\b"),
    (r"\b(?:ETL|data quality|CSV)\b", r"\b(?:DictReader|DictWriter|read_csv|csv\.reader|csv\.writer)\b"),
    (r"\b(?:data structures?|storage)\b", r"\b(?:unordered_map|tombstones?|fsync|write_ahead|replay_wal|lru)\b"),
    (r"\b(?:object-oriented)\b", r"^\s*(?:public\s+)?class\s+\w+"),
    (r"\bRedis\b", r"\b(?:import\s+redis|from\s+redis|redis\.Redis)\b"),
    (r"\b(?:HTML|CSS|responsive)\b", r"@media\b|\bdisplay:\s*(?:grid|flex)\b|\bgrid-template"),
    (r"\bdatabases?\b", r"\b(?:INSERT\s+INTO|CREATE\s+TABLE|SELECT.+FROM|sqlite3|psycopg|MongoClient|mongoose)\b"),
    # "Experience with storing data: files, a database, or a storage format you designed yourself"
    (r"\b(?:stor(?:e|ing)\b.{0,20}\bdata|data storage|persist\w*)\b",
     r"\b(?:INSERT\s+INTO|CREATE\s+TABLE|SELECT.+FROM|sqlite3|psycopg|MongoClient|mongoose|fsync|tombstones?|write_ahead|replay_wal|json\.dump|writeFile(?:Sync)?|WriteFile|ofstream"
     r"|fwrite|FileWriter|FileOutputStream|localStorage)\b|\bopen\([^)]*[\"'][wa]b?\+?[\"']"),
)
_DOCKER = re.compile(r"\b(?:Docker|containers?)\b", re.I)
# Topics that a confirmed answer about matching code also shows, whichever question it answered.
_SHOWN_BY = _REQUIREMENT_PATTERNS + (
    (r"\b(?:REST|HTTP|web APIs?|APIs?|Node\.js|back-?end)\b",
     r"\b(?:HttpExchange|writeHead|send_json|sendJson|pathname|statusCode|Content-Type|Access-Control\S*)\b|\bstatus\s*[(=]\s*\d{3}"
     r"|\bapp\.(?:get|post|put|delete|route)\b|@(?:Get|Post|Put|Delete|Request)Mapping|\bres\.(?:status|json|send)\b"
     r"|\bdo_(?:GET|POST|PUT|DELETE|PATCH)\b"),
    (r"\b(?:data structures?|algorithms?)\b",
     r"\b(?:hash\w*|buckets?|slots?_?|tombstones?|tree|heap|linked\w*|deque|std::list|unordered_map|HashMap|LinkedHashMap|PriorityQueue|binary search)\b"),
    (r"\b(?:concurren\w+|multi-?threading|threads?|parallel\w*)\b",
     r"\b(?:mutex|RWMutex|Lock|RLock|lock_guard|synchronized|Thread|atomic|goroutine|chan)\b|\bgo func\b|\.(?:Lock|RLock|lock|acquire)\(\)"),
    (r"\b(?:async\w*|event loop|promises?)\b", r"\b(?:async|await|Promise|setTimeout|CompletableFuture)\b|\.then\("),
    (r"\b(?:operating systems?|system calls?|systems programming|file ?systems?|files)\b",
     r"\b(?:fopen|fsync|ftruncate|ioctl|tcsetattr|read_dir|readdir|DirEntry|O_\w+|signal|unlink|os\.replace)\b|\bopen\("),
    (r"\b(?:machine learning|deep learning|neural networks?)\b", r"\b(?:_?backward|grad\w*|loss|tensor|torch|sklearn|neurons?|epochs?)\b"),
    (r"\b(?:data quality|validation|data cleaning)\b", r"\b(?:ValueError|validat\w+|isNaN|InvalidOperation|duplicates?|skipped|bad line)\b"),
    (r"\b(?:storage|databases? internals)\b", r"\b(?:wal|append_set|fsync|compact\w*|crc\w*|journal)\b"),
    (r"\bHTTP\b", r"\b(?:headers?|preflight|statusCode|setHeader|req\.method|request\.method|Access-Control\S*)\b"),
    (r"\bJSON\b", r"\b(?:json\w*|JsonReader|JsonWriter|toJson|fromJson|serializ\w+)\b"),
    (r"\b(?:Linux|Unix|POSIX|command line)\b", r"\b(?:ioctl|termios|tcsetattr|fork|execv\w*|sigaction|epoll|isatty|TIOCGWINSZ)\b"),
    (r"\b(?:HTML|CSS|DOM|front-?end)\b", r"\b(?:document\.|addEventListener|querySelector|createElement|classList)"),
)
_PYTHON_CONSTRUCTS = (
    (r"(?:\bdict\s*[(\[]|\bDictReader\b)", "dict", ("dict", "dictionary", "DictReader")),
    (r"(?<![.\w])set\s*\(", "set", ("set",)),
)
_CONSTRUCTS = (
    (r"\b(?:HashMap|unordered_map)\b", "hash map", ("hash map", "HashMap", "unordered_map")),
    (r"\b(?:new\s+Map|Map\.of|map\[)\b", "map", ("map",)),
    (r"\b(?:new\s+Set|HashSet|std::(?:unordered_)?set)\b", "set", ("set", "HashSet")),
    (r"\b(?:ArrayList|LinkedList|vector|deque)\b", None, ()),
    (r"\bexcept\b[^\n]*:|\bcatch\s*[({]", "exception handling", ("exception", "error", "try", "catch", "catches")),
    (r"\b(?:raise\s+\w+|throw\s+new\s+\w+)", "explicit error", ("error", "exception", "raise", "throw")),
    (r"\b(?:sqlite3|http\.server|HttpServer|unittest|Redis|fsync)\b", None, ()),
    (r"\b(?:JOIN|ORDER BY|CREATE INDEX|FOREIGN KEY)\b", None, ()),
    (r"\bwith\s+open\s*\(", "with open", ("with open", "context manager")),
    (r"\b(?:synchronized|std::lock_guard)\b", None, ()),
    (r"\b(?:linear probing|open addressing|linked list|write-ahead log)\b", None, ()),
    (r"\breturn\s+(?:false|None|null|nil)\b", "early return", ("return", "returns", "guard")),
)
_PREDICATE = re.compile(r"(?:is|has|can|should)(?=[A-Z_])")
# A question about a design choice names the choice and an alternative, so that there is a decision to explain.
_CHOICE_QUESTIONS = {
    "dict": "why does {name} use a dict rather than a list?",
    "dictionary": "why does {name} use a dictionary here, and what would be harder without it?",
    "hash map": "why does {name} use a hash map rather than a list?",
    "map": "why does {name} use a map rather than a list?",
    "set": "why does {name} use a set rather than a list?",
    "exception handling": "why does {name} catch the error itself instead of letting it reach the caller?",
    "explicit error": "why does {name} raise an error of its own instead of returning a default value?",
    "early return": "why can {name} {found} instead of stopping with an error?",
    "ArrayList": "why does {name} use an ArrayList rather than a plain array?",
    "LinkedList": "why does {name} use a LinkedList rather than an ArrayList?",
    "vector": "why does {name} use a vector rather than a fixed-size array?",
    "deque": "why does {name} use a deque rather than a plain list?",
    "JOIN": "why does {name} need a JOIN, and what would be missing without it?",
    "ORDER BY": "why does {name} need ORDER BY, and what would change without it?",
    "with open": "why does {name} open the file in a with block instead of closing it by hand?",
    "fsync": "why does {name} call fsync, and what could go wrong without it?",
    "synchronized": "why is {name} synchronized, and what could go wrong without that?",
    "std::lock_guard": "why does {name} take a lock, and what could go wrong without it?",
}
_REASON = re.compile(r"\bbecause\b|\bso that\b|\btrade[- ]off\b|\binstead of\b", re.I)
_TEST_TOTAL = re.compile(r"(?:(?:I\s+)?(?:wrote|added|has|includes|contains|covered by)\s+)?"
                         r"(\d{1,9})\s+(?:(?:Python|pytest|unittest|unit|automated)\s+)*tests?"
                         r"(?: written with (?:pytest|unittest))?", re.I)
_COUNT_CLAUSE = re.compile(r"\b(?:wrote|has|includes|contains|covered by)\s+"
                           r"(\d{1,9})\s+(?:(?:Python|pytest|unittest|unit|automated)\s+)*tests?\b", re.I)
_FRAMEWORKS = {"Flask": "flask", "FastAPI": "fastapi", "Django": "django", "Express": "express",
               "React": "react", "pytest": "pytest", "unittest": "unittest"}


def _contains(text, word):
    # A version may follow the name: C++17, Python3. "C" is neither C++ nor C#.
    return re.search(rf"(?<![\w+]){re.escape(word)}(?![A-Za-z_+#])", text, re.I) is not None


def _is_dockerfile(path):
    # By name: in other files a line that starts with FROM can be SQL or a Python import.
    name = PurePosixPath(path).name.casefold()
    return name.startswith("dockerfile") or name.endswith(".dockerfile")


def demonstrates(requirement, path, code):
    """Does this code show the requirement, so that explaining the code counts for it?"""
    heading = requirement.partition(":")[0]
    language = LANGUAGES.get(PurePosixPath(path).suffix.casefold())
    if language and _contains(heading, language):
        return True
    if _is_dockerfile(path):
        return _DOCKER.search(heading) is not None
    return _shown_lines(heading, code) > 0


def _shown_lines(heading, code):
    """How many lines of code carry a marker of the requirement's topic."""
    markers = [marker for topic, marker in _SHOWN_BY if re.search(topic, heading, re.I)]
    return sum(any(re.search(marker, line, re.I) for marker in markers) for line in code.split("\n")
               if not line.lstrip(" +-").startswith(("#", "//", "*", "/*")))


def _excerpt(source, first, last):
    return SourceExcerpt(source, first, last, "\n".join(source.lines[first - 1:last]))


def requirement_links(priorities, sources, *, avoid=frozenset(), wrote=lambda excerpt: True):
    """Find a concrete source marker for each requirement in JD order.

    `avoid` holds the (path, first line) of functions another question already covers. `wrote` tells whether an excerpt is
    the candidate's own code, which comes before a teammate's.
    """
    sources = [source for source in sources if not any("\r" in line for line in source.lines)]
    sources.sort(key=lambda source: (aside(source.path), peripheral(source.path)))
    linked = {}
    for requirement in priorities:
        heading = requirement.partition(":")[0]
        dockerfile = next((source for source in sources if _is_dockerfile(source.path) and any(source.lines)), None)
        if _DOCKER.search(heading) and dockerfile is not None:
            if not avoid:
                linked[requirement] = _excerpt(dockerfile, 1, min(40, len(dockerfile.lines)))
            continue
        patterns = [marker for topic, marker in _REQUIREMENT_PATTERNS if re.search(topic, heading, re.I)]
        # Domain markers carry more information than a source suffix. Testing is best shown by the tests.
        ordered = sources
        testing = re.search(_REQUIREMENT_PATTERNS[0][0], heading, re.I) is not None
        if testing:
            ordered = sorted(sources, key=lambda source: "test" not in source.path.casefold())
        named = []
        for source in ordered:
            if not is_code(source.path):
                continue
            marked = [number for number, text in enumerate(source.lines, 1)
                      if not text.lstrip().startswith(("#", "//", "*"))
                      and any(re.search(pattern, text, re.I) for pattern in patterns)]
            # A marker inside a function can be asked about by name. An import line cannot.
            inside = [function for line in marked[:40] if (function := enclosing_function(source, line))]
            if testing and not inside and "test" in source.path.casefold():
                # A project with its own small test runner uses no known assertion. The names of the functions tell.
                inside = [function for number, line in enumerate(source.lines, 1) if re.search(r"\btest\w*\s*\(", line)
                          and (function := enclosing_function(source, number + 2)) and function.name.casefold().startswith("test")]
            free = [function for function in inside if (source.path, function.excerpt.first) not in avoid]
            # A function where the topic fills several lines has more to explain than one that touches it once.
            depth = {function.excerpt.first: sum(function.excerpt.first <= line <= function.excerpt.last for line in marked) for function in free}
            named += [((aside(source.path), weak_name(function.name), is_part(function.name), -min(depth[function.excerpt.first], 3)), function.excerpt) for function in free]
            if marked and requirement not in linked and not avoid:
                line = marked[0]
                linked[requirement] = _excerpt(source, max(1, line - 2), min(len(source.lines), line + 3))
        if named and not any(wrote(excerpt) for _, excerpt in named):
            # In a team project: any function of the candidate's own that shows the same thing.
            named += [((aside(source.path), weak_name(function.name), is_part(function.name), 0), function.excerpt) for source in ordered for function in function_pool(source, min_lines=MIN_BODY_LINES)
                      if wrote(function.excerpt) and (source.path, function.excerpt.first) not in avoid
                      and demonstrates(requirement, source.path, "\n".join(   # with its signature
                          source.lines[max(0, function.excerpt.first - 3):function.excerpt.last]))]
        # A whole function before a part of a longer one, and both before a part of main().
        named.sort(key=lambda item: (not wrote(item[1]), item[0]))
        fallback = named[0][1] if named and any(named[0][0][1:3]) else None
        named = [] if fallback else [excerpt for _, excerpt in named]
        if named:
            # The first function with enough in it to explain, else the first one.
            same = [excerpt for excerpt in named if wrote(excerpt) == wrote(named[0]) and aside(excerpt.source.path) == aside(named[0].source.path)]
            linked[requirement] = next((excerpt for least in (MIN_BODY_LINES + 3, MIN_BODY_LINES) for excerpt in same
                                        if excerpt.last - excerpt.first + 1 >= least), named[0])
        if requirement in linked:
            continue
        available = []
        for source in sources:
            language = LANGUAGES.get(PurePosixPath(source.path).suffix.casefold())
            if language and is_code(source.path) and any(source.lines) and _contains(heading, language):
                available.append(source)
        wanted = terms(requirement).keys()

        def rank(function):
            excerpt = function.excerpt
            return (not wrote(excerpt), peripheral(excerpt.source.path)[0], aside(excerpt.source.path), weak_name(function.name), is_part(function.name),
                    sum(excerpt.last - excerpt.first + 1 < least for least in (MIN_BODY_LINES, MIN_BODY_LINES + 3)),   # nothing much to explain
                    mostly_prints(excerpt), -len(wanted & terms(f"{function.name} {excerpt.text}").keys()),
                    -(min(excerpt.last - excerpt.first + 1, 30) // 6),   # among equals, one with more to explain
                    excerpt.source.path, excerpt.first)

        function = min((function for source in available for function in function_pool(source, min_lines=1)
                        if (source.path, function.excerpt.first) not in avoid), key=rank, default=None)
        if function is None and not available:
            # The topics that credit an answer also find the code to ask about. One matching line can be a coincidence.
            shown = {function: _shown_lines(heading, function.excerpt.text) for source in sources if not peripheral(source.path)[0]
                     for function in function_pool(source) if (source.path, function.excerpt.first) not in avoid}
            enough = 2 if sum(shown.values()) < 4 else 1
            function = min((function for function, lines in shown.items() if lines >= enough),
                           key=lambda function: (*rank(function)[:3], -shown[function], *rank(function)[3:]), default=None)
        if function is not None and not (fallback and weak_name(function.name)):
            linked[requirement] = function.excerpt
        elif fallback is not None:
            linked[requirement] = fallback
        elif available and not avoid:
            linked[requirement] = _excerpt(available[0], 1, min(12, len(available[0].lines)))
    return linked


# New constraints for level 4, each tied to something the function really does. First match wins.
_ADAPTATIONS = (
    (r"\b(?:SELECT\b.+\bFROM|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM)\b", "this table grew to ten million rows"),
    (r"\b(?:fsync|fwrite|fflush|writeFile\w*|appendFile\w*|os\.replace|json\.dump)\b|\bopen\([^)]*['\"][wa]b?['\"]|\b(?:f|fp|fh|file|out|output|log|wal|writer)\.write(?:line|lines)?\(",
     "the power went out halfway through a write here"),
    (r"\b(?:synchronized|mutex|lock_guard|RLock|Lock|go\s+func|Thread)\b", "a hundred threads used this at the same moment"),
    (r"\b(?:do_[A-Z]+|HttpExchange|send_response|createServer|writeHead|req|request)\b",
     "two people sent this same request at the same moment"),
    (r"\b(?:for|while|foreach)\b|\.(?:map|filter|forEach|stream|reduce)\(", "this had to handle a million items instead of a few"),
    (r"\breturn\s+(?:false|None|null|nil|-1|err)\b|\b(?:raise|throw)\b", "the caller had to be told exactly what went wrong here"),
    (r"\b(?:getItem|localStorage|JSON\.parse|json\.loads?|readFile\w*|fopen|ifstream|getline)\b|\bopen\(",
     "the saved data it reads came from an older version of the program"),
)
_ANY_ADAPTATION = "users had to be able to change these rules without editing the code"


def _situation(excerpt):
    text = "\n".join(line for line in excerpt.text.split("\n") if not line.lstrip().startswith(("#", "//", "*")))
    return next((words for pattern, words in _ADAPTATIONS if re.search(pattern, text, re.I | re.S)), _ANY_ADAPTATION)


def adaptation_spoken(name, excerpt):
    return guide.adapt(_situation(excerpt), short_path(excerpt.source.path), name), adaptation_questions(name, excerpt)[1]


def adaptation_questions(name, excerpt):
    """Ask how the code would change under a new constraint. Level 4 of the skill scale."""
    situation, path = _situation(excerpt), short_path(excerpt.source.path)
    return (f"Suppose {situation}. In {path}, would {name} still cope as it is written? What would you change, and why?",
            f"For {name} in {path}, which part would you change first for that, and what would its callers notice?")


@dataclass(frozen=True)
class DesignChoice:
    name: str
    construct: str
    aliases: tuple[str, ...]
    excerpt: SourceExcerpt
    found: str = ""     # the matched code, one line

    def _wording(self):
        """(the place, the short question, what the follow-up takes away)"""
        place = f"In {short_path(self.excerpt.source.path)},"
        article = "the " if self.construct in {"dict", "dictionary", "hash map", "map", "set", "ArrayList", "LinkedList",
                                               "vector", "deque", "with open", "JOIN"} else ""
        ask = _CHOICE_QUESTIONS.get(self.construct, "why does {name} use {construct} rather than an alternative?")
        used = {"explicit error": "that error", "exception handling": "the error handling",
                "early return": f"\"{self.found}\""}.get(self.construct, article + self.construct)
        return place, ask.format(name=self.name, found=self.found, construct=self.construct), used

    def questions(self):
        place, ask, used = self._wording()
        return f"{place} {ask}", f"{place} what would go wrong in {self.name} without {used}?"

    def spoken(self):
        place, ask, used = self._wording()
        return guide.choice(place, ask), guide.without(place, self.name, used)

    def statement(self):
        """The decision in one sentence, for the brief."""
        did = {"exception handling": "handles an error itself instead of passing it on", "explicit error": "raises an error of its own",
               "early return": f"can {self.found} instead of stopping with an error",
               "fsync": "forces its data to disk with fsync", "synchronized": "is synchronized", "std::lock_guard": "takes a lock",
               "with open": "opens a file in a with block"}.get(self.construct, f"uses {self._article()}{self.construct}")
        return f"A design decision to ask about: {self.name} in {self.excerpt.source.path} {did}."

    def _article(self):
        return {"ArrayList": "an ", "JOIN": "a "}.get(self.construct, "a " if self.construct in {
            "dict", "dictionary", "hash map", "map", "set", "LinkedList", "vector", "deque"} else "")

    def explains(self, quote):
        return bool(_REASON.search(quote) and any(_contains(quote, alias) for alias in self.aliases))


def _construct(name, excerpt):
    text = "\n".join(line for line in excerpt.text.split("\n") if not
                     (name != "the documented design" and line.lstrip().startswith(("#", "//", "*"))))
    python = excerpt.source.path.endswith(".py")
    # `set(` and `dict(` build collections in Python only. Elsewhere they are ordinary function names.
    for pattern, label, aliases in ((*_PYTHON_CONSTRUCTS, *_CONSTRUCTS) if python else _CONSTRUCTS):
        match = re.search(pattern, text)
        if match is not None and label == "early return" and python and re.search(r"\{\s*['\"][^'\"]+['\"]\s*:", text):
            break
        if match is not None:
            construct = label or match.group()
            return DesignChoice(name, construct, aliases or (construct,), excerpt, " ".join(match.group().split()))
    if python and re.search(r"\{\s*['\"][^'\"]+['\"]\s*:", text):
        return DesignChoice(name, "dictionary", ("dict", "dictionary"), excerpt)
    return None


def design_choice(project, functions):
    """A choice with something to discuss: in the functions already chosen, then anywhere in the project's own source.

    A plain return value is asked about only when the project has nothing better, and the README comes last.
    """
    chosen = [(function.name, function.excerpt) for function in functions]
    others, documented = [], []
    for source in project.repository.sources:
        others.extend((function.name, function.excerpt) for function in function_pool(source, min_lines=1)
                      if not weak_name(function.name))
        path = PurePosixPath(source.path)
        if path.stem.casefold() == "readme" and source.lines:
            documented.extend(("the documented design", _excerpt(source, n, min(n + 2, len(source.lines))))
                              for n in range(1, len(source.lines) + 1))
    wrote = project.ownership.wrote if project.ownership is not None else lambda excerpt: True
    chosen.sort(key=lambda item: (not wrote(item[1]), peripheral(item[1].source.path)[0], aside(item[1].source.path), is_part(item[0])))
    others.sort(key=lambda item: (not wrote(item[1]), peripheral(item[1].source.path)[0], aside(item[1].source.path), is_part(item[0])))
    # The candidate's own code first, even when a teammate's function was chosen for another question.
    chosen, others = [item for item in chosen if wrote(item[1])], [item for item in chosen if not wrote(item[1])] + others
    others.sort(key=lambda item: not wrote(item[1]))
    weak = None
    for name, excerpt in chosen + others:
        choice = _construct(name, excerpt)
        if choice is not None and choice.construct != "early return":
            return choice
        if choice is not None and (weak is None or _PREDICATE.match(weak.name) and not _PREDICATE.match(name)):
            weak = choice   # a yes-or-no function returns false by nature
    return weak or next((choice for name, excerpt in documented if (choice := _construct(name, excerpt)) is not None), None)


def _test_count(repository):
    coverage = repository.coverage
    if coverage.get("omitted_sources") or coverage.get("tree_limit"):
        return None, []
    counts, citations = 0, []
    for source in repository.sources:
        path = PurePosixPath(source.path.casefold())
        is_test = ("tests" in path.parts or "test" in path.parts or path.stem.startswith("test")
                   or path.stem.endswith("test") or re.search(r"[_.](?:test|spec)$", path.stem))
        if not is_test or not is_code(source.path):
            continue
        if path.suffix != ".py":
            return None, []
        try:
            tree = ast.parse(source.text)
        except (ValueError, SyntaxError, RecursionError):
            return None, []
        # Runtime expansion and aliases can make a static count misleading.
        if re.search(r"\b(?:load_tests|parametrize|subTest|setattr|exec|TestSuite|addTest)\b", source.text):
            return None, []
        test_lines = []
        for node in tree.body:
            unittest_class = isinstance(node, ast.ClassDef) and any(
                (isinstance(base, ast.Name) and base.id == "TestCase")
                or (isinstance(base, ast.Attribute) and base.attr == "TestCase") for base in node.bases
            )
            members = node.body if unittest_class or (
                isinstance(node, ast.ClassDef) and node.name.startswith("Test")) else [node]
            prefix = "test" if unittest_class else "test_"
            for member in members:
                if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)) and member.name.startswith(prefix):
                    test_lines.append(member.lineno)
        if test_lines:
            counts += len(test_lines)
            citations.append(_excerpt(source, min(test_lines), max(test_lines)).evidence())
    return (counts, citations) if citations else (None, [])


def claim_results(claims, repository, build_status, run_status, repo, build):
    results, audit = [], []
    counts = _test_count(repository) if repository is not None else (None, [])
    for claim in claims:
        text = claim.text.strip().rstrip(".")
        evidence = [{"type": "resume", "quote": claim.quote}]
        verdict = "unverifiable"
        atomic_count = _TEST_TOTAL.fullmatch(text)
        count = atomic_count or _COUNT_CLAUSE.search(text)
        if count and repository is not None:
            observed, citations = counts
            expected = int(count.group(1))
            if observed is not None:
                evidence.extend(citations)
                if observed != expected:
                    verdict = "contradicted"
                elif atomic_count:
                    verdict = "verified"
            run_count = _recorded_test_count(build)
            if run_count is not None:
                actual, citation = run_count
                evidence.append(citation)
                # The runner observes executed tests, possibly a subset or an
                # expansion. A matching run corroborates an atomic count. A
                # mismatch in the log alone cannot invalidate static evidence.
                if actual == expected and observed == actual and atomic_count:
                    verdict = "verified"
                elif actual == expected and observed not in {None, actual}:
                    verdict = "unverifiable"
                audit.append((f"Recorded test count for {claim.text}", actual, expected, verdict))
            audit.append((f"Static test count for {claim.text}",
                          "unavailable" if observed is None else observed, expected, verdict))
        build_claim = re.fullmatch(r"(?:(?:the )?(?:project|code)\s+)?(builds?|compiles?|runs?)\s+"
                                   r"(successfully|cleanly|without errors)", text, re.I)
        if build_claim:
            actual = run_status if build_claim.group(1).casefold().startswith("run") else build_status
            if actual in {"success", "failure"}:
                verdict = "verified" if actual == "success" else "contradicted"
                evidence.append({"type": "build", "repo": repo})
        if verdict == "unverifiable" and repository is not None:
            technology = re.fullmatch(r"(?:uses|written in|built with|implemented in)\s+(.+)", text, re.I)
            if technology:
                target = technology.group(1).casefold()
                match = _technology_evidence(repository.sources, target)
                if match is not None:
                    verdict = "verified"
                    evidence.append(match)
            languages = set(LANGUAGES.values()) - {"C", "Go", "Rust", "Shell"}
            for language in sorted(languages | set(_FRAMEWORKS)):
                if not _contains(text, language):
                    continue
                citation = _technology_evidence(repository.sources, language.casefold())
                if citation is not None and citation not in evidence:
                    evidence.append(citation)
        results.append({"claim": claim.text, "status": verdict, "evidence": evidence})
    return results, tuple(audit)


def _recorded_test_count(build):
    if build.get("status") != "success" or not build.get("build_log_path"):
        return None
    try:
        with open(build["build_log_path"], encoding="utf-8", errors="replace") as log:
            text = log.read(65537)
    except OSError:
        return None
    if len(text) > 65536:
        return None
    totals = list(re.finditer(r"^Ran (\d{1,9}) tests? in \d+(?:\.\d+)?s\s*$", text, re.M))
    if len(totals) != 1 or not re.search(r"\A\s*OK\s*(?:\n|$)", text[totals[0].end():]):
        return None
    return int(totals[0].group(1)), {"type": "build", "repo": build["repo"], "quote": totals[0].group().strip()}


def _technology_evidence(sources, target):
    module = next((item for name, item in _FRAMEWORKS.items() if name.casefold() == target), None)
    dependencies = (re.compile(rf"(?:^\s*(?:from|import)\s+{module}\b|from\s*['\"]{module}['\"]"
                               rf"|require\(\s*['\"]{module}['\"]\s*\))") if module else None)
    for source in sources:
        if not is_code(source.path):
            continue
        language = LANGUAGES.get(PurePosixPath(source.path).suffix.casefold(), "")
        for number, line in enumerate(source.lines, 1):
            if ((target == language.casefold() and line.strip() and not line.lstrip().startswith(("#", "//")))
                    or (dependencies and not line.lstrip().startswith(("#", "//", "*"))
                        and dependencies.search(line))):
                return _excerpt(source, number, number).evidence()
    return None


def claim_terms_grounded(quote, hunk):
    """Require a changed source token, beyond punctuation and common code words."""
    if re.match(r"(?:the\s+)?(?:README|project documentation)\s+(?:says|states|describes|mentions|lists)\b",
                quote, re.I):
        return False
    changed = terms(" ".join(hunk.changed)).keys() - {
        "if", "else", "return", "true", "false", "null", "none", "int", "def", "let", "var", "const",
        "public", "private", "final", "the", "for", "and", "not",
    }
    return bool(changed & terms(quote).keys())
