"""Does a shorter limit for the judge's notes change its decisions? Only notes that reach the new limit can change.

Usage: python3 probe_cap.py ITEMS.json OUT.jsonl CPU_FOLDER|-
An item is one question seen in one way, with its stored notes and the stored probabilities for each answer. The notes are
written again with the shorter limit, which also gives the time, and every answer is checked again.
The rule for reading the output is in section 21 of the night research note, written before the run.
"""

import json
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.llm import notes_judge
from ai_interviewer.llm.claim import VERDICT_CHOICES
from cpu_model import model

LIMIT = 480


def main(items, out, cpu="-"):
    worker, process = model(cpu)
    backend, renderer = worker.backend, worker.renderer
    full = notes_judge.NOTES_SCHEMA
    schema = json.loads(json.dumps(full))
    schema["properties"]["answer"]["maxLength"] = LIMIT
    with open(out, "w") as stream:
        for item in json.loads(Path(items).read_text()):
            seen = item["purpose"], item["question"], item["code"]
            row = {name: item[name] for name in ("id", "view", "purpose")}
            for name, limited in (("before", full), ("after", schema)):
                notes_judge.NOTES_SCHEMA = limited   # write_notes reads it from the module
                began = monotonic()
                row[name] = notes_judge.write_notes(backend, renderer, *seen)
                row[f"{name}_seconds"] = round(monotonic() - began, 2)
            row["same_as_stored"] = row["before"] == item["notes"]
            row["cut"] = row["before"].startswith(row["after"])
            for name in ("before", "after"):
                row[f"{name}_checks"] = {}
                for kind, answer in item["answers"].items():
                    found = notes_judge.check_answer(backend, renderer, *seen, row[name], answer)
                    row[f"{name}_checks"][kind] = [round(found[choice], 4) for choice in VERDICT_CHOICES]
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
    print("done", flush=True)
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
