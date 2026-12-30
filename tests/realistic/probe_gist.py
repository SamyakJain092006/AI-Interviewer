"""Experiment: grade the gist of a spoken answer in one short call, instead of yes or no.

Usage: python3 probe_gist.py ITEMS.json OUT.jsonl CPU_FOLDER|-
A strict yes or no fell to about 0 for nearly every answer of the first two real candidates. Three ways to ask, each one call without any
written text: "code" sees the code only, "notes" also sees the model's own notes, "blind" sees the notes and no code.
The score is the mean of the grades' values, weighted with their probabilities.
"""

import json
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.llm.claim import VERDICT_CHOICES
from ai_interviewer.llm.notes_judge import _DATA, _DIFF, ask_for_notes, check_answer, covers_question, data_prompt
from cpu_model import model

GRADES = ("A", "B", "C", "D", "E")
PREFIX = '{"grade": "'
GIST = ("A candidate answers a question about their own project from memory, quickly and without looking at the code. " + _DATA + _DIFF +
        "Judge whether they know what the code does, as a fair senior engineer would. Ignore spelling, grammar, missing details and names that are only "
        "nearly right. Grades: A = the main idea is right. B = the main idea is right, with one wrong side detail. C = only a small part is right, or it "
        "is true but does not say what was asked. D = the main idea is wrong for this code. E = it says nothing about the code that could be checked. "
        'Return only the JSON object {"grade": "A" | "B" | "C" | "D" | "E"}.')


def grade(backend, renderer, question, code, notes, answer):
    fields = {"question": question[:1000], **({"notes": notes} if notes else {}), "answer": answer[:4000]}
    found = backend.choice_probs(data_prompt(renderer, GIST, fields, code, PREFIX), PREFIX, GRADES, deadline_s=19)
    return [round(found[name], 4) for name in GRADES]


def main(items, out, cpu="-"):
    items, out = json.loads(Path(items).read_text()), Path(out)
    done = {json.loads(line)["id"] for line in out.open()} if out.is_file() else set()
    worker, process = model(cpu)
    backend, renderer, notes = worker.backend, worker.renderer, {}
    with out.open("a") as stream:
        for item in sorted(items, key=lambda item: item["views"]["file"]):
            if item["id"] in done:
                continue
            try:
                seen = tuple(item["views"]["file"])
                if seen not in notes:
                    notes = {seen: ask_for_notes(backend, renderer, *seen).value}
                written = (notes[seen] or {}).get("answer", "")
                purpose, question, code = seen
                began = monotonic()
                row = {"id": item["id"], "notes": written, "code": grade(backend, renderer, question, code, "", item["answer"])}
                row["seconds"] = round(monotonic() - began, 2)
                row["both"] = grade(backend, renderer, question, code, written, item["answer"])
                row["blind"] = grade(backend, renderer, question, "(not shown)", written, item["answer"])
                if item.get("real"):
                    row["first"] = [round(check_answer(backend, renderer, *seen, written, item["answer"])[name], 4) for name in VERDICT_CHOICES]
                    row["covers"] = [round(covers_question(backend, renderer, purpose, question, item["answer"])[name], 4) for name in VERDICT_CHOICES]
            except Exception as problem:   # one failed answer must not end the run
                print("failed", item["id"], repr(problem)[:200], flush=True)
                continue
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
    print("done", len(items), flush=True)
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
