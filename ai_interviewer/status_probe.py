"""A narrow CPU probe for SQL that derives status from an ordered event."""

import ast
from collections import Counter
from dataclasses import dataclass
import re
import symtable

from .repository import SourceFile
from .retrieval import SourceExcerpt, retrieve


_LATEST = re.compile(
    r'\bSELECT (?P<alias>\w+)\.status FROM events (?P=alias) WHERE '
    r'(?P=alias)\.(?P<entity>\w+)_id\s*=\s*\w+\.id[\s"\x27]*'
    r'ORDER BY (?P=alias)\.(?P<time>\w+) DESC, (?P=alias)\.(?P<key>\w+) DESC LIMIT 1\) AS status',
    re.I,
)
_FIELDS = re.compile(
    r'^def (?P<name>\w+)\([^\n]*\):\n[^\n]*\n\s*["\x27]SELECT '
    r'(?P<fields>\w+(?:, \w+)*) FROM events["\x27]',
    re.M | re.I,
)
TIE_QUESTION = "How does {project} break a tie between two events with the same timestamp?"


@dataclass(frozen=True)
class StatusProbe:
    entity: str
    time: str
    key: str
    latest: SourceExcerpt
    function: str = ""
    fields: tuple[str, ...] = ()
    selection: SourceExcerpt | None = None

    def questions(self, project: str) -> dict[str, str]:
        article = "an" if self.entity[0].lower() in "aeiou" else "a"
        questions = {
            "event_status": f"How does {project} decide {article} {self.entity}'s current status?",
            "event_tie": TIE_QUESTION.format(project=project),
        }
        if self.selection is not None:
            questions["event_fields"] = f"Which fields does {self.function} select for each tracking event?"
        return questions


def _evidence(source: SourceFile, first: int, last: int) -> SourceExcerpt:
    lines = source.lines
    first, last = max(1, first), min(len(lines), last)
    return SourceExcerpt(source, first, last, "\n".join(lines[first - 1:last]))


def _query_literals(source: SourceFile):
    """Find literal fragments passed to a local Python execute call."""
    text = source.text.replace("\r\n", "\n")
    if "\r" in text:
        # Python treats standalone CR as a newline, while harness code spans use LF.
        return
    try:
        module = ast.parse(text)
        bindings = symtable.symtable(text, source.path, "exec")
    except (SyntaxError, RecursionError, ValueError):
        return
    stores = Counter(node.id for node in ast.walk(module)
                     if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)))
    ambiguous = {symbol.get_name() for symbol in bindings.get_symbols()
                 if symbol.is_imported() or symbol.is_namespace()}
    nested = list(bindings.get_children())
    while nested:
        scope = nested.pop()
        ambiguous.update(symbol.get_name() for symbol in scope.get_symbols()
                         if symbol.is_local() or symbol.is_nonlocal() or symbol.is_assigned())
        nested.extend(scope.get_children())
    assignments = {}
    for statement in module.body:
        if not isinstance(statement, ast.Assign):
            continue
        literal = statement.value
        if not isinstance(literal, ast.Constant) or not isinstance(literal.value, str):
            continue
        for target in statement.targets:
            if isinstance(target, ast.Name) and stores[target.id] == 1 and target.id not in ambiguous:
                assignments[target.id] = literal

    for node in ast.walk(module):
        if (not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute)
                or node.func.attr != "execute" or not node.args):
            continue
        fragments = [node.args[0]]
        while fragments:
            part = fragments.pop()
            if isinstance(part, ast.BinOp) and isinstance(part.op, ast.Add):
                fragments.extend((part.right, part.left))
            elif isinstance(part, ast.Name) and part.id in assignments:
                yield assignments[part.id]
            elif isinstance(part, ast.Constant) and isinstance(part.value, str):
                yield part


def find_status_probe(claim: str, sources: tuple[SourceFile, ...]) -> StatusProbe | None:
    if not re.search(r"\bcurrent status\b[^.!?]*\blatest event\b", claim, re.I):
        return None
    query = f"{claim} SELECT status FROM events ORDER BY DESC LIMIT"
    python_sources = tuple(source for source in sources if source.path.endswith(".py"))
    inspected = set()
    for excerpt in retrieve(query, python_sources, strategy="windows", max_bytes=8192):
        source = excerpt.source
        if source.path in inspected or _LATEST.search(excerpt.text) is None:
            continue
        inspected.add(source.path)
        for literal in _query_literals(source):
            match = _LATEST.search(literal.value)
            if match is None:
                continue
            latest = _evidence(source, literal.lineno - 5, literal.end_lineno + 1)
            fields = _FIELDS.search(source.text)
            if fields is None:
                return StatusProbe(match["entity"], match["time"], match["key"], latest)
            first = source.text.count("\n", 0, fields.start()) + 1
            last = source.text.count("\n", 0, fields.end()) + 1
            return StatusProbe(match["entity"], match["time"], match["key"], latest, fields["name"],
                               tuple(fields["fields"].split(", ")), _evidence(source, first, last + 4))
    return None
