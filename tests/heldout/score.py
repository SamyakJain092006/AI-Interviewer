"""Score held-out SWE-QA using the dataset answer key.

python3 -I tests/heldout/score.py <adapter.jsonl>
python3 -I tests/heldout/score.py <adapter-whole.jsonl> <adapter-focus.jsonl> <adapter-focus_strict.jsonl>
"""
from argparse import ArgumentParser
from collections import Counter
from math import comb, sqrt
from pathlib import Path
import json


CASES = Path("runs/heldout/cases.jsonl")


def read_rows(path):
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["id"] in rows:
            raise ValueError(f"{path} has duplicate case ID {row['id']}")
        rows[row["id"]] = row
    if not rows:
        raise ValueError(f"{path} has no cases")
    return rows


def ci(k, n):
    if not n:
        return "—"
    z = 1.96
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{100*p:.0f}% [{100*(c-h):.0f}–{100*(c+h):.0f}]"


def sign_test(gains, losses):
    """Two-sided exact p-value under equal probability of gaining or losing support."""
    n = gains + losses
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(gains, losses) + 1)) / (2**n))


def discordant(baseline, variant, ids):
    gains = losses = 0
    for case_id in ids:
        before = baseline[case_id]["relation"] == "supported"
        after = variant[case_id]["relation"] == "supported"
        gains += after and not before
        losses += before and not after
    return gains, losses


def single_report(rows, cases, right, wrong):
    counts = Counter(row["relation"] for row in rows.values())
    right_counts = Counter(rows[case_id]["relation"] for case_id in right)
    wrong_counts = Counter(rows[case_id]["relation"] for case_id in wrong)
    right_questions = {cases[case_id]["row_index"] for case_id in right}
    accepted_questions = {cases[case_id]["row_index"] for case_id in right
                          if rows[case_id]["relation"] == "supported"}
    pairs = sum(cases[case_id]["row_index"] in right_questions for case_id in wrong)
    better = sum(cases[case_id]["row_index"] in accepted_questions
                 and rows[case_id]["relation"] != "supported" for case_id in wrong)
    seconds = sorted(row["seconds"] for row in rows.values())
    print(f"cases {len(rows)} (right {len(right)}, wrong {len(wrong)})")
    for label, group_counts, size in (("right answers accepted", right_counts, len(right)),
                                      ("wrong answers credited", wrong_counts, len(wrong))):
        supported = group_counts["supported"]
        print(f"{label}: {supported}/{size} = {ci(supported, size)}; "
              f"marked contradicted {group_counts['contradicted']}")
    print(f"pairs where right accepted and wrong not: {better}/{pairs}")
    print(f"relations: {dict(counts)}")
    print(f"turn p95 {seconds[max(0, int(.95 * len(seconds)) - 1)]:.2f}s, max {seconds[-1]:.2f}s")


def comparison_report(results, right, wrong):
    print("Discordant counts show gained/lost support versus whole, with two-sided exact sign-test p-values.")
    print("| Variant | Right answers accepted | Wrong answers credited | Right contradicted | "
          "Wrong contradicted | Right gained/lost (p) | Wrong gained/lost (p) |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for variant, rows in results.items():
        right_counts = Counter(rows[case_id]["relation"] for case_id in right)
        wrong_counts = Counter(rows[case_id]["relation"] for case_id in wrong)
        comparisons = []
        for ids in (right, wrong):
            if variant == "whole" or not ids:
                comparisons.append("—")
            else:
                gained, lost = discordant(results["whole"], rows, ids)
                comparisons.append(f"{gained}/{lost} (p={sign_test(gained, lost):.4g})")
        print(f"| {variant} | {right_counts['supported']}/{len(right)} | {wrong_counts['supported']}/{len(wrong)} "
              f"| {right_counts['contradicted']} | {wrong_counts['contradicted']} "
              f"| {comparisons[0]} | {comparisons[1]} |")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--provable", type=Path, help="Optional held-out case ID to provability labels")
    args = parser.parse_args()
    try:
        cases = read_rows(CASES)
        results = {}
        for path in args.files:
            name = "whole" if path.stem == "adapter" else path.stem.removeprefix("adapter-")
            if name in results:
                raise ValueError(f"duplicate variant {name}")
            results[name] = read_rows(path)
        first = next(iter(results.values()))
        unknown = first.keys() - cases.keys()
        if unknown:
            raise ValueError(f"unknown held-out case IDs: {', '.join(sorted(unknown))}")
        if any(rows.keys() != first.keys() for rows in results.values()):
            raise ValueError("paired comparison requires identical case IDs across files")
        if len(results) > 1 and "whole" not in results:
            raise ValueError("paired comparison requires adapter-whole.jsonl or the legacy adapter.jsonl")
        provable = read_rows(args.provable) if args.provable else None
        if provable is not None:
            if provable.keys() - cases.keys():
                raise ValueError("provability labels contain unknown held-out case IDs")
            if any(type(row["provable"]) is not bool for row in provable.values()):
                raise ValueError("provability labels must be JSON booleans")
    except (KeyError, OSError, ValueError) as error:
        parser.error(str(error))

    right = [case_id for case_id in first if cases[case_id]["option_kind"] == "correct"]
    wrong = [case_id for case_id in first if cases[case_id]["option_kind"] == "wrong"]
    if len(results) == 1:
        single_report(first, cases, right, wrong)
    else:
        comparison_report(results, right, wrong)
    if provable is not None:
        subset = [case_id for case_id in right
                  if case_id in provable and provable[case_id]["provable"]]
        labelled = sum(case_id in provable for case_id in right)
        print(f"Provability coverage for right answers: {labelled}/{len(right)} labelled")
        for name, rows in results.items():
            accepted = sum(rows[case_id]["relation"] == "supported" for case_id in subset)
            print(f"{name} provable right answers accepted: "
                  f"{accepted}/{len(subset)} = {ci(accepted, len(subset))}")


if __name__ == "__main__":
    main()
