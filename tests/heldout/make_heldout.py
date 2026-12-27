"""Held-out SWE-QA test set for the submission (never used in tuning).

Same rules as tests/test2b/make_cases.py, but excludes every row used by Test 2b, uses a new
seed and samples 150 questions (1 correct + 2 wrong options each). Ground truth = the dataset's
correct_answer; no AI labels. Internal evaluation only (dataset card: Apache-2.0).
python3 -I tests/heldout/make_heldout.py runs/test2b/data/oracle.jsonl runs/heldout
"""
import json, random, re, sys
from pathlib import Path

SEED, N = 20261226, 150
OPINION = re.compile(r"\b(should|could|would|better|best|improve|recommend)\b", re.I)


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def sample_cases(rows, used, *, seed, id_prefix):
    eligible = [(i, r) for i, r in enumerate(rows) if i not in used and not OPINION.search(r["question"])
                and r["correct_answer"] in "ABCD" and len(r["code"]) <= 3500
                and len({(r["options"][k] or "").strip() for k in "ABCD"} - {""}) == 4]
    rng = random.Random(seed)
    chosen = rng.sample(eligible, N)
    cases = []
    for qn, (index, row) in enumerate(chosen, 1):
        correct = row["correct_answer"]
        for option in [correct, *sorted(rng.sample([k for k in "ABCD" if k != correct], 2))]:
            cases.append({"id": f"{id_prefix}{qn:03d}-{option}", "option_kind": "correct" if option == correct else "wrong",
                          "row_index": index, "repo": row["repo"], "question": row["question"],
                          "answer": row["options"][option].strip(), "excerpts": [row["code"]]})
    meta = {"dataset": "lailaelkoussy/swe-qa", "revision": "579a8e1220c46742213998a36ccbb26c8bd26468",
            "seed": seed, "eligible": len(eligible),
            "questions": N, "cases": len(cases), "repos": len({c["repo"] for c in cases})}
    return cases, meta


def write_split(out, cases, meta):
    (out / "cases.jsonl").write_text(
        "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases), encoding="utf-8"
    )
    (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(meta)


def main(source, out):
    used = {row["row_index"] for row in read_jsonl("runs/test2b/cases.jsonl")}
    cases, meta = sample_cases(read_jsonl(source), used, seed=SEED, id_prefix="h")
    write_split(Path(out), cases, {**meta, "excluded_test2b_rows": len(used)})


if __name__ == "__main__":
    main(*sys.argv[1:])
