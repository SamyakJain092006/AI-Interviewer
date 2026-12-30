"""Experiment: work the case out before judging it, and the same judge with other models.

Usage: python3 probe_trace.py MODE BANK.json OUT.jsonl CPU_FOLDER|- [ITEMS.json]       (MODE: trace or judge)
judge: both views, the completeness check and the first two notes, for every answer, whatever the marks say.
trace: the model first writes what the shown code does in this case, line by line, and then gives its verdict on the answer. Two orders
are compared: "blind" (the trace is written without the answer, once for each question; "how" and "case" questions, every answer) and
"seen" (with the answer in view, only the answers listed in ITEMS as [id, kind]). Also, for every answer: "covers2", another wording of the
completeness check; "next2", the second view of a "next" question with its scenario and its own instructions; "diff2", a commit shown as the
old and the new version instead of a diff. Rows are appended; finished questions are skipped.
Labels are used only to pick the text of the answer, never shown to the model.
"""

import json
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.interviewer import ANSWER_NEEDS
from ai_interviewer.llm.claim import VERDICT_CHOICES, VERDICT_PREFIX
from ai_interviewer.llm.notes_judge import (_DATA, _DIFF, _FORM, VIEWS, ask_for_notes, check_answer, covers_question, data_prompt, view)
from ai_interviewer.llm.prompts import _ESCAPE
from cpu_model import model
from probe_final import KINDS, source_of

LONG = 450
_TASK = ("You check a spoken answer from a technical interview against the shown code. " + _DATA + _DIFF +
         "First work out what the shown code really does for exactly the case in the question. Follow it line by line with the "
         "values given: which condition is true, what is changed, in which order, what is returned. Mind integer limits, early "
         "returns, locks and loops that stop. ")
BLIND = _TASK + 'Write it in at most four short plain sentences. Return only the JSON object {"trace": "..."}.'
_THEN = ("Then compare the answer with it. The verdict is yes only if every main statement of the answer matches what the code does and it "
         "answers the question; other words and missing details do not matter. It is no if a main statement differs. It is cannot_tell if the "
         "answer cannot be checked. ")
SEEN = (_TASK + "The answer may be wrong: do not repeat it, follow the code. " + _THEN +
        'Return only the JSON object {"trace": "at most four short sentences", "verdict": "yes" | "no" | "cannot_tell"}.')

COVERS2 = ("You check whether a spoken answer from a technical interview is complete. " + _DATA +
           "Judge only completeness, not whether the answer is correct. A complete answer to this question says {need}. If the question asks for a "
           "value, a yes or no, or an outcome, giving it is complete, even in a few words. If something was newly added, saying what was missing "
           "before is enough. Answer no if it gives only a step on the way, one isolated detail or some background, and leaves the asked result "
           "open. " + _FORM)


def old_and_new(hunk):
    """A diff as two readable versions."""
    lines = hunk.split("\n")
    body = next((number for number, line in enumerate(lines) if line.startswith("@@")), 0)
    head, rest = lines[:body], lines[body:]
    old = [line[1:] if line[:1] in "- " else line for line in rest if not line.startswith("+")]
    new = [line[1:] if line[:1] in "+ " else line for line in rest if not line.startswith("-")]
    return "\n".join([*head, "OLD VERSION:", *old, "", "NEW VERSION:", *new])


def schema(**fields):
    return {"type": "object", "properties": {name: {"type": "string", "maxLength": size} for name, size in fields.items()},
            "required": list(fields), "additionalProperties": False}


def spoken(found):
    return [round(found[name], 4) for name in VERDICT_CHOICES]


def written(backend, text, form, tokens=230):
    result = backend.complete(text, schema=form, max_tokens=tokens, deadline_s=19)
    return result.value, result.error


def verdict_after(backend, text, value):
    """The probabilities of the verdict when the model has already written the fields in `value`."""
    prefix = json.dumps(value, ensure_ascii=False)[:-1] + ', "verdict": "'
    return spoken(backend.choice_probs(text, prefix, VERDICT_CHOICES, deadline_s=19))


