"""Tune sentence thresholds on the practice split and report the Pareto frontier."""
from argparse import ArgumentParser
from collections import defaultdict
from itertools import product
import json
from math import isfinite
from pathlib import Path

from tests.acc.run_probs import ARMS, DEV, MAX, example_families, practice_sample
from tests.heldout.score import read_rows

GRID = tuple(value / 10 for value in range(3, 10))


def relation(rows, t_yes, t_no, k, aggregation):
    votes = total = 0
    for row in rows[:k]:
        weight = row["sentence_score"] if aggregation == "weighted_majority" else 1
        total += weight
        if row["p_no"] is None:
            continue
        if row["p_no"] >= t_no:
            return "contradicted"
        if row["p_yes"] >= t_yes:
            votes += weight
    accepted = votes > 0 if aggregation == "any_yes" else 2 * votes > total
    return "supported" if accepted else "unresolved"


def load_predictions(path, labels):
    rows = read_rows(path)
    if rows.keys() != labels.keys():
        raise ValueError(f"{path} must have exactly the requested dev case IDs")
    models = {row["model"] for row in rows.values()}
    if len(models) != 1:
        raise ValueError(f"{path} must contain one model")
    by_arm = {arm: {} for arm in ARMS}
    for case_id, row in rows.items():
        calls = defaultdict(dict)
        for call in row["calls"]:
            arm = (call["variant"], call["few_shot"])
            rank = call["rank"]
            if (arm not in by_arm or type(call["few_shot"]) is not bool
                    or type(rank) is not int or not 1 <= rank <= MAX
                    or rank in calls[arm] or type(call["sentence_score"]) is not int
                    or call["sentence_score"] < 1):
                raise ValueError(f"{path} has invalid sentence metadata for {case_id}")
            values = [call[key] for key in ("p_yes", "p_no", "p_cannot")]
            if values != [None] * 3 or call.get("skipped") != "prompt_limit":
                if (any(type(p) not in (float, int) or not isfinite(p) or not 0 <= p <= 1
                        for p in values) or sum(values) > 1 + 1e-12):
                    raise ValueError(f"{path} has invalid probabilities for {case_id}")
            calls[arm][rank] = call
        ranks = sorted(calls[ARMS[0]])
        if ranks != list(range(1, len(ranks) + 1)) or any(
            sorted(calls[arm]) != ranks for arm in ARMS
        ):
            raise ValueError(f"{path} has inconsistent prompt arms for {case_id}")
        for arm in ARMS:
            by_arm[arm][case_id] = [calls[arm][rank] for rank in ranks]
    return models.pop(), by_arm


def configurations(model, by_arm, labels):
    right = [case_id for case_id, tag in labels.items() if tag == "correct"]
    wrong = [case_id for case_id, tag in labels.items() if tag == "wrong"]
    if not right or not wrong:
        raise ValueError("tuning needs both correct and wrong dev answers")
    for (variant, few_shot), rows in by_arm.items():
        for t_yes, t_no, k, aggregation in product(
            GRID, GRID, (1, 3, MAX), ("any_yes", "majority_yes", "weighted_majority")
        ):
            config = (t_yes, t_no, k, aggregation)
            accepted = sum(relation(rows[case_id], *config) == "supported" for case_id in right)
            credited = sum(relation(rows[case_id], *config) == "supported" for case_id in wrong)
            yield {"model": model, "variant": variant, "few_shot": few_shot, "k": k,
                   "aggregation": aggregation, "t_yes": t_yes, "t_no": t_no,
                   "accepted": accepted, "credited": credited, "right": len(right),
                   "wrong": len(wrong)}


def best_config(results):
    feasible = [row for row in results if 5 * row["credited"] <= row["wrong"]]
    return min(feasible, key=lambda row: (
        row["credited"] * row["right"] - row["accepted"] * row["wrong"],
        row["credited"], row["k"], row["few_shot"], row["variant"] != "whole",
        row["aggregation"] != "any_yes", row["aggregation"],
        row["model"], row["t_yes"], row["t_no"],
    ), default=None)


def frontier(results):
    best_accepted = -1
    for credited, accepted in sorted({(row["credited"], row["accepted"]) for row in results},
                                     key=lambda pair: (pair[0], -pair[1])):
        if accepted > best_accepted:
            best_accepted = accepted
            yield credited, accepted


def print_frontier(label, results):
    first = results[0]
    print(f"{label} trade-off (wrong credited, right accepted):")
    for credited, accepted in frontier(results):
        print(f"  {credited}/{first['wrong']} ({credited/first['wrong']:.1%}), "
              f"{accepted}/{first['right']} ({accepted/first['right']:.1%})")


def print_reference(model, rows, labels):
    counts = dict.fromkeys(("correct", "wrong"), 0)
    totals = dict.fromkeys(counts, 0)
    for case_id, label in labels.items():
        verdicts = [max(("p_cannot", "p_no", "p_yes"), key=row.__getitem__)
                    for row in rows[case_id][:3] if row["p_no"] is not None]
        counts[label] += "p_yes" in verdicts and "p_no" not in verdicts
        totals[label] += 1
    print(f"{model} first-token argmax reference (whole, no examples, top 3): "
          f"right {counts['correct']}/{totals['correct']}, wrong {counts['wrong']}/{totals['wrong']}")


def print_config(label, row):
    if row is None:
        print(f"{label}: no configuration satisfies the 20% cap")
        return
    gap = row["accepted"] / row["right"] - row["credited"] / row["wrong"]
    print(f"{label}: {row['model']} {row['variant']} few_shot={row['few_shot']} "
          f"{row['aggregation']} k={row['k']} yes≥{row['t_yes']} no≥{row['t_no']}; "
          f"right {row['accepted']}/{row['right']}, wrong {row['credited']}/{row['wrong']}, "
          f"gap {gap:+.2%}")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--limit", type=int, help="Smoke-run size, excluding example families")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    try:
        dev = read_rows(DEV)
        example_rows = example_families(dev.values())
        requested = (dev if args.limit is None else
                     {row["id"]: row for row in practice_sample(dev.values(), args.limit)})
        labels = {case_id: row["option_kind"] for case_id, row in requested.items()
                  if row["row_index"] not in example_rows}
        print(f"Scoring {len(labels)} dev cases; excluded {len(requested) - len(labels)} example-family cases")
        all_results = []
        seen_models = set()
        for file in args.files:
            model, rows = load_predictions(file, requested)
            if model in seen_models:
                raise ValueError(f"duplicate model {model}")
            seen_models.add(model)
            results = list(configurations(model, rows, labels))
            all_results.extend(results)
            print_reference(model, rows[("whole", False)], labels)
            print_config("Best", best_config(results))
            print_frontier(model, results)
        print_config("Overall best", best_config(all_results))
        if len(seen_models) > 1:
            print_frontier("Overall", all_results)
    except (KeyError, OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
