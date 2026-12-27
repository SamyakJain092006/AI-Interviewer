"""Choose the pass marks of the notes judge. The rules were fixed on 2026-12-27 before any T4 result was seen.

Usage: python3 tests/realistic/tune_notes.py RESULTS_FOLDER BLIND.jsonl

Support: one mark for all purposes, the lowest of 0.30, 0.35 ... 0.90 that accepts at most 3% of wrong and 15% of
partial answers. Contradiction: needs "no" from the notes check (at least 0.95) and from the separate whole-answer check;
the lowest mark for the second that flags at most 2% of right and 5% of partial answers, used only if it finds at
least 20% of the wrong ones. Claims: the lowest mark that verifies at most 5% of false variants.
Only tuning data is read, and only answers whose intended and blind labels agree.
"""

import json
from pathlib import Path
import sys

MARKS = [round(0.30 + 0.05 * step, 2) for step in range(13)]
HIGH = [round(0.50 + 0.05 * step, 2) for step in range(10)] + [0.97, 0.99]


def share(rows, test):
    return sum(map(test, rows)) / max(1, len(rows))


def main(results, blind):
    results = Path(results)
    labels = {(row["id"], row["intended"]): row["blind"] for row in map(json.loads, open(blind))}
    rows = [row for row in map(json.loads, (results / "probe-tuning.jsonl").open()) if labels[row["id"], row["kind"]] == row["kind"]]
    by_kind = {kind: [row for row in rows if row["kind"] == kind] for kind in ("right", "partial", "wrong")}
    print({kind: len(found) for kind, found in by_kind.items()})
    print("\nmark  right  partial  wrong")
    chosen = None
    for mark in MARKS:
        found = {kind: share(items, lambda row: row["reference"][0] >= mark) for kind, items in by_kind.items()}
        fits = found["wrong"] <= 0.03 and found["partial"] <= 0.15
        if fits and chosen is None:
            chosen = mark
        print(f"{mark:.2f}  {found['right']:.3f}  {found['partial']:.3f}  {found['wrong']:.3f}", "<- chosen" if mark == chosen else "")
    print("support mark:", chosen)
    for purpose in dict.fromkeys(row["purpose"] for row in rows):
        print(" ", purpose, {kind: f"{sum(r['reference'][0] >= (chosen or 1) for r in items if r['purpose'] == purpose)}/"
                                   f"{sum(r['purpose'] == purpose for r in items)}" for kind, items in by_kind.items()})
    if all("answer" in row for row in rows):
        second = None
        for mark in HIGH:
            found = {kind: share(items, lambda row: row["reference"][1] >= 0.95 and row["answer"][1] >= mark)
                     for kind, items in by_kind.items()}
            if found["right"] <= 0.02 and found["partial"] <= 0.05 and found["wrong"] >= 0.20:
                second = mark
                print(f"contradiction mark {mark}: flags right {found['right']:.3f}, partial {found['partial']:.3f}, wrong {found['wrong']:.3f}")
                break
        if second is None:
            print("contradiction: no mark meets the rule, so the judge never says contradicted")
    if all("whole" in row for row in rows):
        def old(row):
            votes = ["no" if no >= 0.9 else "yes" if yes >= 0.8 else "?" for yes, no, _ in row["whole"]]
            return "yes" in votes and "no" not in votes
        print("judge frozen on 2026-12-26, same answers:", {kind: f"{sum(map(old, items))}/{len(items)}" for kind, items in by_kind.items()})
        for mark in (0.5, 0.8):
            print(f"whole answer without notes, mark {mark}:", {kind: f"{sum(r['answer'][0] >= mark for r in items)}/{len(items)}" for kind, items in by_kind.items()})
    claims = [json.loads(line) for line in (results / "claims-samples.jsonl").open()]
    true = [row for row in claims if row["label"] == "verified"]
    other = [row for row in claims if row["label"] != "verified"]
    print("\nclaim mark  verified claims  false variants  claims the code does not show")
    picked = None
    for mark in HIGH:
        false = share(claims, lambda row: row["false_claim"][0] >= mark)
        if false <= 0.05 and picked is None:
            picked = mark
        print(f"{mark:.2f}  {share(true, lambda row: row['claim'][0] >= mark):.3f}  {false:.3f}  "
              f"{share(other, lambda row: row['claim'][0] >= mark):.3f}", "<- chosen" if mark == picked else "")
    print("claim mark:", picked)


if __name__ == "__main__":
    main(*sys.argv[1:])
