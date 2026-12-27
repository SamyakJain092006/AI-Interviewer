"""Score ClaimWorker rows: accuracy (Test 2b clean 31, Test 2 72), repeatability, latency gates."""
import json, sys
from collections import Counter, defaultdict
from pathlib import Path
lab = {r["id"]: r for r in map(json.loads, open("runs/test2b/labels-final.jsonl"))}
clean2 = {json.loads(l)["case_id"] for l in open("runs/test2-labelling/test2-template.jsonl")}
p95 = lambda x: sorted(x)[max(0, int(0.95 * len(x)) - 1)]
for path in sys.argv[1:]:
    rows = [json.loads(l) for l in open(path)]
    by = defaultdict(dict)
    for r in rows: by[r["pass"]][r["id"]] = r
    A = by["A"]
    pos = [i for i in lab if lab[i]["status"] in ("ok", "agreed") and lab[i]["label"] == "supported"]
    neg = [i for i in lab if lab[i]["status"] in ("ok", "agreed") and lab[i]["label"] != "supported"]
    exact = [i for i in lab if lab[i]["status"] in ("ok", "agreed")]
    t2 = [i for i in A if i in clean2]
    same = lambda X: sum((A[i]["relation"], A[i]["span"]) == (X[i]["relation"], X[i]["span"]) for i in A)
    secs = [r["seconds"] for r in rows]; real = [r["seconds"] for r in rows if r["id"].startswith("q")]
    print(f"## {Path(path).name}")
    print(f"- Test 2b right answers accepted: {sum(A[i]['relation']=='supported' for i in pos)}/{len(pos)}")
    print(f"- Test 2b wrong answers credited: {sum(A[i]['relation']=='supported' for i in neg)}/{len(neg)}")
    print(f"- Test 2b exact relation correct: {sum(A[i]['relation']==lab[i]['label'] for i in exact)}/{len(exact)}")
    print(f"- Test 2 false credit: {sum(A[i]['relation']=='supported' for i in t2)}/{len(t2)}; contradicted {sum(A[i]['relation']=='contradicted' for i in t2)}")
    print(f"- Repeat in process (A=B): {same(by['B'])}/{len(A)}; after restart (A=C): {same(by['C'])}/{len(A)}")
    print(f"- Turn seconds: p95 all {p95(secs):.2f}, max all {max(secs):.2f}; realistic p95 {p95(real):.2f}, max {max(real):.2f}")
    print(f"- Relations (pass A): {dict(Counter(r['relation'] for r in A.values()))}")
