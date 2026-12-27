"""Record raw probabilities of every judge design on the answer bank.

Usage: python3 probe_judges.py BANK.json OUT.jsonl DESIGNS CPU_FOLDER|- [SAMPLE]
DESIGNS is a comma-separated list. SAMPLE keeps that many questions of each purpose, chosen with a fixed seed.
The output is appended row by row, and finished rows are skipped, so a run can be resumed.
"""

from itertools import zip_longest
import json
from pathlib import Path
import random
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cpu_model import model
import judges


def balanced(entries, sample):
    """Up to `sample` questions of each purpose, interleaved so that an early stop is still balanced."""
    random.Random(7).shuffle(entries)
    groups = {}
    for entry in entries:
        groups.setdefault(entry["purpose"], []).append(entry)
    return [entry for row in zip_longest(*(group[:sample] for group in groups.values())) for entry in row if entry]


def main(bank, out, designs, cpu="-", sample=None, kinds=("right", "wrong", "partial")):
    worker, process = model(cpu)
    designs = designs.split(",")
    entries = [entry for rows in json.loads(Path(bank).read_text()).values() for entry in rows["answers"] + rows["own"]]
    if sample:
        entries = balanced(entries, int(sample))
    out = Path(out)
    done = {(row["id"], row["kind"]) for row in map(json.loads, out.open())} if out.is_file() else set()
    with out.open("a") as stream:
        for entry in entries:
            left = [kind for kind in kinds if kind in entry and (entry["id"], kind) not in done]
            if not left:
                continue
            purpose = entry.get("purpose") or ("why" if entry["area"] == "design_reasoning"
                                               and not entry["id"].endswith(":follow") else "how")
            # The current judge gets the file path, the signature and, for a follow-up, the earlier question.
            question, code = entry.get("judged", entry["question"]), entry.get("shown", entry["code"])
            began = monotonic()
            reference = (judges.notes(worker.backend, worker.renderer, question, code, purpose)
                         if "reference" in designs else "")
            wrote = round(monotonic() - began, 2)
            # One design at a time, so that consecutive prompts share the question and the code.
            found, spent = {kind: {} for kind in left}, dict.fromkeys(left, 0.0)
            for design in designs:
                for kind in left:
                    began = monotonic()
                    shown = (entry["question"], entry["code"]) if design == "whole" else (question, code)
                    found[kind].update(judges.judge(worker, *shown, entry[kind], reference, [design], purpose))
                    spent[kind] += monotonic() - began
            for kind in left:
                stream.write(json.dumps({"id": entry["id"], "area": entry["area"], "kind": kind, "purpose": purpose, **found[kind],
                                         "notes": reference, "notes_seconds": wrote, "seconds": round(spent[kind], 2)},
                                        ensure_ascii=False) + "\n")
            stream.flush()
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
