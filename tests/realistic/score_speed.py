"""Apply the rules of section 14 of the night research note to the speed run.

Usage: python3 tests/realistic/score_speed.py SPEED_FOLDER BLIND.jsonl
The final decision uses the marks of the current judge: 0.40 on the notes check and 0.50 on the completeness check.
"""

import json
from pathlib import Path
import sys

MARKS = (0.40, 0.50)
KINDS = ("right", "partial", "wrong")


def load(path):
    return {(row["id"], row["kind"]): row for row in map(json.loads, Path(path).open())}


def accepted(row):
    return row["reference"][0] >= MARKS[0] and row["covers"][0] >= MARKS[1]


def main(folder, blind):
    folder = Path(folder)
    labels = {(row["id"], row["intended"]): row["blind"] for row in map(json.loads, open(blind))}
    names = [name for name in ("mapped", "plain", "flash", "flash512") if (folder / f"{name}.jsonl").is_file()]
    rows = {name: load(folder / f"{name}.jsonl") for name in names}
    for name in names:
        print(name, len(rows[name]), json.dumps(json.loads((folder / f"{name}.json").read_text())))
    for before, after in (("mapped", "plain"), ("plain", "flash"), ("flash", "flash512")):
        if before not in rows or after not in rows:
            continue
        shared = sorted(rows[before].keys() & rows[after].keys())
        # The third check runs only after a clear "no", so a row can lack it.
        fields = ("reference", "covers", "answer")
        equal = sum(all(rows[before][key].get(name) == rows[after][key].get(name) for name in fields) for key in shared)
        largest = max(abs(a - b) for key in shared for name in fields
                      for a, b in zip(rows[before][key].get(name, ()), rows[after][key].get(name, ())))
        same = sum(accepted(rows[before][key]) == accepted(rows[after][key]) for key in shared)
        print(f"\n{before} -> {after}: {len(shared)} shared answers, identical probabilities {equal}, largest difference {largest:.4f}, "
              f"same decision {same} ({100 * same / len(shared):.2f}%)")
        for kind in KINDS:
            part = [key for key in shared if key[1] == kind and labels.get(key, kind) == kind]
            old, new = (sum(accepted(rows[name][key]) for key in part) for name in (before, after))
            print(f"  {kind:8} {old}/{len(part)} -> {new}/{len(part)}  ({100 * (new - old) / max(1, len(part)):+.2f} points)")


if __name__ == "__main__":
    main(*sys.argv[1:])
