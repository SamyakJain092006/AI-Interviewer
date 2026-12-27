"""Score Test 2b arm outputs against labels. Usage: python3 -I tests/test2b/score.py <dir with arm jsonl> [...]"""
import collections
import json
import math
import sys
from pathlib import Path

root = Path("runs/test2b")
labels = {r["id"]: r for r in map(json.loads, open(root / "labels-final.jsonl"))}
REL = ("supported", "contradicted", "unresolved")


def wilson(k, n):
    if not n:
        return (None, None)
    z, p = 1.96, k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(c - h, 2), round(c + h, 2))


def ok(pred, lab):
    return pred == lab["label"]


arms = {}
for d in sys.argv[1:]:
    for f in sorted(Path(d).glob("*.jsonl")):
        if f.name.startswith(("granite", "mellum")):
            arms[f.stem] = {r["id"]: r for r in map(json.loads, open(f))}
result = {}
for arm, rows in arms.items():
    rel = {i: rows[i].get("relation") for i in rows}
    scored = [i for i in labels if labels[i]["status"] in ("ok", "agreed")]
    cor = [i for i in scored if labels[i]["option_kind"] == "correct"]
    wr = [i for i in scored if labels[i]["option_kind"] == "wrong"]
    all_wrong = [i for i in labels if labels[i]["option_kind"] == "wrong"]
    all_cor = [i for i in labels if labels[i]["option_kind"] == "correct"]
    k = lambda ids: sum(ok(rel[i], labels[i]) for i in ids)
    conf = collections.Counter((labels[i]["label"], rel[i]) for i in scored)
    result[arm] = {
        "scored_acc": [k(scored), len(scored), wilson(k(scored), len(scored))],
        "correct_clean_supported": [k(cor), len(cor), wilson(k(cor), len(cor))],
        "wrong_agreed_acc": [k(wr), len(wr), wilson(k(wr), len(wr))],
        "dataset_view_correct_supported": [sum(rel[i] == "supported" for i in all_cor), len(all_cor)],
        "dataset_view_wrong_not_supported": [sum(rel[i] != "supported" for i in all_wrong), len(all_wrong)],
        "false_supported_on_wrong": [sum(rel[i] == "supported" for i in all_wrong), len(all_wrong)],
        "pred_counts": dict(collections.Counter(rel.values())),
        "confusion_label_to_pred": {f"{a}->{b}": n for (a, b), n in sorted(conf.items(), key=str)},
        "quote_valid_when_nonunresolved": [sum(bool(rows[i].get("quote_valid")) for i in rows if rel[i] in ("supported", "contradicted")),
                                           sum(rel[i] in ("supported", "contradicted") for i in rows)],
        "errors": sum(bool(r.get("error")) for r in rows.values()),
        "truncated": sum(bool(r.get("truncated_fields")) for r in rows.values()),
        "p95_s": sorted(r.get("wall_seconds", 0) for r in rows.values())[int(0.95 * len(rows)) - 1],
    }
# paired comparisons (scored cases): discordant counts + exact sign test
names = list(arms)
pairs = {}
scored = [i for i in labels if labels[i]["status"] in ("ok", "agreed")]
for a in names:
    for b in names:
        if a < b and a.split("--")[0] == b.split("--")[0]:
            ra = {i: ok(arms[a][i].get("relation"), labels[i]) for i in scored}
            rb = {i: ok(arms[b][i].get("relation"), labels[i]) for i in scored}
            x = sum(ra[i] and not rb[i] for i in scored); y = sum(rb[i] and not ra[i] for i in scored)
            n = x + y
            p = min(1.0, 2 * sum(math.comb(n, j) for j in range(min(x, y) + 1)) / 2 ** n) if n else 1.0
            pairs[f"{a} vs {b}"] = {"only_first_right": x, "only_second_right": y, "sign_test_p": round(p, 3)}
out = {"arms": result, "paired": pairs}
(root / "scores.json").write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(out, indent=1))
