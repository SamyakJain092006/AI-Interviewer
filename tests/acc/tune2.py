"""Tune the round-2 probability rule using SWE-QA and CoSQA practice probes."""
from argparse import ArgumentParser
from fractions import Fraction
from itertools import product
import json
from pathlib import Path

from ai_interviewer.llm.claim import AGGREGATIONS, MAX_SENTENCES, aggregate_verdicts, sentence_verdict
from tests.acc.run_probs import ACC2_SPLITS, DEV, MAX, example_families
from tests.acc.tune import GRID, load_predictions
from tests.heldout.score import read_rows

# A probability difference is always at least -1, preserving the round-1 rule.
MARGINS = (-1.0, 0.0, 0.1, 0.2, 0.3, 0.4)
ACC1 = Path("runs/acc1/kaggle")
DEV_LABELS = Path("runs/dev/provable.jsonl")
CREDIT_CAP = Fraction(1, 5)


def practice_probe(path, dataset):
    """Allow only the designated practice output layouts, before opening a probe."""
    path = path.resolve()
    if dataset == "sweqa":
        allowed = path.is_relative_to(ACC1.resolve()) and path.parent.name == "probe"
    else:
        allowed = (dataset == "cosqa" and path.parent.name == "cosqa-practice"
                   and path.parent.parent.name == "probe")
    allowed = allowed and path.suffix == ".jsonl"
    if not allowed:
        raise AssertionError(f"expected a {dataset} practice probe, got {path}")
    return path


def split_cases(cases):
    right = [key for key, row in cases.items() if row["option_kind"] == "correct"]
    wrong = [key for key, row in cases.items() if row["option_kind"] == "wrong"]
    if not right or not wrong or len(right) + len(wrong) != len(cases):
        raise ValueError("expected both correct and wrong labels")
    return right, wrong


def provable_ids(path, right):
    rows = read_rows(path)
    if rows.keys() != set(right) or any(type(row["provable"]) is not bool for row in rows.values()):
        raise ValueError(f"{path} must label every right answer with a boolean")
    return [key for key in right if rows[key]["provable"]]


def answer_relation(rows, config):
    votes = [(row["sentence_score"], sentence_verdict(row["p_yes"], row["p_no"],
              config["t_yes"], config["t_no"], config["margin"]))
             for row in rows[:config["k"]]]
    return aggregate_verdicts(votes, config["aggregation"])


def sweep(model, predictions, groups):
    """Share sentence verdicts across all k and aggregation settings."""
    for variant, few_shot in next(iter(predictions.values())):
        arm = (variant, few_shot)
        inputs = {
            name: tuple([[(row["sentence_score"], row["p_yes"], row["p_no"])
                          for row in predictions[name][arm][key]] for key in ids]
                        for ids in sets)
            for name, sets in groups.items()
        }
        for t_yes, t_no, margin in product(GRID, GRID, MARGINS):
            votes = {
                name: tuple([[(score, sentence_verdict(p_yes, p_no, t_yes, t_no, margin))
                              for score, p_yes, p_no in rows] for rows in pool]
                            for pool in pools)
                for name, pools in inputs.items()
            }
            for k, aggregation in product((1, 3, MAX), AGGREGATIONS):
                scores = {}
                for name, (right, wrong) in votes.items():
                    accepted = sum(aggregate_verdicts(case[:k], aggregation) == "supported" for case in right)
                    credited = sum(aggregate_verdicts(case[:k], aggregation) == "supported" for case in wrong)
                    scores[name] = {"accepted": accepted, "right": len(right),
                                    "credited": credited, "wrong": len(wrong)}
                config = dict(model=model, variant=variant, few_shot=few_shot, k=k,
                              aggregation=aggregation, t_yes=t_yes, t_no=t_no, margin=margin)
                yield {"config": config, "sets": scores}


def rates(row):
    return [(Fraction(s["accepted"], s["right"]), Fraction(s["credited"], s["wrong"]))
            for s in row["sets"].values()]


def gap(row):
    values = rates(row)
    return sum(correct - false for correct, false in values) / len(values)


