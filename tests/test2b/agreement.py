"""Unblind the two label files, measure agreement, and build the final label set."""
import collections
import json
from pathlib import Path

root = Path("runs/test2b")
key = json.loads((root / "labelling/blind-key.json").read_text())
cases = {c["id"]: c for c in map(json.loads, open(root / "cases.jsonl"))}
lab = {}
for who in "ab":
    for row in map(json.loads, open(root / f"labelling/labels-{who}.jsonl")):
        lab.setdefault(key[row["id"]], {})[who] = row
assert len(lab) == 60 and all(len(v) == 2 for v in lab.values())
report, final = {}, []
for kind in ("correct", "wrong"):
    ids = [i for i in cases if cases[i]["option_kind"] == kind]
    agree = sum(lab[i]["a"]["relation"] == lab[i]["b"]["relation"] for i in ids)
    pairs = collections.Counter((lab[i]["a"]["relation"], lab[i]["b"]["relation"]) for i in ids)
    report[kind] = {"n": len(ids), "agree": agree, "pairs": {f"{a}/{b}": n for (a, b), n in sorted(pairs.items())}}
# Cohen's kappa over all 60
ids = list(cases)
po = sum(lab[i]["a"]["relation"] == lab[i]["b"]["relation"] for i in ids) / 60
ca = collections.Counter(lab[i]["a"]["relation"] for i in ids)
cb = collections.Counter(lab[i]["b"]["relation"] for i in ids)
pe = sum(ca[k] * cb[k] for k in ca) / 3600
report["all"] = {"agree": round(po * 60), "kappa": round((po - pe) / (1 - pe), 3), "a": ca, "b": cb}
for i, c in cases.items():
    a, b = lab[i]["a"]["relation"], lab[i]["b"]["relation"]
    if c["option_kind"] == "correct":
        label, status = "supported", ("ambiguous" if a != "supported" and b != "supported" else "ok")
    else:
        if a == b == "supported":
            label, status = None, "ambiguous"
        elif a == b:
            label, status = a, "agreed"
        else:
            label, status = None, "disagreed"
    final.append({"id": i, "option_kind": c["option_kind"], "label": label, "status": status,
                  "agent_a": a, "agent_b": b,
                  "unsure": lab[i]["a"]["confidence"] == "unsure" or lab[i]["b"]["confidence"] == "unsure"})
report["final_status"] = collections.Counter(f"{r['option_kind']}:{r['status']}" for r in final)
(root / "labels-final.jsonl").write_text("".join(json.dumps(r) + "\n" for r in final))
(root / "agreement.json").write_text(json.dumps(report, indent=1, default=dict) + "\n")
print(json.dumps(report, indent=1, default=dict))
