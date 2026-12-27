"""Compare two kinds of notes for "adapt" questions: a proposed change, or only what the code does today.

Usage: python3 probe_adapt.py BANK.json OUT.jsonl CPU_FOLDER|- SAMPLE
"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.llm import notes_judge
from ai_interviewer.llm.claim import VERDICT_CHOICES
from cpu_model import model
from probe_judges import balanced

TODAY = (notes_judge._WRITE + "Do not propose any change. In three or four short plain sentences, say exactly what the shown code does "
         "today in the situation of the question: the order of its steps, what it keeps in memory or on disk, and which "
         "comments or checks in the code already deal with that situation. " + notes_judge._JSON)
CHECK = (notes_judge._CHECK.replace("The notes were written", "The notes say what the code does today and were written") +
         "Judge in two steps. First, does the answer describe the current code correctly? Second, does it name a specific change "
         "that would meet the new situation, or show correctly that the code already copes? Answer yes only if both hold. Answer "
         "no if it says something about the current code that the code or the notes contradict, if the change would not meet the "
         "situation, or if it only describes the current code. " + notes_judge._STYLE + notes_judge._FORM)


def main(bank, out, cpu, sample):
    worker, process = model(cpu)
    entries = [entry for rows in json.loads(Path(bank).read_text()).values() for entry in rows["answers"] + rows["own"]]
    entries = [entry for entry in balanced(entries, int(sample)) if entry["purpose"] == "adapt"]
    with open(out, "w") as stream:
        for entry in entries:
            kept = notes_judge.NOTES["adapt"], notes_judge.CHECKS["adapt"]
            notes_judge.NOTES["adapt"], notes_judge.CHECKS["adapt"] = TODAY, CHECK
            notes = notes_judge.write_notes(worker.backend, worker.renderer, "adapt", entry["question"], entry["code"])
            for kind in ("right", "wrong", "partial"):
                found = notes_judge.check_answer(worker.backend, worker.renderer, "adapt", entry["question"], entry["code"],
                                                 notes, entry[kind])
                stream.write(json.dumps({"id": entry["id"], "purpose": "adapt", "kind": kind, "notes": notes,
                                         "today": [round(found[name], 4) for name in VERDICT_CHOICES]}, ensure_ascii=False) + "\n")
                stream.flush()
            notes_judge.NOTES["adapt"], notes_judge.CHECKS["adapt"] = kept
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
