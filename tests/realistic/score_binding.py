"""Score how often the interviewer's own questions are matched to the code that answers them.

Usage: python3 tests/realistic/score_binding.py ANSWERS.json BANK.json
"""

from collections import Counter
import json
from pathlib import Path
import sys


def outcome(row, gold):
    bound = row["bound"]
    if not bound:
        return "not matched"
    same = bound.get("path") == gold["path"] and bound["repo"] == gold["repo"]
    return "right code" if same and bound["start_line"] <= gold["last"] and bound["end_line"] >= gold["first"] else "other code"


if __name__ == "__main__":
    rows, bank = (json.loads(Path(path).read_text()) for path in sys.argv[1:3])
    gold = {entry["id"]: entry for entries in bank.values() for entry in entries["own"]}
    counts = {}
    for row in rows:
        if row["id"] in gold:
            counts.setdefault(row["kind"], Counter())[outcome(row, gold[row["id"]])] += 1
    for kind, found in counts.items():
        print(kind, dict(found))