def traces(backend, renderer, entry, source, kinds):
    purpose, question, code = view("file", entry["purpose"], entry["judged"], source)
    shared, checks = {}, {}
    began = monotonic()
    if purpose in ("how", "case"):
        value, shared["blind_error"] = written(backend, data_prompt(renderer, BLIND, {"question": question}, code), schema(trace=LONG))
        checks["blind"] = (purpose, question, code, value["trace"] if value else "")
    elif purpose == "next":
        result = ask_for_notes(backend, renderer, purpose, question, entry["code"])
        checks["next2"] = (purpose, question, entry["code"], result.value["answer"] if result.value else "")
    elif purpose in ("change", "example") and not hasattr(source, "source"):
        result = ask_for_notes(backend, renderer, purpose, question, old_and_new(code))
        checks["diff2"] = (purpose, question, old_and_new(code), result.value["answer"] if result.value else "")
    shared["notes_seconds"] = round(monotonic() - began, 2)
    shared["texts"] = {name: found[3] for name, found in checks.items()}
    for kind in KINDS:
        row = {"kind": kind, **shared}
        for name, (*seen, notes) in checks.items():
            row[name] = spoken(check_answer(backend, renderer, *seen, notes, entry[kind])) if notes else None
        fields = {"question": renderer._masked(question[:1000]), "answer": renderer._masked(entry[kind][:4000])}
        data = json.dumps(fields, ensure_ascii=False, separators=(",", ":")).translate(_ESCAPE)
        text = renderer._chat(COVERS2.replace("{need}", ANSWER_NEEDS[purpose]), "<candidate-data>\n" + data + "\n</candidate-data>")
        row["covers2"] = spoken(backend.choice_probs(text, VERDICT_PREFIX, VERDICT_CHOICES, deadline_s=19))
        if kind in kinds:
            began = monotonic()
            text = data_prompt(renderer, SEEN, {"question": question, "answer": entry[kind]}, code)
            row["seen_text"], row["seen_error"] = written(backend, text, schema(trace=LONG))
            if row["seen_text"]:
                row["seen"] = verdict_after(backend, text, row["seen_text"])
            row["seen_seconds"] = round(monotonic() - began, 2)
        yield row


def judged(backend, renderer, entry, source, kinds):
    views, seconds, errors = {}, {}, {}
    for name in VIEWS:
        seen = view(name, entry["purpose"], entry["judged"], source)
        began = monotonic()
        result = ask_for_notes(backend, renderer, *seen)
        errors[name] = result.error
        views[name], seconds[name] = (seen, result.value["answer"] if result.value else ""), round(monotonic() - began, 2)
    for kind in kinds:
        began = monotonic()
        row = {"kind": kind, "notes": {name: notes for name, (_, notes) in views.items()}, "notes_seconds": seconds, "notes_errors": errors}
        for name, (seen, notes) in views.items():
            row[name] = spoken(check_answer(backend, renderer, *seen, notes, entry[kind])) if notes else None
        row["covers"] = spoken(covers_question(backend, renderer, entry["purpose"], entry["judged"], entry[kind]))
        row["check_seconds"] = round(monotonic() - began, 2)
        yield row


def main(mode, bank, out, cpu="-", items=None):
    entries = [entry for rows in json.loads(Path(bank).read_text()).values() for entry in rows["answers"] + rows["own"] if entry.get("asked")]
    wanted = {tuple(pair) for pair in json.loads(Path(items).read_text())} if items else {(entry["id"], kind) for entry in entries for kind in KINDS}
    sources = {entry["id"]: source_of(entry) for entry in entries}
    out = Path(out)
    done = {row["id"] for row in map(json.loads, out.open())} if out.is_file() else set()
    worker, process = model(cpu)
    with out.open("a") as stream:
        for entry in entries:
            kinds = [kind for kind in KINDS if (entry["id"], kind) in wanted]
            if entry["id"] in done:
                continue
            try:
                rows = list({"trace": traces, "judge": judged}[mode](worker.backend, worker.renderer, entry, sources[entry["id"]], kinds))
            except Exception as error:   # one failed question must not end the run
                print("failed", entry["id"], repr(error)[:200], flush=True)
                continue
            stream.write("".join(json.dumps({"id": entry["id"], "area": entry["area"], "purpose": entry["purpose"], **row}, ensure_ascii=False) + "\n"
                                 for row in rows))
            stream.flush()
    print("done", mode, len(entries), "questions", flush=True)
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
