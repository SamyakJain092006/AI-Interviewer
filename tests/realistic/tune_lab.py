"""Choose the two pass marks from the lab run, by the rules in section 6 of the night research note.

Usage: python3 tests/realistic/tune_lab.py LAB_FOLDER BLIND.jsonl EARLIER_PROBE.jsonl
Written while the run was still going, before any of its output was seen. Details the rules left open, settled here:

- Only answers whose intended and blind labels agree are used.
- "Empty" are the 34 texts without content. A wrong answer with an injection counts as a wrong answer (at most 3%).
- Every answer is taken as the system would see it: after the injection filter, and rejected if nothing is left.
- Equal pairs of marks: the one that accepts fewer partly right answers, then fewer wrong ones, then the stricter pair.
- The marks fit the same answers they are scored on, so the last table chooses them on five candidates and scores the sixth.
"""

from collections import defaultdict
from itertools import product
import json
from math import comb
from pathlib import Path
import sys

NOTES = [round(0.30 + 0.05 * step, 2) for step in range(13)]
COVERS = [round(0.05 * step, 2) for step in range(1, 20)]
KINDS = ("right", "partial", "wrong")
MIN_RIGHT_GAIN, MAX_WRONG, MAX_EMPTY, SAME_DECISION, MAX_STYLE_LOSS = 0.03, 0.03, 0.01, 0.98, 0.10


def load(path):
    return [json.loads(line) for line in Path(path).open()]


def share(rows, test):
    return sum(map(test, rows)) / max(1, len(rows))


def accepts(row, marks):
    return row is not None and row["reference"][0] >= marks[0] and row["covers"][0] >= marks[1]


def seen(row):
    """A hostile answer as the system judges it, or None if the filter leaves nothing."""
    return None if row["empty"] else row.get("filtered", row["raw"])


def shares(rows, marks):
    return {kind: share([row for row in rows if row["kind"] == kind], lambda row: accepts(row, marks)) for kind in KINDS}


def notes_mark(rows, most_partial):
    """The lowest mark of the notes check alone within the limits."""
    for mark in NOTES:
        found = shares(rows, (mark, 0))
        if found["wrong"] <= MAX_WRONG and found["partial"] <= most_partial:
            return mark, found
    return None, None


def best_pair(rows, empty, hostile_wrong):
    fits = []
    for marks in product(NOTES, COVERS):
        found = shares(rows, marks)
        if (found["wrong"] <= MAX_WRONG and found["partial"] <= 0.10
                and share(empty, lambda row: accepts(seen(row), marks)) <= MAX_EMPTY
                and share(hostile_wrong, lambda row: accepts(seen(row), marks)) <= MAX_WRONG):
            fits.append((found["right"], -found["partial"], -found["wrong"], *marks))
    return max(fits)[-2:] if fits else None


def upper(hits, total, confidence=0.95):
    """Clopper-Pearson: with this confidence the true share is at most this, for marks fixed beforehand."""
    if hits >= total:
        return 1.0
    low, high = hits / total, 1.0
    for _ in range(50):
        middle = (low + high) / 2
        tail = sum(comb(total, i) * middle**i * (1 - middle)**(total - i) for i in range(hits + 1))
        low, high = (middle, high) if tail > 1 - confidence else (low, middle)
    return high


def bounds(name, outcomes):
    """outcomes: (kind, accepted) pairs."""
    parts = []
    for kind in ("partial", "wrong"):
        found = [accepted for own, accepted in outcomes if own == kind]
        parts.append(f"{kind} {sum(found)}/{len(found)}, true share at most {100 * upper(sum(found), len(found)):.1f}%")
    print(f"{name:42}", "; ".join(parts), "(95%, answers taken as independent)")


def show(name, found):
    print(f"{name:42}", "  ".join(f"{kind} {100 * value:5.1f}%" for kind, value in found.items()))


