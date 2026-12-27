"""Print how well each judge design separates right from wrong answers.

Usage: python3 tests/realistic/show_probe.py PROBE.jsonl [BLIND.jsonl]
With BLIND.jsonl, only answers whose two labels agree are used.
"""

import json
import sys


def score(row, design):
    """Higher means more likely right. None when the design was not run or had nothing to judge."""
    value = row.get(design)
    if value is None:
        return None
    if design == "whole":
        return max((yes - no for yes, no, _ in value), default=-1.0)
    yes, no, _ = value
    return no - yes if design == "errors" else yes - no


def main(probe, blind=None):
    rows = [json.loads(line) for line in open(probe)]
    if blind:
        labels = {(row["id"], row["intended"]): row["blind"] for row in map(json.loads, open(blind))}
        rows = [row for row in rows if labels.get((row["id"], row["kind"]), row["kind"]) == row["kind"]]
    designs = dict.fromkeys(name for row in rows for name, value in row.items() if isinstance(value, list))
    for design in designs:
        groups = {kind: [found for row in rows if row["kind"] == kind and (found := score(row, design)) is not None]
                  for kind in ("right", "partial", "wrong")}
        right, partial, wrong = groups.values()
        if not right or not wrong:
            continue
        area = sum((a > b) + 0.5 * (a == b) for a in right for b in wrong) / (len(right) * len(wrong))
        line = f"{design:12} AUC {area:.3f}  n {len(right)}/{len(partial)}/{len(wrong)}"
        for cap in (0.05, 0.10):
            limit = sorted(wrong, reverse=True)[int(cap * len(wrong))]
            line += (f" | wrong ≤{cap:.0%}: right {sum(a > limit for a in right) / len(right):.0%}, "
                     f"partial {sum(a > limit for a in partial) / max(1, len(partial)):.0%} (score > {limit:.2f})")
        print(line)


if __name__ == "__main__":
    main(*sys.argv[1:])