def worst_credit(row):
    return max(false for _, false in rates(row))


def order(row):
    c = row["config"]
    return (-gap(row), sum(false for _, false in rates(row)), c["k"], c["few_shot"],
            c["variant"] != "whole", c["aggregation"] != "any_yes", c["aggregation"],
            c["t_yes"], c["t_no"], c["margin"], c["model"])


def tradeoff(results):
    """Best gap available at each cap, applied independently to each practice set."""
    ranked = sorted(results, key=order)
    return [(cap, next((row for row in ranked if worst_credit(row) <= cap), None))
            for cap in (Fraction(value, 20) for value in range(21))]


def line(row):
    if row is None:
        return "no feasible configuration"
    c = row["config"]
    metrics = ", ".join(
        f"{name} {s['accepted']}/{s['right']} accepted ({s['accepted']/s['right']:.1%}), "
        f"{s['credited']}/{s['wrong']} credited ({s['credited']/s['wrong']:.1%})"
        for name, s in row["sets"].items()
    )
    margin = "off" if c["margin"] == -1 else str(c["margin"])
    return (f"{c['model']} {c['variant']} few_shot={c['few_shot']} k={c['k']} {c['aggregation']} "
            f"yes≥{c['t_yes']} no≥{c['t_no']} margin={margin}; {metrics}; gap {float(gap(row)):+.2%}")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("sweqa", type=Path, nargs="+", help="Round-1 SWE-QA practice probes")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--cosqa", type=Path, nargs="+", help="Round-2 probe/cosqa-practice/model.jsonl files")
    mode.add_argument("--swe-only", action="store_true", help="Recompute the SWE-QA practice screen")
    parser.add_argument("--json", type=Path, help="Write winners and trade-off curves")
    args = parser.parse_args()
    try:
        dev_paths = [practice_probe(path, "sweqa") for path in args.sweqa]
        cosqa_paths = [practice_probe(path, "cosqa") for path in args.cosqa or ()]
        dev = read_rows(DEV)
        right, wrong = split_cases(dev)
        provable = provable_ids(DEV_LABELS, right)
        example_rows = example_families(dev.values())
        groups = {"sweqa": tuple([key for key in ids if dev[key]["row_index"] not in example_rows]
                                 for ids in (provable, wrong))}
        cases = {"sweqa": dev}
        if cosqa_paths:
            cases["cosqa"] = read_rows(ACC2_SPLITS["cosqa-practice"])
            groups["cosqa"] = split_cases(cases["cosqa"])
        if any(not ids for sets in groups.values() for ids in sets):
            raise ValueError("empty practice objective group")
        probes = {}
        for name, paths in (("sweqa", dev_paths), ("cosqa", cosqa_paths)):
            for path in paths:
                model, rows = load_predictions(path, cases[name])
                by_set = probes.setdefault(model, {})
                if name in by_set:
                    raise ValueError(f"duplicate {name} probe for {model}")
                by_set[name] = rows

        print(", ".join(f"{name} {len(right)} positives / {len(wrong)} negatives"
                        for name, (right, wrong) in groups.items()))
        report = {}
        for model, predictions in sorted(probes.items()):
            if predictions.keys() != groups.keys():
                raise ValueError(f"{model} needs practice probes for {', '.join(groups)}")
            results = list(sweep(model, predictions, groups))
            curve = tradeoff(results)
            best = dict(curve)[CREDIT_CAP]
            runtime_best = min((r for r in results if r["config"]["k"] <= MAX_SENTENCES
                                and worst_credit(r) <= CREDIT_CAP), key=order, default=None)
            report[model] = {"best": best, "runtime_best": runtime_best,
                             "tradeoff": [{"cap": float(cap), "best": row} for cap, row in curve]}
            print(f"Best {model} | {line(best)}")
            print(f"Runtime {model} | {line(runtime_best)}")
            for cap, row in curve:
                print(f"  Cap {float(cap):.0%} | {line(row)}")
        if args.json:
            with args.json.open("x", encoding="utf-8") as stream:
                json.dump(report, stream, indent=2)
                stream.write("\n")
    except (AssertionError, KeyError, OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
