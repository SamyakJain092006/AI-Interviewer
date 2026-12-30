"""Experiment: say what an answer gets right and what is missing, then give a graded verdict.

Usage: python3 probe_compare.py BANK.json STYLES.json ITEMS.json OUT.jsonl CPU_FOLDER|-
For every answer in ITEMS ([id, kind]) the model sees the code, its own notes and the answer. It writes one sentence on what fits and one
on what is missing or different, then chooses yes, partly, no or cannot_tell. The first view and the completeness check of the submitted
judge run on the same answers, so that every mix of the scores can be compared. STYLES adds the same content in five speaking styles.
"""

import json
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.llm.claim import VERDICT_CHOICES
from ai_interviewer.llm.notes_judge import _DATA, _DIFF, ask_for_notes, check_answer, covers_question, data_prompt, view
from ai_interviewer.interviewer import ANSWER_NEEDS
from cpu_model import model
from probe_final import KINDS, source_of

GRADES = ("yes", "partly", "no", "cannot_tell")
COMPARE = ("You assess a spoken answer from a technical interview about the candidate's own code. " + _DATA + _DIFF +
           "The notes were written from the code before the interview and can contain mistakes: when they differ from the code, the code is "
           "right. Read the code for exactly the case that the question asks about. Mind early returns, conditions, integer limits and order. "
           "A full answer to this question says {need}. Speak to the interviewer in plain words. "
           '"fits": one short sentence on what the answer gets right about this code, or "Nothing specific". '
           '"gap": one short sentence on what it gets wrong or leaves out, with what the code really does, or "Nothing important". '
           "Then the verdict: yes if the main point is right, even when the answer is short, informal or leaves out details; partly if what it says "
           "is right but the main point is missing, or if one part is right and another wrong; no if the main point is wrong for this code; "
           "cannot_tell if it says nothing that can be checked. "
           'Return only the JSON object {{"fits": "...", "gap": "...", "verdict": "yes" | "partly" | "no" | "cannot_tell"}}.')
FORM = {"type": "object", "properties": {"fits": {"type": "string", "maxLength": 150}, "gap": {"type": "string", "maxLength": 170}},
        "required": ["fits", "gap"], "additionalProperties": False}


def compare(backend, renderer, purpose, question, code, notes, answer):
    text = data_prompt(renderer, COMPARE.format(need=ANSWER_NEEDS[purpose]),
                       {"question": question[:1000], "notes": notes, "answer": answer[:4000]}, code)
    result = backend.complete(text, schema=FORM, max_tokens=130, deadline_s=19)
    if not result.value:
        return {"error": result.error}
    prefix = json.dumps(result.value, ensure_ascii=False)[:-1] + ', "verdict": "'
    found = backend.choice_probs(text, prefix, GRADES, deadline_s=19)
    return {**result.value, "grades": [round(found[grade], 4) for grade in GRADES]}


def main(bank, styles, items, out, cpu="-"):
    entries = {entry["id"]: entry for rows in json.loads(Path(bank).read_text()).values() for entry in rows["answers"] + rows["own"]}
    wanted = {}
    for name, kind in json.loads(Path(items).read_text()):
        if name in entries:
            wanted.setdefault(name, []).append((kind, "bank", entries[name][kind]))
    for item in json.loads(Path(styles).read_text()):
        if item["source"] in entries:
            wanted.setdefault(item["source"], []).extend((item["kind"], style, text) for style, text in item["styles"].items() if style in ("original", "short"))
    sources = {name: source_of(entries[name]) for name in wanted}
    out = Path(out)
    done = {json.loads(line)["id"] for line in out.open()} if out.is_file() else set()
    worker, process = model(cpu)
    backend, renderer = worker.backend, worker.renderer
    spoken = lambda found: [round(found[name], 4) for name in VERDICT_CHOICES]
    with out.open("a") as stream:
        for name, answers in wanted.items():
            if name in done:
                continue
            entry = entries[name]
            seen = view("file", entry["purpose"], entry["judged"], sources[name])
            rows = []
            try:
                began = monotonic()
                result = ask_for_notes(backend, renderer, *seen)
                notes, notes_seconds = result.value["answer"] if result.value else "", round(monotonic() - began, 2)
                for kind, style, answer in answers:
                    row = {"id": name, "area": entry["area"], "purpose": entry["purpose"], "kind": kind, "style": style, "notes": notes, "notes_seconds": notes_seconds}
                    row["file"] = spoken(check_answer(backend, renderer, *seen, notes, answer)) if notes else None
                    row["covers"] = spoken(covers_question(backend, renderer, entry["purpose"], entry["judged"], answer))
                    began = monotonic()
                    row["compare"] = compare(backend, renderer, *seen, notes, answer)
                    row["compare_seconds"] = round(monotonic() - began, 2)
                    rows.append(row)
            except Exception as error:   # one failed question must not end the run
                print("failed", name, repr(error)[:200], flush=True)
                continue
            stream.write("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
            stream.flush()
    print("done", len(wanted), "questions", flush=True)
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
