"""Score the prompt-fix arms (skeptic prompt, claim check) against the existing Test 2b / Test 2 arms.

Usage: python3 -I tests/test2b/score_fixes.py   (run from the repo root; writes runs/prompt-fixes/scores.json)

"checked" applies the new code-level checks offline: a non-unresolved verdict becomes unresolved
unless the quote span is valid and `quote_grounded(quote, excerpts)` holds. For the claim check,
a "yes" or "no" sentence counts only if the sentence itself is grounded.
"""
import json
import math
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from ai_interviewer.llm.schemas import quote_grounded  # noqa: E402
from tests.test2b.claim_check import aggregate  # noqa: E402

R = Path("runs")
cases = {c["id"]: c for c in map(json.loads, open(R / "prompt-fixes/cases.jsonl"))}
lab = {r["id"]: r for r in map(json.loads, open(R / "test2b/labels-final.jsonl"))}
T2B_CLEAN = [i for i in lab if lab[i]["status"] in ("ok", "agreed")]
T2 = [i for i in cases if i not in lab]
gold = {**{i: lab[i]["label"] for i in T2B_CLEAN}, **{i: "unresolved" for i in T2}}


def checked(row, case):
    v = row.get("value")
    if not v or v["relation"] == "unresolved":
        return row.get("relation") or "unresolved"
    a, s, e = case["answer"], v["quote_start"], v["quote_end"]
    if not (0 <= s < e <= len(a)) or not a[s:e].strip():
        return "unresolved"
    return v["relation"] if quote_grounded(a[s:e], "\n".join(case["excerpts"])) else "unresolved"


def claim_checked(row, case):
    ev = "\n".join(case["excerpts"])
    return aggregate([c["verdict"] if quote_grounded(c["sentence"], ev) else "cannot_tell" for c in row["calls"]])


arms = {}  # arm -> {id: (raw, checked, seconds, n_calls)}
for d in ("prompt-fixes/kaggle/res-granite/fixes", "prompt-fixes/kaggle/res-mellum/fixes"):
    for p in sorted((R / d).glob("*.jsonl")):
        if not p.name.startswith(("granite", "mellum")):
            continue
        name = "new:" + p.stem
        for r in map(json.loads, open(p)):
            if r["id"] not in cases:
                continue
            if "verdicts" in r:
                item = (r["relation"], claim_checked(r, cases[r["id"]]), r["wall_seconds"], r["n_calls"])
            else:
                item = (r.get("relation") or "unresolved", checked(r, cases[r["id"]]), r.get("wall_seconds", 0), 1)
            arms.setdefault(name, {})[r["id"]] = item
for d in ("test2b/kaggle/res-granite/test2b", "test2b/kaggle/res-mellum/test2b"):
    for p in sorted((R / d).glob("*.jsonl")):
        if p.name.startswith(("granite", "mellum")):
            for r in map(json.loads, open(p)):
                arms.setdefault("old:" + p.stem, {})[r["id"]] = (
                    r.get("relation") or "unresolved", checked(r, cases[r["id"]]), r.get("wall_seconds", 0), 1)
t2_all = {}  # arm -> list over 5 repeats
for d in ("m1-results/ai-interviewer-m1-measure-wb-3-m1b-v1/full",
          "m1-results/second-account-ai-interviewer-m1-measure-wa-1-m1b-v1/full"):
    for p in sorted((R / d).glob("*-C.jsonl")):
        arm = p.stem[:-2]
        if not arm.startswith(("granite4.2-3b--", "mellum2.1-12b-a2.5b--")):
            continue
        rows = [r for r in map(json.loads, open(p))
                if r["id"] in T2 and r.get("suite") is None and r.get("grammar") and r.get("value")]
        if not rows:
            continue
        for r in rows:
            item = (r["relation"], checked(r, cases[r["id"]]), r.get("wall_seconds", 0), 1)
            t2_all.setdefault("old:" + arm, []).append(item)
            if r["repeat"] == "repeat-1":
                arms.setdefault("old:" + arm, {})[r["id"]] = item


def p95(xs):
    xs = sorted(xs)
    return round(xs[max(0, math.ceil(0.95 * len(xs)) - 1)], 2) if xs else None


def sign_p(x, y):
    n = x + y
    return round(min(1.0, 2 * sum(math.comb(n, j) for j in range(min(x, y) + 1)) / 2 ** n), 3) if n else 1.0


res = {}
for arm, rows in sorted(arms.items()):
    out = {}
    for k, label in ((0, "raw"), (1, "checked")):
        cor = [i for i in T2B_CLEAN if lab[i]["option_kind"] == "correct" and i in rows]
        wr = [i for i in T2B_CLEAN if lab[i]["option_kind"] == "wrong" and i in rows]
        t2 = [i for i in T2 if i in rows]
        out[label] = {
            "t2b_right_accepted_of_8": [sum(rows[i][k] == "supported" for i in cor), len(cor)],
            "t2b_wrong_credited_of_23": [sum(rows[i][k] == "supported" for i in wr), len(wr)],
            "t2b_clean_correct_of_31": [sum(rows[i][k] == gold[i] for i in cor + wr), len(cor + wr)],
            "t2_false_credit_per_case": [sum(rows[i][k] == "supported" for i in t2), len(t2)],
            "t2_correct_unresolved_per_case": [sum(rows[i][k] == "unresolved" for i in t2), len(t2)],
        }
        if arm in t2_all:
            out[label]["t2_false_credit_of_360_calls"] = [sum(x[k] == "supported" for x in t2_all[arm]), len(t2_all[arm])]
        out[label]["pred_counts_t2b_all60"] = dict(Counter(rows[i][k] for i in rows if i in lab))
    out["p95_turn_seconds_t2b"] = p95([rows[i][2] for i in rows if i in lab])
    out["p95_turn_seconds_t2"] = p95([rows[i][2] for i in rows if i in T2])
    out["max_turn_seconds"] = round(max(v[2] for v in rows.values()), 2)
    out["calls"] = sum(v[3] for v in rows.values())
    out["mean_calls_per_case"] = round(out["calls"] / len(rows), 2)
    res[arm] = out

pairs = {}
for a in arms:
    for b in arms:
        if a.startswith("new:") and a != b and a.split(":")[1].split("--")[0] == b.split(":")[1].split("--")[0]:
            for k, label in ((0, "raw"), (1, "checked")):
                for setname, ids in (("t2b31", T2B_CLEAN), ("t2_72", T2)):
                    ids = [i for i in ids if i in arms[a] and i in arms[b]]
                    if not ids:
                        continue
                    x = sum(arms[a][i][k] == gold[i] and arms[b][i][k] != gold[i] for i in ids)
                    y = sum(arms[b][i][k] == gold[i] and arms[a][i][k] != gold[i] for i in ids)
                    pairs[f"{a} vs {b} [{label} {setname}]"] = {"only_new_right": x, "only_other_right": y,
                                                               "n": len(ids), "sign_p": sign_p(x, y)}
out = {"arms": res, "paired": pairs}
(R / "prompt-fixes/scores.json").write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(out, indent=1))
