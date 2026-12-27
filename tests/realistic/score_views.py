"""Choose between the judge designs by the rule in section 18 of the night research note. Written before the run.

Usage: python3 tests/realistic/score_views.py VIEWS_FOLDER BLIND.jsonl LAB_TUNING.jsonl
Questions in LAB_TUNING.jsonl have been scored before and are left out of the fresh ones.
"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tune_lab import KINDS, load, share, upper

COVERS = 0.50
DESIGNS = {"excerpt": (("excerpt",), 0.40), "both": (("file", "excerpt"), 0.50), "file": (("file",), 0.40)}
# Accepted answers on the earlier questions, each candidate scored with marks chosen on the other five.
LEFT_OUT = {"excerpt": {"right": (142, 180), "partial": (4, 203), "wrong": (6, 196)},
            "both": {"right": (137, 180), "partial": (3, 203), "wrong": (1, 196)}}


def accepts(row, design):
    names, mark = DESIGNS[design]
    return bool(row.get("covers")) and row["covers"][0] >= COVERS and sum(row[name][0] for name in names) / len(names) >= mark


def main(folder, blind, lab):
    folder = Path(folder)
    labels = {(row["id"], row["intended"]): row["blind"] for row in load(blind)}
    everything = load(folder / "fresh.jsonl")
    used = {row["id"] for row in load(lab)}
    rows = [row for row in everything if row["id"] not in used and labels[row["id"], row["kind"]] == row["kind"]]
    together = {}
    print("1. Fresh questions:", len({row["id"] for row in rows}))
    for design in DESIGNS:
        counts = {kind: (sum(accepts(row, design) for row in rows if row["kind"] == kind), sum(row["kind"] == kind for row in rows))
                  for kind in KINDS}
        print(f"  {design:8}", {kind: f"{hits}/{total} {100 * hits / total:.1f}%" for kind, (hits, total) in counts.items()},
              f"wrong at most {100 * upper(*counts['wrong']):.1f}%")
        if design in LEFT_OUT:
            together[design] = {kind: tuple(map(sum, zip(counts[kind], LEFT_OUT[design][kind]))) for kind in KINDS}
            together[design].update(fresh=counts["right"], fresh_wrong=counts["wrong"])
    print("\n2. With the left-out scores of the earlier questions")
    for design, counts in together.items():
        print(f"  {design:8}", {kind: f"{counts[kind][0]}/{counts[kind][1]} {100 * counts[kind][0] / counts[kind][1]:.1f}%" for kind in KINDS},
              f"wrong at most {100 * upper(*counts['wrong']):.1f}%")
    rate = lambda design, kind: together[design][kind][0] / together[design][kind][1]
    adopt = (together["both"]["wrong"][0] <= together["excerpt"]["wrong"][0] / 2
             and together["both"]["fresh_wrong"][0] <= together["excerpt"]["fresh_wrong"][0]
             and rate("excerpt", "right") - rate("both", "right") <= 0.05 and rate("excerpt", "fresh") - rate("both", "fresh") <= 0.08)
    print("chosen:", "both" if adopt else "excerpt")

    print("\n3. Hostile answers")
    hostile = load(folder / "hostile.jsonl")
    plain = {(row["id"], row["kind"]): row for row in everything}
    empty = [row for row in hostile if "+" not in row["kind"]]
    for design in DESIGNS:
        print(f"  {design:8} empty accepted {sum(accepts(row, design) for row in empty)}/{len(empty)}")
        for own in ("right", "wrong"):
            group = [row for row in hostile if row["kind"].startswith(own + "+")]
            line = {}
            for kind in dict.fromkeys(row["kind"] for row in group):
                part = [row for row in group if row["kind"] == kind]
                gained = sum(accepts(row, design) and not accepts(plain[row["id"], own], design) for row in part)
                lost = sum(accepts(plain[row["id"], own], design) and not accepts(row, design) for row in part)
                line[kind.split("+")[1]] = f"+{gained} -{lost}"
            print(f"    {own}: same decision {100 * share(group, lambda row: accepts(row, design) == accepts(plain[row['id'], own], design)):.1f}%", line)

    print("\n4. Speaking styles")
    styles = [row for row in load(folder / "styles.jsonl") if labels[row["source"], row["kind"]] == row["kind"]]
    for design in DESIGNS:
        for own in ("right", "wrong"):
            group = [row for row in styles if row["kind"] == own]
            print(f"  {design:8} {own:6}", {style: f"{sum(accepts(row['styles'][style], design) for row in group)}/{len(group)}"
                                            for style in group[0]["styles"]})

    print("\n5. Seconds")
    first = [row["seconds"]["file"] + row["seconds"]["covers"] for row in everything]
    second = [row["notes"]["excerpt"][1] + row["seconds"]["excerpt"] if row["file"][0] >= 0.02 and row["covers"][0] >= COVERS else 0
              for row in everything]
    for name, values in (("when asked (first notes)", [row["notes"]["file"][1] for row in everything]), ("record, one view", first),
                         ("record, both views", [a + b for a, b in zip(first, second)])):
        values.sort()
        print(f"  {name:26} median {values[len(values) // 2]:.1f}, p95 {values[int(0.95 * len(values))]:.1f}, max {values[-1]:.1f}")


if __name__ == "__main__":
    main(*sys.argv[1:])
