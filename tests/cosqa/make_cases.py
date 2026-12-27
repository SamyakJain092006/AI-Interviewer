"""Turn CoSQA (Huang et al., ACL 2021; MIT licence; >=3 human annotators per pair) into
claim-check cases for the AI Interviewer.

Each CoSQA pair is (web query, Python function, label 1/0: does the code answer the query).
We rewrite the query as a candidate's claim about the function and ask about the function:
  question: "What does <name> do?"   answer: "It is used to <query without 'python'>."
label 1 -> the claim is true of the code (expected: supported); 0 -> not true (expected: not supported).
Test set  = official cosqa-dev.json (604 pairs, human labels).
Practice  = 600 pairs sampled (seed 20261228) from cosqa-train.json, disjoint by code from the test set.
python3 -I tests/cosqa/make_cases.py runs/cosqa/data runs/cosqa
"""
import json, random, re, sys
from pathlib import Path

def claim(query):
    q = re.sub(r"^\s*(how to |how do i |python3? |in python |python3? how to )+", "", query.strip(), flags=re.I)
    q = re.sub(r"\b(in |with |using )?python3?\b", "", q, flags=re.I)
    q = re.sub(r"\s+", " ", q).strip(" ?.")
    return f"It is used to {q}."

def name(code):
    m = re.search(r"def\s+([A-Za-z_][A-Za-z0-9_]*)", code)
    return m.group(1) if m else "this function"

def convert(rows, prefix):
    out = []
    for i, r in enumerate(rows):
        out.append({"id": f"{prefix}{i:04d}", "source_idx": r["idx"], "option_kind": "correct" if r["label"] == 1 else "wrong",
                    "query": r["doc"], "question": f"What does {name(r['code'])} do?", "answer": claim(r["doc"]),
                    "excerpts": [r["code"]]})
    return out

def main(src, out):
    src, out = Path(src), Path(out)
    test = json.load(open(src / "cosqa-dev.json"))
    train = json.load(open(src / "cosqa-train.json"))
    test_codes = {r["code"] for r in test}
    pool = [r for r in train if r["code"] not in test_codes and len(r["code"]) <= 3500]
    rng = random.Random(20261228)
    pos = rng.sample([r for r in pool if r["label"] == 1], 300); neg = rng.sample([r for r in pool if r["label"] == 0], 300)
    practice = pos + neg; rng.shuffle(practice)
    for name_, rows, prefix in (("test", test, "cq-t"), ("practice", practice, "cq-p")):
        cases = convert(rows, prefix)
        (out / f"{name_}.jsonl").write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases))
        print(name_, len(cases), sum(c["option_kind"] == "correct" for c in cases), "true claims")
    (out / "meta.json").write_text(json.dumps({"source": "github.com/Jun-jie-Huang/CoCLR data/qa (CoSQA)", "license": "MIT",
        "test": "cosqa-dev.json (604)", "practice": "600 from cosqa-train.json, seed 20261228, balanced, code-disjoint from test"}, indent=2))

if __name__ == "__main__":
    main(*sys.argv[1:])
