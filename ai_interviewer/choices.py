"""Techniques the résumé names and the code really uses. Why this one, is a question for the person who decided it."""

from dataclasses import dataclass
from pathlib import PurePosixPath
import re

from . import guide
from .general_questions import aside, function_pool, is_part, mostly_prints, peripheral, short_path, weak_name
from .retrieval import SourceExcerpt


@dataclass(frozen=True)
class Explained(SourceExcerpt):
    """Code together with what the README says about the same thing. The reason for a decision is seldom in the code."""
    readme: SourceExcerpt | None = None


def with_readme(name, excerpt, sources, room=1400):
    """The excerpt, and the README's sentences that name the technique with the line after each."""
    readme = next((source for source in sources if PurePosixPath(source.path).stem.casefold() == "readme" and "/" not in source.path), None)
    if readme is None:
        return excerpt
    spelling, kept, fenced = _spelling(name), {}, False
    for number, line in enumerate(readme.lines, 1):
        text = line.strip()
        if text.startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced and spelling.search(text) and not text.startswith(("|", "![", "[!")):
            for near in (number - 1, number, number + 1):
                row = readme.lines[near - 1].strip() if 0 < near <= len(readme.lines) else ""
                if row and not row.startswith(("#", "|", "```", "![", "[!")) and near not in kept and len(row) <= room:
                    kept[near] = row
                    room -= len(row)
    if not kept:
        return excerpt
    told = SourceExcerpt(readme, min(kept), max(kept), "\n".join(kept[number] for number in sorted(kept)))
    return Explained(excerpt.source, excerpt.first, excerpt.last,
                     f"{excerpt.text}\n--- what the project's own {readme.path} says about it\n{told.text}", told)

_IMPORT = re.compile(r"(?m)^\s*(?:use|import|from|#include|using|package|const\s+\w+\s*=\s*require\()[^\n]*")
# A name of a technique or a library: a hyphen, capitals inside, or all capitals. A plain capital needs an import behind it.
_NAMED = re.compile(r"\b(?:[A-Za-z]+-[a-z]+(?:-[a-z]+)*|[A-Z][a-z]+[A-Z]\w*|[A-Z]{3,}\w*|[A-Z][a-z]{3,})\b")
# Techniques and structures that a person decides for. Each part has to be in the same function, its name or its file name.
_KNOWN = re.compile(r"\b(?:" + "|".join("""
write-ahead log|append-only(?: log| lines)?|compaction|checksums?|CRC-?32|CRC|memory[- ]map\\w*|LRU|LFU|FIFO|round[- ]robin|hash (?:map|table)s?|open addressing|linear probing|robin hood
linked lists?|priority queue|(?:min|max|two)?-?heaps?|tries|trie|bitmask\\w*|bitboards?|dynamic programming|greedy|backtracking|binary search|breadth[- ]first|depth[- ]first|BFS|DFS|IDA\\*|Dijkstra
topological|union[- ]find|Bloom filter|B-?trees?|composite index|foreign keys?|subquer(?:y|ies)|transactions?|connection pool\\w*|prepared statements?|optimistic lock\\w*|mutex(?:es)?|semaphores?|atomics?
thread pool|worker pool|goroutines?|channels?|epoll|select loop|event loop|web ?sockets?|long polling|rate limit\\w*|exponential backoff|retries|idempoten\\w+|JWT|HMAC|bcrypt|argon2|salted
Histogram|Myers|BM25|TF-?IDF|HNSW|Reciprocal Rank Fusion|Jaccard|cosine|cross[- ]encoder\\w*|embeddings?|softmax|gradient\\w*|backpropagation|Monte Carlo|alpha[- ]beta|minimax|heuristics?
alpha blending|double buffering|shared[- ]memory|quadtree|state machine|recursive descent|visitor|garbage collect\\w*|reference count\\w*|arena
pagination|streaming|lazy load\\w*|virtual dom|local ?storage|service worker|sandbox\\w*|cgroups?|seccomp|setrlimit|job control|fixed[- ]point|integer(?: number of)? (?:paise|cents|minor units)
""".strip().replace("\n", "|").split("|")) + r")\b", re.I)
_SHORT = {r"shared[- ]memory": r"shm|shmem|SharedArrayBuffer", r"memory[- ]map\w*": r"mmap", r"binary search": r"bisect|partition_point|binary_search", r"priority queue": r"heapq|BinaryHeap|PriorityQueue",
          r"append-only(?: log| lines)?": r"O_APPEND|ios::app|append\(true\)|appendFile\w*|[\"']ab?\+?[\"']\s*[,)]|append[-_ ]?only", r"breadth[- ]first": r"\bbfs\b", r"depth[- ]first": r"\bdfs\b", r"write-ahead log": r"\bwal\b"}
# "Why did you choose a lexer?" has no answer: every shell and language needs one. A tester called that redundant.
_TOO_WIDE = frozenset("""lexer tokenizer tokeniser parser interpreter compiler executor scheduler renderer api apis rest http https json html css sql url urls cli gui ui ram cpu gpu os linux unix windows macos git github docker python java javascript
typescript rust golang ruby kotlin swift node server client program project system tool library class interface command line file files test tests testing unit data
readme main user users team built using used with from into over list add adds read reads write writes show find search print open close run start stop the and for""".split())


