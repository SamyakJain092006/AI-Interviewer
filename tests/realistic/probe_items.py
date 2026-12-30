"""Score a set of written answers with the judge class of the submission, as an interview does.

Usage: python3 probe_items.py ITEMS.json OUT.jsonl CPU_FOLDER|-
ITEMS: rows with id, purpose, answer and "views" (what the judge reads). Nothing in the output says what was intended except the id.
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


def main(items, out, cpu="-"):
    items = json.loads(Path(items).read_text())
    worker, process = model(cpu)
    # The scoring that belongs to the model, as the interviewer picks it. The first submitted version has only one.
    scoring = getattr(notes_judge, "SCORING", {}).get(os.environ.get("AI_INTERVIEWER_MODEL", ""), {})
    judge = notes_judge.NotesJudge(worker.backend, worker.renderer, notes_judge.THRESHOLDS, **scoring)
    print("model", os.environ.get("AI_INTERVIEWER_MODEL"), "scoring", scoring, flush=True)
    # The items hold what both views read, word for word, so the judge is given exactly that.
    stored = {}
    notes_judge.view = lambda name, purpose, question, source: tuple(stored[id(source)][name])
    notes_judge.shown_code = lambda source: stored[id(source)]["file"][2]
    with Path(out).open("w") as stream:
        for item in items:
            source = type("Stored", (), {"text": item["views"]["excerpt"][2]})()
            stored.clear()
            stored[id(source)] = item["views"]
            began = monotonic()
            found = judge.propose(Request(1, item["id"], item["views"]["file"][1], item["answer"], source, None, item["purpose"]))
            judged = getattr(found, "judgement", None)   # the submitted version has no scores
            stream.write(json.dumps({"id": item["id"], "relation": found.relation, "seconds": round(monotonic() - began, 2),
                                     "correct": judged and round(judged.correct, 4), "complete": judged and judged.complete}) + "\n")
            stream.flush()
    print("done", len(items), flush=True)
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
