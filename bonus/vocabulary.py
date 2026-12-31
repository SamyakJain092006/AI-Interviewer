"""Technology names from public lists (vocabulary.json) and what they look like in code."""

from functools import lru_cache
import json
from pathlib import Path
import re


@lru_cache(maxsize=1)
def entries():
    return json.loads(Path(__file__).with_name("vocabulary.json").read_text(encoding="utf-8"))["entries"]


# English words that are far more often the technology when a job ad writes them with a capital letter. Other names that are plain
# words (Metal, Edge, Motion, Scheme) are left out, because in job ads they usually mean something else.
_KNOWN_WORDS = {"express", "flask", "spring", "react", "next", "nest", "rails", "swift", "rust", "go", "ember", "electron", "flutter", "puppet", "chef",
                "unity", "docker", "git", "bash", "ruby", "dart", "make", "gin", "bun", "jenkins", "node", "oracle", "java", "python", "shell", "angular", "sass", "less",
                "spark", "apache spark", "solidity", "julia", "processing", "c", "r", "azure", "github", "assembly", "linux", "android", "pascal", "delphi", "haskell"}


@lru_cache(maxsize=1)
def by_name():
    return {name.casefold(): entry for entry in reversed(entries()) for name in entry["names"]}


def _spelled(name):
    """The usual spellings: Node.js, NodeJS, node js."""
    parts = [re.escape(part) for part in re.split(r"[ ._-]+", name) if part]
    dot = r"\.?" if name.startswith(".") else ""
    return dot + r"[ ._-]?".join(parts) if len(name) > 3 else re.escape(name)


@lru_cache(maxsize=1)
def _pattern():
    names = {name for entry in entries() for name in entry["names"] if len(name) > 1}
    body = "|".join(_spelled(name) for name in sorted(names, key=lambda name: (-len(name), name)))
    # C++17 and Java 17 are versions. A single letter only counts inside a list of names.
    letter = r"(?:^|(?<=[,/(] )|(?<=[,/(])|(?<=\bin )|(?<=\bor )|(?<=\band ))(?-i:[CR])(?=\s*(?:[,/)]|and\b|or\b|$))"
    return re.compile(rf"(?<![\w+#.@-])(?<!\W/)(?:(?:{body})(?:(?<=[+#])\d+)?(?![\w+#]|-(?!based|powered|native|related|hosted)\w)|{letter})", re.I)


def entry_for(term):
    key = re.sub(r"(?<=[+#])\d+$", "", term.casefold())
    found = by_name().get(key)
    if found is None:
        squeezed = re.sub(r"[ ._-]", "", key)
        found = _squeezed().get(squeezed)
    return found


@lru_cache(maxsize=1)
def _squeezed():
    return {re.sub(r"[ ._-]", "", name): entry for name, entry in by_name().items()}


def finditer(text):
    """Technology names in a sentence. A name that is also an English word needs a capital and a place where no sentence starts."""
    for found in _pattern().finditer(text):
        entry = entry_for(found[0])
        if entry is None:
            continue
        word = found[0]
        plain = any(word.casefold() == name.casefold() for name in entry["plain"])
        if len(word) >= 3 and word.isupper():   # AWS is not the word "awes"
            plain = False
        if plain and word.casefold() not in _KNOWN_WORDS:
            continue
        if plain or len(word) == 2 and word.isalpha():
            starts = not re.search(r"\w", re.split(r"[.!?:]\s+", text[:found.start()])[-1])
            follows = re.match(r"\s*(?:[,;/)]|and\b|or\b|$)", text[found.end():])
            if not word[0].isupper() or starts and not follows:
                continue
        yield found