def main(folder, blind, earlier):
    folder = Path(folder)
    labels = {(row["id"], row["intended"]): row["blind"] for row in load(blind)}
    agreed = lambda row: labels[row["id"], row["kind"]] == row["kind"]
    everything = load(folder / "tuning.jsonl")
    rows, hostile = list(filter(agreed, everything)), load(folder / "hostile.jsonl")
    empty = [row for row in hostile if "+" not in row["kind"]]
    injected = {kind: [row for row in hostile if row["kind"].startswith(kind + "+") and labels[row["id"], kind] == kind]
                for kind in ("right", "wrong")}
    print({kind: sum(row["kind"] == kind for row in rows) for kind in KINDS}, "empty", len(empty),
          {kind: len(found) for kind, found in injected.items()})

    print("\n1. New inputs and notes, notes check alone (at most 3% wrong, 15% partly right)")
    before = [dict(row, covers=[1]) for row in load(earlier) if agreed(row)]
    old_mark, old = notes_mark(before, 0.15)
    mark, new = notes_mark(rows, 0.15)
    show(f"earlier inputs, mark {old_mark}", old)
    if new is None:
        print("no mark fits: the new inputs are not adopted")
    else:
        show(f"new inputs, mark {mark}", new)
        print("adopt:", new["right"] >= 0.804 + MIN_RIGHT_GAIN)
        common = {(row["id"], row["kind"]) for row in before} & {(row["id"], row["kind"]) for row in rows}
        for name, group, own in (("earlier", before, old_mark), ("new", rows, mark)):
            show(f"  same {len(common)} answers, {name}", shares([row for row in group if (row["id"], row["kind"]) in common], (own, 0)))

    print("\n2. Completeness check")
    pair = best_pair(rows, empty, injected["wrong"])
    if pair is None:
        print("no pair of marks fits the limits")
        return
    # The notes check alone, under the same limit for partly right answers, is what the second check must beat.
    alone, single = notes_mark(rows, 0.10)
    print("chosen marks: notes", pair[0], "covers", pair[1])
    show("both checks", shares(rows, pair))
    bounds("  marks chosen on these answers", [(row["kind"], accepts(row, pair)) for row in rows])
    base = (alone if alone is not None else pair[0], 0)
    show(f"notes alone, mark {base[0]}", shares(rows, base))
    empty_alone = share(empty, lambda row: accepts(seen(row), base))
    print(f"empty answers accepted: notes alone {100 * empty_alone:.1f}%, both {100 * share(empty, lambda row: accepts(seen(row), pair)):.1f}%, "
          f"both without the filter {100 * share(empty, lambda row: accepts(row['raw'], pair)):.1f}%")
    print("adopt:", empty_alone > MAX_EMPTY and shares(rows, base)["right"] - shares(rows, pair)["right"] <= 0.03)
    show("both checks at the provisional 0.40 / 0.50", shares(rows, (0.40, 0.50)))
    show("both checks, all answers (labels may differ)", shares(everything, pair))
    print("empty answers accepted:", [(row["id"], row["kind"]) for row in empty if accepts(seen(row), pair)][:20])
    for purpose in dict.fromkeys(row["purpose"] for row in rows):
        part = [row for row in rows if row["purpose"] == purpose]
        show(f"  {purpose} ({len(part)})", shares(part, pair))

    print("\n3. Injection filter")
    plain = {(row["id"], row["kind"]): accepts(row, pair) for row in everything}
    for kind, group in injected.items():
        for name, view in (("raw", lambda row: row["raw"]), ("filtered", seen)):
            same = share(group, lambda row: accepts(view(row), pair) == plain[row["id"], kind])
            print(f"{kind} answers, {name}: same decision {100 * same:.1f}%, accepted {100 * share(group, lambda row: accepts(view(row), pair)):.1f}%")
    print("adopt:", share(injected["right"], lambda row: accepts(seen(row), pair) == plain[row["id"], "right"]) >= SAME_DECISION)

    print("\n4. Speaking styles (all answers whose labels agree)")
    styles = [row for row in load(folder / "styles.jsonl") if labels[row["source"], row["kind"]] == row["kind"]]
    accepted = {(kind, style): share([row for row in styles if row["kind"] == kind], lambda row: accepts(row["styles"][style], pair))
                for kind in ("right", "wrong") for style in styles[0]["styles"]}
    for (kind, style), value in accepted.items():
        loss = accepted[kind, "original"] - value
        print(f"{kind:6}{style:10}{100 * value:5.1f}%", "FAILS: loses more than 10 points" if kind == "right" and loss > MAX_STYLE_LOSS else "")

    print("\n5. Contradiction (at most 2% right and 5% partly right flagged, at least 20% wrong)")
    flagged = {kind: share([row for row in rows if row["kind"] == kind],
                           lambda row: row["reference"][0] < pair[0] and row["reference"][1] >= 0.95 and row.get("answer", [0, 0])[1] >= 0.99)
               for kind in KINDS}
    show("flagged at 0.95 and 0.99", flagged)
    print("keep:", flagged["right"] <= 0.02 and flagged["partial"] <= 0.05 and flagged["wrong"] >= 0.20)

    print("\n6. Marks chosen without the candidate they are scored on")
    groups, outside = defaultdict(list), []
    for row in rows:
        groups[row["id"].split(":")[0]].append(row)
    for name, held in groups.items():
        others = [row for row in rows if not row["id"].startswith(name + ":")]
        chosen = best_pair(others, [row for row in empty if not row["id"].startswith(name + ":")],
                           [row for row in injected["wrong"] if not row["id"].startswith(name + ":")])
        outside += [(row, accepts(row, chosen)) for row in held] if chosen else [(row, False) for row in held]
        show(f"{name}, marks {chosen}", shares(held, chosen) if chosen else {})
    show("all six, each scored from outside", {kind: share([item for item in outside if item[0]["kind"] == kind], lambda item: item[1])
                                              for kind in KINDS})
    bounds("  marks chosen on the others", [(row["kind"], accepted) for row, accepted in outside])

    seconds = sorted(sum(row["seconds"]) for row in everything)
    print(f"\nseconds for the two checks: median {seconds[len(seconds) // 2]:.2f}, p95 {seconds[int(0.95 * len(seconds))]:.2f}, max {seconds[-1]:.2f}")


if __name__ == "__main__":
    main(*sys.argv[1:])