@dataclass(frozen=True)
class Technique:
    name: str              # as the résumé writes it
    excerpt: SourceExcerpt
    function: str

    def statement(self):
        """The decision in one sentence, for the brief."""
        return f"A design decision to ask about: the résumé names {self.name}, and {self.function} in {self.excerpt.source.path} uses it."

    def explains(self, quote):
        """Only a judge that checks the question can tell a reason from a description."""
        return False

    def questions(self, project, place=0):
        ask = (f"Your résumé mentions \"{self.name}\" for {project}. Why did you choose it, what was the alternative, and what does the choice cost you?",
               f"Your résumé mentions \"{self.name}\" for {project}. What problem does it solve there, and what would you lose with a simpler solution?",
               f"Suppose I say that {project} does not need \"{self.name}\" from your résumé. What would you answer, and what would change without it?")[place % 3]
        return ask, f"In {short_path(self.excerpt.source.path)}, what does {self.function} do with {self.name}, step by step?"

    def spoken(self, project, place=0):
        return guide.technique(self.name, project, place), guide.uses(f"In {short_path(self.excerpt.source.path)},", self.function, self.name)


def _spelling(name, version=""):
    """The same name as code writes it: my-parser, my_parser and MyParser."""
    return re.compile(r"(?<![A-Za-z0-9])" + r"[-_ ]?".join(map(re.escape, re.split(r"[-_\s]+", name))) + version + r"(?![a-z0-9])", re.I)


def _stem(word):
    word = word.casefold()
    return word[:-3] + "y" if word.endswith("ies") else word[:-1] if word.endswith("s") and not word.endswith("ss") and len(word) > 4 else word


_TOLD = re.compile(r"\"\"\"[\s\S]*?(?:\"\"\"|$)|\'\'\'[\s\S]*?(?:\'\'\'|$)|/\*[\s\S]*?(?:\*/|$)|(?m:(?:^|\s)(?://|#(?!\s*(?:include|define|if|endif|pragma))).*$)")
_QUOTED = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"|(?<!\w)\'(?:[^\'\\\n]|\\.)*\'(?!\w)")


def _uses(name, known, function):
    """How often a function shows the technique. A comment counts when it names it in full, not when its words stand somewhere in it."""
    place, text = f"{function.excerpt.source.path}\n{function.name}\n", function.excerpt.text
    code = _TOLD.sub(" ", text)
    if not known:   # an option called "--csv" or a message with the word is no use of it
        return len(_spelling(name, r"\d?").findall(place + _QUOTED.sub(" ", code)))   # SQLite is sqlite3 in Python
    text = place + text
    for spelled, short in _SHORT.items():   # what people write in a résumé and what code calls it
        if re.fullmatch(spelled, name, re.I):
            if count := len(re.findall(short, text, re.I)):
                return count
            if spelled.startswith("append"):   # both words are common, so they prove nothing apart
                return 0
    named, text = len(_spelling(name).findall(text)), place + code
    counts = [len(re.findall(re.escape(_stem(part)), text, re.I)) for part in re.split(r"[-\s]+", name) if part.casefold() not in {"number", "of"}]
    return max(named, min(counts, default=0))


def technique(project, wrote=lambda excerpt: True):
    """The technique of the résumé with the most code behind it, in the candidate's own functions. None when the résumé names none."""
    sources = [source for source in project.repository.sources if not peripheral(source.path)[0]]
    imports = " ".join(match.group() for source in sources for match in _IMPORT.finditer(source.text))
    pool = [function for source in sources for function in function_pool(source, min_lines=3)
            if wrote(function.excerpt) and not weak_name(function.name) and not mostly_prints(function.excerpt)]
    own_words = {word.casefold() for word in re.findall(r"\w+", project.brief["name"])}
    own_words |= {part.casefold() for source in sources for part in re.split(r"[/.]", source.path)[:-1]}   # its own modules
    best = None
    for order, claim in enumerate(project.match.claims):
        names = [(match.group(), True, match.start()) for match in _KNOWN.finditer(claim.text)]
        names += [(match.group(), False, match.start()) for match in _NAMED.finditer(claim.text)]
        for name, known, start in names:
            if name.casefold() in _TOO_WIDE or not known and re.match(r"(?:built|multi|self|end|real|open|high|low|long|short|well|full|single|user|cross|read|write|non|pre|re|co|sub|command|step)-", name, re.I) or not known and name.casefold() in own_words or name.casefold().endswith(("-based", "-only", "-side", "-line")) and not known:
                continue
            imported = bool(_spelling(name).search(imports))
            if not known and not imported and not re.fullmatch(r"[A-Z]{3,}\w*|[A-Z][a-z]+[A-Z]\w*", name):
                continue
            hits = [(count, function) for function in pool if (count := _uses(name, known, function))]
            if not hits or len(hits) > max(8, len(pool) // 3):   # everywhere means a framework or a common word
                continue
            count, function = max(hits, key=lambda item: (not aside(item[1].excerpt.source.path), not is_part(item[1].name), min(item[0], 4), -abs(item[1].excerpt.last - item[1].excerpt.first - 20),
                                                          item[1].excerpt.source.path, -item[1].excerpt.first))
            rank = (known, not aside(function.excerpt.source.path), imported, min(count, 4), -order, -start)
            if best is None or rank > best[0]:
                best = rank, Technique(name, with_readme(name, function.excerpt, project.repository.sources), function.name)
    return best[1] if best else None
