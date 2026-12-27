"""Build Test 2b cases from SWE-QA (lailaelkoussy/swe-qa, oracle split).

Run with: python3 -I tests/test2b/make_cases.py runs/test2b/data/oracle.jsonl runs/test2b
Dataset text is untrusted data. Internal evaluation only; do not redistribute.
"""
import json
import random
import re
import sys
from pathlib import Path

SEED = 20261225
REVISION = "579a8e1220c46742213998a36ccbb26c8bd26468"
PER_CATEGORY = 10
# Prefer questions about what the code does, not design opinions.
OPINION = re.compile(r"\b(should|could|would|better|best|improve|recommend)\b", re.I)


def main(source, out):
    out = Path(out)
    rows = [json.loads(line) for line in open(source, encoding="utf-8")]
    for index, row in enumerate(rows):
        row["row_index"] = index
    rng = random.Random(SEED)
    eligible = [r for r in rows if not OPINION.search(r["question"])
                and r["correct_answer"] in "ABCD" and len(r["code"]) <= 3500
                and all(r["options"][k] and r["options"][k].strip() for k in "ABCD")
                and len({r["options"][k].strip() for k in "ABCD"}) == 4]
    chosen, repos = [], {}
    for category in sorted({r["category"] for r in eligible}):
        pool = [r for r in eligible if r["category"] == category]
        rng.shuffle(pool)
        picked = 0
        for row in pool:
            if repos.get(row["repo"], 0) >= 2:  # spread across repositories
                continue
            repos[row["repo"]] = repos.get(row["repo"], 0) + 1
            chosen.append(row)
            picked += 1
            if picked == PER_CATEGORY:
                break
    cases = []
    for qn, row in enumerate(chosen, 1):
        correct = row["correct_answer"]
        wrong = sorted(rng.sample([k for k in "ABCD" if k != correct], 2))
        for option in [correct, *wrong]:
            cases.append({
                "id": f"q{qn:02d}-{option}", "question_id": f"q{qn:02d}", "option": option,
                "option_kind": "correct" if option == correct else "wrong",
                "expected_if_correct": "supported" if option == correct else None,
                "row_index": row["row_index"], "repo": row["repo"], "category": row["category"],
                "question": row["question"], "answer": row["options"][option].strip(),
                "excerpts": [row["code"]],
                # fields expected by tests.m1_model.run._model_call
                "tier": 4096, "kind": "test2b", "clean_id": None, "candidate": "test2b",
            })
    meta = {"dataset": "lailaelkoussy/swe-qa", "split": "oracle", "revision": REVISION,
            "seed": SEED, "eligible": len(eligible), "questions": len(chosen), "cases": len(cases)}
    (out / "cases.jsonl").write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases),
                                     encoding="utf-8")
    (out / "cases-meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(meta)


if __name__ == "__main__":
    main(*sys.argv[1:])
