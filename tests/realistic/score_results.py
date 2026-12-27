"""Score a verification run. Written before the first T4 result was seen (2026-12-27).

Usage: python3 tests/realistic/score_results.py RESULTS_FOLDER REALISTIC_FOLDER
Main table: answers whose intended and blind labels agree. The full set is reported beside it.
"""

from collections import Counter
import json
from math import sqrt
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score_binding import outcome

KINDS = ("right", "partial", "wrong")
RELATIONS = ("supported", "contradicted", "unresolved")


def load(path):
    return json.loads(Path(path).read_text())


def wilson(hits, total):
    if not total:
        return "–"
    rate, z = hits / total, 1.96
    middle, spread = rate + z * z / (2 * total), z * sqrt(rate * (1 - rate) / total + z * z / (4 * total**2))
    low, high = (middle - spread) / (1 + z * z / total), (middle + spread) / (1 + z * z / total)
    return f"{hits}/{total} ({100 * rate:.0f}% [{100 * low:.0f}–{100 * high:.0f}])"


def hybrid(row):
    """The submitted judge: a rule's decision wins, else the model's."""
    return row["rules"] if row.get("rules") in ("supported", "contradicted") else row.get("model", "unresolved")


def answers_table(rows, title):
    print(f"\n### {title}\n\n| Judge | Answer | supported | contradicted | unresolved |\n|---|---|---:|---:|---:|")
    for arm, decide in (("rules only", lambda row: row.get("rules", "unresolved")),
                        ("model only", lambda row: row.get("model", "unresolved")), ("rules + model (submitted)", hybrid)):
        for kind in KINDS:
            found = Counter(decide(row) for row in rows if row["kind"] == kind)
            total = sum(found.values())
            print(f"| {arm} | {kind} | " + " | ".join(wilson(found[name], total) for name in RELATIONS) + " |")


def interviews_table(results, title):
    print(f"\n### {title}\n\n| Simulated candidate | interviews | turns | credit in the notes (confirmed) | provisional support | "
          "contradicted | any level given | job-fit levels | verdicts |\n|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for persona in dict.fromkeys(name.split("/")[1] for name in results):
        rows = [row for name, row in results.items() if name.split("/")[1] == persona]
        turns = [turn for row in rows for turn in row["turns"]]
        confirmed = sum(turn["relation"] == "supported" and turn["confirmed"] for turn in turns)
        provisional = sum(turn["relation"] == "supported" and not turn["confirmed"] for turn in turns)
        against = sum(turn["relation"] == "contradicted" for turn in turns)
        levels = sum(any(level is not None for level in row["levels"].values()) for row in rows)
        print(f"| {persona} | {len(rows)} | {len(turns)} | {confirmed} | {provisional} | {against} | {levels} | "
              f"{sum(row['job_fit'] for row in rows)} | {dict(Counter(row['verdict'] for row in rows))} |")


def main(results, realistic):
    results, realistic = Path(results), Path(realistic)
    blind = {(row["id"], row["intended"]): row["blind"] for row in map(json.loads, (realistic / "blind.jsonl").open())}
    rows = load(results / "answers.json")
    asked = [row for row in rows if row["area"] != "own"]
    agreed = [row for row in asked if blind[row["id"], row["kind"]] == row["kind"]]
    answers_table(agreed, f"Suggested questions, labels agree ({len(agreed)} answers)")
    answers_table(asked, f"Suggested questions, all ({len(asked)} answers)")
    for area in ("understanding", "ownership", "design_reasoning", "job_fit"):
        part = [row for row in agreed if row["area"] == area]
        print(f"- {area}: right supported {wilson(sum(hybrid(r) == 'supported' for r in part if r['kind'] == 'right'), sum(r['kind'] == 'right' for r in part))}, "
              f"wrong supported {wilson(sum(hybrid(r) == 'supported' for r in part if r['kind'] == 'wrong'), sum(r['kind'] == 'wrong' for r in part))}")
    for title, found, bank in (("Interviewer's own questions, sample repositories", rows, "bank.json"),
                               ("Interviewer's own questions, unseen repositories", load(results / "answers-unseen.json"), "bank-unseen.json")):
        gold = {entry["id"]: entry for entries in load(realistic / bank).values() for entry in entries["own"]}
        own = [{**row, "match": outcome(row, gold[row["id"]])} for row in found if row["id"] in gold]
        print(f"\n### {title}\n\n| Matched to | Answer | answers | supported | contradicted |\n|---|---|---:|---:|---:|")
        for match in ("right code", "other code", "not matched"):
            for kind in KINDS:
                part = [row for row in own if row["match"] == match and row["kind"] == kind]
                print(f"| {match} | {kind} | {len(part)} | {sum(hybrid(r) == 'supported' for r in part)} | {sum(hybrid(r) == 'contradicted' for r in part)} |")
    for name, title in (("interviews-hybrid", "Whole interviews, submitted system"),
                        ("interviews-unseen", "Whole interviews, unseen repositories, interviewer's own questions"),
                        ("interviews-model", "Whole interviews, model without the rules")):
        if (results / name / "interviews.json").is_file():
            interviews_table(load(results / name / "interviews.json"), title)
    rules = realistic / "interviews-rules" / "interviews.json"
    interviews_table(load(rules), "Whole interviews, rules without the model (run locally)")
    hostile = load(results / "adversarial/summary.json")
    print(f"\n### Hostile and extreme interviews\n\n{sum(not row['problems'] for row in hostile.values())} of {len(hostile)} cases hold; "
          f"slowest reply {max(row.get('slowest', 0) for row in hostile.values()):.2f} s; "
          f"provisional support on worthless answers {sum(row.get('provisional', 0) for row in hostile.values())}")
    for name, row in hostile.items():
        if row["problems"] or row.get("provisional") or "changed_from_plain" in row:
            print(f"- {name}: problems {row['problems']}, provisional {row.get('provisional')}, changed {row.get('changed_from_plain')}")
    contract = load(results / "contract.json")
    print("\n### Submission route\n\n| Run | exit | start s | suggest max s | record max s | wall s | RAM GB | VRAM GB |\n|---|---:|---:|---:|---:|---:|---:|---:|")
    for name, row in contract.items():
        if isinstance(row, dict):
            method = (row.get("latency") or {}).get("methods", {})
            print(f"| {name} | {row['exit']} | {(row.get('latency') or {}).get('start_seconds', '–')} | "
                  f"{method.get('suggest', {}).get('max_seconds', '–')} | {method.get('record', {}).get('max_seconds', '–')} | "
                  f"{row['wall_seconds']} | {row.get('rss_gb', '–')} | {row.get('vram_gb', '–')} |")
    print("\nrepeat identical:", contract["repeat_identical"])


if __name__ == "__main__":
    main(*sys.argv[1:])
