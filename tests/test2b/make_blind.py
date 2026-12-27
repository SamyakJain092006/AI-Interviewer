"""Write two independently shuffled, blinded labelling inputs and a private key."""
import json
import random
from pathlib import Path

root = Path("runs/test2b")
cases = [json.loads(line) for line in open(root / "cases.jsonl", encoding="utf-8")]
key = {}
for labeller, seed in (("a", 101), ("b", 202)):
    order = list(cases)
    random.Random(seed).shuffle(order)
    rows = []
    for n, case in enumerate(order, 1):
        blind = f"{labeller.upper()}{n:03d}"
        key[blind] = case["id"]
        rows.append({"id": blind, "question": case["question"], "answer": case["answer"],
                     "excerpts": case["excerpts"]})
    (root / "labelling" / f"input-{labeller}.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
(root / "labelling" / "blind-key.json").write_text(json.dumps(key, indent=1) + "\n")
