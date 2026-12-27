"""The two M1 output contracts, used for grammar and strict parsing."""

import json
import re


_RELATIONS = ("supported", "contradicted", "unresolved")


def output_schema(style: str, follow_up_ids: tuple[str, ...] = ()) -> dict:
    properties = {
        "relation": {"type": "string", "enum": list(_RELATIONS)},
        "quote_start": {"type": "integer", "minimum": 0},
        "quote_end": {"type": "integer", "minimum": 0},
        "level": {"anyOf": [{"type": "integer", "enum": [1, 2, 3, 4]}, {"type": "null"}]},
    }
    if style == "F":
        properties.update(assessment={"type": "string", "maxLength": 300},
                          follow_up={"type": "string", "maxLength": 200})
    elif style == "C":
        if not follow_up_ids or any(not isinstance(key, str) or not key for key in follow_up_ids):
            raise ValueError("style C needs allowed follow-up IDs")
        properties["follow_up_id"] = {"type": "string", "enum": sorted(set(follow_up_ids))}
    else:
        raise ValueError(f"unknown output style {style!r}")
    return {
        "type": "object", "properties": properties, "required": list(properties),
        "additionalProperties": False,
    }


# A JSON string character. The pinned llama-cpp-python converter writes `[^"\\]`, which
# admits raw U+0000–U+001F that JSON forbids; Jamba2-3B emitted one on the Kaggle T4
# (WA-2 Stage S, 2026-12-21). Escaped forms such as "\n" stay allowed.
_BOUNDED_CHAR = "m1-bounded-char"
_BOUNDED_CHAR_RULE = (
    _BOUNDED_CHAR
    + r' ::= [^"\\\x00-\x1F] | "\\" (["\\/bfnrt] | "u" [0-9a-fA-F] [0-9a-fA-F] [0-9a-fA-F] [0-9a-fA-F])'
)


def grammar_parts(schema: dict) -> tuple[dict, tuple[tuple[str, int, int], ...]]:
    """Split a schema into converter input and the string length bounds it cannot express.

    The pinned llama-cpp-python converter writes `maxLength: n` as n nested groups, and
    llama.cpp refuses grammars nested deeper than 256 levels. Style F's 300-character
    assessment therefore crashed every worker on the Kaggle T4 (2026-12-21). Each bounded
    string is replaced by a unique constant here and restored by `bounded_grammar` as a
    native `{min,max}` repetition, which llama.cpp expands into a flat rule chain.
    The generated language is unchanged.
    """
    properties, bounds = {}, []
    for name, rule in schema["properties"].items():
        if rule.get("type") == "string" and "maxLength" in rule:
            if set(rule) - {"type", "maxLength", "minLength"}:
                raise ValueError(f"unsupported bounded string rule for {name}")
            marker = f"__m1_bounded_{len(bounds)}__"
            bounds.append((marker, rule.get("minLength", 0), rule["maxLength"]))
            properties[name] = {"const": marker}
        else:
            properties[name] = rule
    return {**schema, "properties": properties}, tuple(bounds)


def bounded_grammar(gbnf: str, bounds: tuple[tuple[str, int, int], ...]) -> str:
    """Restore each bounded string in converter output as a native repetition."""
    for marker, low, high in bounds:
        literal = '"\\"' + marker + '\\""'
        if gbnf.count(literal) != 1 or not 0 <= low <= high <= 2000:
            raise ValueError(f"cannot place length bound {marker}")
        gbnf = gbnf.replace(literal, f'"\\"" {_BOUNDED_CHAR}{{{low},{high}}} "\\"" space')
    if bounds:
        gbnf = gbnf.rstrip("\n") + "\n" + _BOUNDED_CHAR_RULE + "\n"
    return gbnf


def _checked_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def _reject_constant(value):
    raise ValueError(f"invalid JSON constant {value}")


def _matches(value, rule):
    if "anyOf" in rule:
        return any(_matches(value, option) for option in rule["anyOf"])
    if type(value) is not {"string": str, "integer": int, "null": type(None)}[rule["type"]]:
        return False
    if "enum" in rule and value not in rule["enum"]:
        return False
    if "minimum" in rule and value < rule["minimum"]:
        return False
    if isinstance(value, str):
        return (rule.get("minLength", 0) <= len(value) <= rule.get("maxLength", len(value))
                and not any(0xD800 <= ord(char) <= 0xDFFF for char in value))
    return True


def parse_output(text: str, schema: dict) -> dict:
    value = json.loads(text, object_pairs_hook=_checked_object, parse_constant=_reject_constant)
    properties = schema["properties"]
    if not isinstance(value, dict) or value.keys() != properties.keys():
        raise ValueError("unexpected output fields")
    for name, rule in properties.items():
        if not _matches(value[name], rule):
            raise ValueError(f"invalid output field: {name}")
    return value


def quote_is_valid(value: dict, answer: str) -> bool:
    start, end = value["quote_start"], value["quote_end"]
    return (type(start) is int and type(end) is int
            and 0 <= start < end <= len(answer) and bool(answer[start:end].strip()))


# Words too common to show that a quote is about the shown code.
_COMMON = frozenset("""
the and that this with from into when then than they them their there these those which while what
where will would could should have has had been being does doing done only also each every other some
such more most very just like about after before over under again further once here both same itself
value values returns return function method class code data file files first last next calls call
called using used uses make makes made set sets get gets true false none null input output type types
string strings number list dict object objects""".split())
_TERM = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")


def code_terms(text: str) -> set[str]:
    return {term.lower() for term in _TERM.findall(text)} - _COMMON


def quote_grounded(quote: str, evidence: str) -> bool:
    """A judged quote must name at least one term that the shown code also contains.

    Test 2 and Test 2b (2026-12-25) showed the M1 finalists returning `supported` for
    answers that state nothing about the code, with quote offsets that are mostly
    multiples of five. This check turns such verdicts into `unresolved`.
    """
    return bool(code_terms(quote) & code_terms(evidence))


def category_wording(value: dict, follow_ups: dict[str, str | None]) -> tuple[str, str | None]:
    """Render Style C from fixed wording and the caller's approved follow-ups."""
    assessments = {
        "supported": "The answer is consistent with the supplied evidence.",
        "contradicted": "The answer conflicts with the supplied evidence.",
        "unresolved": "The supplied evidence leaves the answer unresolved.",
    }
    return assessments[value["relation"]], follow_ups[value["follow_up_id"]]
