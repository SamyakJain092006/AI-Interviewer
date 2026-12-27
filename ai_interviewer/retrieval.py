"""Deterministic lexical retrieval over line-preserving pinned sources."""

from collections import Counter
from dataclasses import dataclass
import re

from .repository import SourceFile


@dataclass(frozen=True)
class SourceExcerpt:
    source: SourceFile
    first: int
    last: int
    text: str

    def evidence(self) -> dict:
        return {"type": "code", "repo": self.source.repo, "path": self.source.path,
                "start_line": self.first, "end_line": self.last}

    def pointer(self) -> str:
        lines = f"lines {self.first} to {self.last}" if self.first != self.last else f"line {self.first}"
        return f"{self.source.repo}/{self.source.path} {lines}"


def terms(text: str) -> Counter[str]:
    return Counter(re.findall(r"[a-z0-9]+", text.casefold()))


def retrieve(query: str, sources: tuple[SourceFile, ...], *, strategy: str, max_bytes: int) -> tuple[SourceExcerpt, ...]:
    """Pack the highest-scoring complete excerpts within a shared byte budget."""
    if strategy not in {"files", "windows"}:
        raise ValueError("unsupported retrieval strategy")
    query_terms = terms(query)
    scored = []
    for source in sources:
        lines = source.lines
        if not lines:
            continue
        ranges = [(0, len(lines))]
        if strategy == "windows":
            ranges = [(start, min(start + 40, len(lines))) for start in range(0, len(lines), 32)]
        for start, stop in ranges:
            body = "\n".join(lines[start:stop])
            score = len(query_terms.keys() & terms(body).keys())
            if score:
                scored.append((-score, source.path, start, source.repo,
                               SourceExcerpt(source, start + 1, stop, body)))
    result = []
    for _, _, _, _, excerpt in sorted(scored, key=lambda row: row[:4]):
        size = len(f"{excerpt.pointer()}\n{excerpt.text}\n".encode("utf-8"))
        if size <= max_bytes:
            result.append(excerpt)
            max_bytes -= size
    return tuple(result)
