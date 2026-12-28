"""Read the one scoring of the frozen judge as section 13 of the night research note says. Written before the run.

Usage: python3 tests/realistic/score_final.py PROBE.jsonl BANK.json BLIND.jsonl
Main result: questions the final system asks and the interviewer's own ones, where the intended and the blind label agree.
"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score_results import wilson
from tune_lab import load, upper

KINDS = ("right", "partial", "wrong")


def table(title, rows):
    print(f"\n### {title} ({len({row['id'] for row in rows})} questions)\n\n| Answer | Accepted | Called wrong | Leaves the question open | Not confirmed |")
    print("|---|---:|---:|---:|---:|")
    for kind in KINDS:
        part = [row["relation"] for row in rows if row["kind"] == kind]
        print(f"| {kind} | " + " | ".join(wilson(part.count(name), len(part)) for name in ("supported", "contradicted", "incomplete", "unresolved")) + " |")


def main(probe, bank, blind):
    rows = load(probe)
    entries = {entry["id"]: entry for groups in json.loads(Path(bank).read_text()).values() for entry in groups["answers"] + groups["own"]}
    labels = {(row["id"], row["intended"]): row["blind"] for row in load(blind)}
    if {(row["id"], row["kind"]) for row in rows} != {(name, kind) for name in entries for kind in KINDS}:
        raise SystemExit("the run does not hold every answer of the bank")
    agree = [row for row in rows if labels[row["id"], row["kind"]] == row["kind"]]
    asked = [row for row in agree if entries[row["id"]].get("asked")]
    table("Main result: questions the final system asks, labels agree", asked)
    wrong = [row for row in asked if row["kind"] == "wrong"]
    print(f"\nWrong answers accepted: at most {100 * upper(sum(row['relation'] == 'supported' for row in wrong), len(wrong)):.1f}% (95%, one-sided)")
    print(f"Left out because the labels disagree: {len(rows) - len(agree)} of {len(rows)} answers")
    table("All questions, labels agree", agree)
    table("All questions, intended labels", rows)
    is_part = lambda row: any(f"does the {word}" in entries[row["id"]]["question"] or f"in the {word}" in entries[row["id"]]["question"]
                              for word in ("loop", "branch", "block"))
    if any(map(is_part, asked)):
        table("Asked questions about a part of a long function, labels agree", list(filter(is_part, asked)))
    for name in ("area", "purpose"):
        print(f"\nBy {name}, asked questions: accepted right, partly right, wrong")
        for value in dict.fromkeys(row[name] for row in asked):
            print(f"- {value}: " + ", ".join(wilson(sum(row["relation"] == "supported" for row in part), len(part))
                                             for part in ([row for row in asked if row[name] == value and row["kind"] == kind] for kind in KINDS)))
    seconds = sorted(row["seconds"] for row in rows)
    print(f"\nSeconds for one answer when no notes were written before it: p95 {seconds[int(0.95 * len(seconds))]:.1f}, max {seconds[-1]:.1f}")


if __name__ == "__main__":
    main(*sys.argv[1:])
