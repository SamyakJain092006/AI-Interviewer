"""Evaluate the frozen claim configuration once on SWE-QA held-out and CoSQA test."""
from argparse import ArgumentParser
import json
from math import isfinite
from pathlib import Path

from ai_interviewer.llm.claim import AGGREGATIONS, CLAIM_CONFIG, MAX_SENTENCES
from tests.acc.run_probs import ACC2_SPLITS, ARMS
from tests.acc.tune import load_predictions
from tests.acc.tune2 import answer_relation, provable_ids, split_cases
from tests.heldout.score import ci, read_rows

BASELINE_ROOT = Path("runs/heldout-variants/out")
OUTPUT = Path("runs/acc2/final-eval.md")


def frozen_config():
    config = CLAIM_CONFIG.copy()
    if config["frozen"] is not True:
        raise ValueError("CLAIM_CONFIG is still a placeholder")
    if ((config["variant"], config["few_shot"]) not in ARMS
            or config["aggregation"] not in AGGREGATIONS
            or type(config["k"]) is not int or not 1 <= config["k"] <= MAX_SENTENCES
            or type(config["few_shot"]) is not bool
            or type(config["margin"]) not in (int, float) or not -1 <= config["margin"] <= 1
            or any(type(config[key]) not in (int, float) or not isfinite(config[key])
                   or not 0 <= config[key] <= 1 for key in ("t_yes", "t_no"))):
        raise ValueError("CLAIM_CONFIG must match a supported probability probe arm and runtime cap")
    return config


def decisions(probe_dir, split, cases, config):
    path = probe_dir / split / f"{config['model']}.jsonl"
    model, by_arm = load_predictions(path, cases)
    if model != config["model"]:
        raise ValueError(f"{path} contains {model}, expected {config['model']}")
    return {key: answer_relation(rows, config)
            for key, rows in by_arm[(config["variant"], config["few_shot"])].items()}


def fraction(count, total):
    return f"{count}/{total} ({ci(count, total)})"


def supported(relations, keys):
    return sum(relations[key] == "supported" for key in keys)


def swe_row(name, relations, right, provable, wrong):
    values = [fraction(supported(relations, keys), len(keys)) for keys in (right, provable, wrong)]
    return f"| {name} | " + " | ".join(values) + " |"


def cosqa_row(name, relations, true, false):
    accepted, credited = supported(relations, true), supported(relations, false)
    values = (fraction(accepted, len(true)), fraction(credited, len(false)),
              fraction(accepted + len(false) - credited, len(true) + len(false)))
    return f"| {name} | " + " | ".join(values) + " |"


def report(probe_dir, baseline, config):
    swe = read_rows(ACC2_SPLITS["sweqa-heldout"])
    right, wrong = split_cases(swe)
    provable = provable_ids(Path("runs/heldout/provable.jsonl"), right)
    cosqa = read_rows(ACC2_SPLITS["cosqa-test"])
    true, false = split_cases(cosqa)
    old = read_rows(baseline)
    if old.keys() != swe.keys():
        raise ValueError("whole, greedy baseline must cover every held-out SWE-QA case")
    old_relations = {key: row["relation"] for key, row in old.items()}
    frozen_swe = decisions(probe_dir, "sweqa-heldout", swe, config)
    frozen_cosqa = decisions(probe_dir, "cosqa-test", cosqa, config)

    return "\n".join([
        "# Final judge evaluation", "",
        "Configuration frozen on practice data.", "",
        "```json", json.dumps(config, indent=2, sort_keys=True), "```", "",
        "Each entry shows its count, rate and 95% Wilson interval. CoSQA accuracy counts "
        "supported true claims and false claims that received no credit. SWE-QA intervals "
        "are descriptive per answer, with two wrong options sharing each question.", "",
        "## SWE-QA held-out", "",
        "| Judge | Right accepted (all) | Right accepted (provable) | Wrong credited |",
        "|---|---:|---:|---:|",
        swe_row("Frozen probability judge", frozen_swe, right, provable, wrong),
        swe_row("Old default (Granite 3B, whole, greedy)", old_relations, right, provable, wrong),
        "",
        "## CoSQA test", "",
        "| Judge | True accepted | False credited | Accuracy |",
        "|---|---:|---:|---:|",
        cosqa_row("Frozen probability judge", frozen_cosqa, true, false),
        "",
        "The saved whole, greedy baseline covers SWE-QA held-out. "
        "Frozen scores replay saved sentence probabilities without simulating runtime failures.", "",
        f"Probability probes: `{probe_dir}`.", "",
        f"Old baseline: `{baseline}`.", "",
    ])


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("probe_dir", type=Path, help="Round-2 probe directory for the frozen model")
    parser.add_argument("--baseline", type=Path, help="Saved held-out adapter-whole.jsonl")
    args = parser.parse_args()
    try:
        config = frozen_config()
        if OUTPUT.exists():
            raise ValueError(f"{OUTPUT} already records a final evaluation")
        baseline = args.baseline
        if baseline is None:
            matches = list(BASELINE_ROOT.glob("*/results/variants/adapter-whole.jsonl"))
            if len(matches) != 1:
                raise ValueError("expected one saved whole, greedy baseline. Supply --baseline.")
            baseline = matches[0]
        markdown = report(args.probe_dir, baseline, config)
        with OUTPUT.open("x", encoding="utf-8") as stream:
            stream.write(markdown)
    except (KeyError, OSError, ValueError) as error:
        parser.error(str(error))
    print(OUTPUT)


if __name__ == "__main__":
    main()
