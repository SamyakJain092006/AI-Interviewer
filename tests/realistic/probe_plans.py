"""Score answers with plans, and check plans and "will" sentences alone. Works with a code version that has no plans too.

Usage: python3 probe_plans.py CASES.json OUT.jsonl CPU_FOLDER|-
CASES: {"items": rows as for probe_items.py, "plans": rows with id, kind, question, code, text, right}
"""

import json
import os
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.interviewer import Request
from ai_interviewer.llm import notes_judge
from cpu_model import model


def main(cases, out, cpu="-"):
    cases = json.loads(Path(cases).read_text())
    worker, process = model(cpu)
    scoring = getattr(notes_judge, "SCORING", {}).get(os.environ.get("AI_INTERVIEWER_MODEL", ""), {})
    judge = notes_judge.NotesJudge(worker.backend, worker.renderer, notes_judge.THRESHOLDS, **scoring)
    plans = getattr(notes_judge, "plans", None)
    stored = {}
    notes_judge.view = lambda name, purpose, question, source: tuple(stored[id(source)][name])
    notes_judge.shown_code = lambda source: stored[id(source)]["file"][2]
    with Path(out).open("w") as stream:
        def write(row):
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()

        seen = None
        for item in cases["items"]:
            source = type("Stored", (), {"text": item["views"]["excerpt"][2]})()
            stored.clear()
            stored[id(source)] = item["views"]
            if seen != item["views"]["file"]:   # as in an interview: the notes are there when the answer comes
                seen = item["views"]["file"]
                judge.prepare(item["purpose"], item["views"]["file"][1], source)
            began = monotonic()
            found = judge.propose(Request(1, item["id"], item["views"]["file"][1], item["answer"], source, None, item["purpose"]))
            judged, plan = getattr(found, "judgement", None), getattr(found, "plan", None)
            write({"id": item["id"], "relation": found.relation, "seconds": round(monotonic() - began, 2), "correct": judged and round(judged.correct, 4),
                   "complete": judged and judged.complete, "plan": plan and {"text": plan.text, "verdict": plan.verdict, "sure": plan.sure, "why": plan.why, "only": plan.only}})
        for row in cases["plans"] if plans is not None else ():
            began = monotonic()
            left = lambda: 19 - (monotonic() - began)
            if row["kind"] == "today":
                now, later = plans.separate(worker.backend, worker.renderer, row["question"], f"{row['right']} {row['text']}", left)
                write({"id": row["id"], "kind": row["kind"], "later": later, "seconds": round(monotonic() - began, 2)})
            else:
                plan = plans.check(worker.backend, worker.renderer, row["question"], row["code"], row["text"], left)
                write({"id": row["id"], "kind": row["kind"], "verdict": plan.verdict, "sure": plan.sure, "why": plan.why, "seconds": round(monotonic() - began, 2)})
    print("done", len(cases["items"]), len(cases["plans"]), flush=True)
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
