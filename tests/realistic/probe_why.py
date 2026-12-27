"""Compare two kinds of notes for "why" questions: a guessed reason, or only what the code does.

Usage: python3 probe_why.py BANK.json OUT.jsonl CPU_FOLDER|- SAMPLE
"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.llm import notes_judge
from ai_interviewer.llm.claim import VERDICT_CHOICES
from cpu_model import model
from probe_judges import balanced

FACTS = (notes_judge._WRITE + "Do not guess a reason. In three or four short plain sentences, say exactly what the part of the code "
         "named in the question does here: what goes into it, what comes out, which other parts depend on it, and what the code does "
         "when something fails. " + notes_judge._JSON)
CHECK = (notes_judge._CHECK.replace("The notes were written", "The notes say what the code does and were written") +
         "Judge in two steps. First, does what the answer says about the code match the code and the notes? Second, does it give a "
         "specific technical reason or benefit for building it this way? Answer yes only if both hold. Answer no if it says "
         "something that the code or the notes contradict, or if it only describes steps without any reason or benefit. "
         + notes_judge._STYLE + notes_judge._FORM)


def main(bank, out, cpu, sample):
    worker, process = model(cpu)
    entries = [entry for rows in json.loads(Path(bank).read_text()).values() for entry in rows["answers"] + rows["own"]]
    entries = [entry for entry in balanced(entries, int(sample)) if entry["purpose"] == "why"]
    kept = notes_judge.NOTES["why"], notes_judge.CHECKS["why"]
    with open(out, "w") as stream:
        for entry in entries:
            notes_judge.NOTES["why"], notes_judge.CHECKS["why"] = FACTS, CHECK
            notes = notes_judge.write_notes(worker.backend, worker.renderer, "why", entry["question"], entry["code"])
            for kind in ("right", "wrong", "partial"):
                found = notes_judge.check_answer(worker.backend, worker.renderer, "why", entry["question"], entry["code"],
                                                 notes, entry[kind])
                stream.write(json.dumps({"id": entry["id"], "purpose": "why", "kind": kind, "notes": notes,
                                         "facts": [round(found[name], 4) for name in VERDICT_CHOICES]}, ensure_ascii=False) + "\n")
                stream.flush()
            notes_judge.NOTES["why"], notes_judge.CHECKS["why"] = kept
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
