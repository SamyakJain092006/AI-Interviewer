"""Score the readers of job descriptions against two blind readings and the people's line labels.

usage: python3 -m tests.bonus.real.score_ads SET READER [-v]     SET dev or sealed, READER words, wide or model:FILE.jsonl
Terms are compared by their entry in the public vocabulary (K8s is Kubernetes), otherwise by their letters.
"""

import json
from pathlib import Path
import re
import sys

from bonus.job import parse_job, wide, words
from bonus.vocabulary import entry_for

RUNS = Path("runs/ads")


def key(term):
    entry = entry_for(term)
    text = entry["name"] if entry else term
    text = re.sub(r"[^a-z0-9+#]", "", text.casefold())
    return text[:-1] if len(text) > 4 and text.endswith("s") and not text.endswith(("js", "ss")) else text


def reading(name, reader):
    found = {}
    for path in sorted((RUNS / "label").glob(f"{name}-?.{reader}.out")):
        text = path.read_text()
        for ad in json.loads(text[text.index("["):text.rindex("]") + 1]):
            found[ad["id"]] = ad
    return found


def tool(ad, lines, reader):
    """{key: (term, priority, line numbers)} and whether the ad is usable."""
    if reader.startswith("model:"):
        rows = {json.loads(line)["id"]: json.loads(line) for line in Path(reader[6:]).read_text().splitlines()}
        items = [item for item in rows[ad["id"]]["items"] if lines[item["line"] - 1]]
        return {key(item["term"]): (item["term"], item["priority"], [item["line"]]) for item in items}, bool(items)
    report = parse_job("\n".join(lines), {"words": words, "wide": wide}[reader])
    out = {}
    for item in report["requirements"]:
        if item["names"]:
            where = [n for n, line in enumerate(lines, 1) if item["source"] in line]
            for term in item["names"]:
                old = out.get(key(term))
                if old is None or ("unspecified", "good", "must").index(item["priority"]) > ("unspecified", "good", "must").index(old[1]):
                    out[key(term)] = (term, item["priority"], where)
    return out, report["jd_status"] == "usable"


def score(name, reader, verbose=False):
    ads = json.loads((RUNS / f"{name}.json").read_text())
    a, b = reading(name, "A"), reading(name, "B")
    n = dict.fromkeys(("must", "must_found", "out", "out_ok", "same", "same_ok", "usable", "refused", "twins", "accepted", "not_asked", "both", "either"), 0)
    misses, extra = {}, {}
    for ad in ads:
        one, two = ({key(i["term"]): i for i in side[ad["id"]]["items"]} for side in (a, b))
        n["both"] += len(one.keys() & two.keys())
        n["either"] += len(one.keys() | two.keys())
        found, usable = tool(ad, ad["lines"], reader)
        must = [k for k in one.keys() & two.keys() if one[k]["priority"] == two[k]["priority"] == "must"]
        n["must"] += len(must)
        n["must_found"] += sum(k in found for k in must)
        for k in must:
            if k not in found:
                misses[k] = misses.get(k, 0) + 1
        n["out"] += len(found)
        n["out_ok"] += sum(k in one or k in two for k in found)
        for k in found:
            if k not in one and k not in two:
                extra[k] = extra.get(k, 0) + 1
        agreed = [k for k in found if k in one and k in two and one[k]["priority"] == two[k]["priority"]]
        n["same"] += len(agreed)
        n["same_ok"] += sum(found[k][1] == one[k]["priority"] for k in agreed)
        n["not_asked"] += sum(bool(set(where) & set(ad["not_asked"])) and k not in one and k not in two for k, (_, _, where) in found.items())
        if a[ad["id"]]["usable"] and b[ad["id"]]["usable"]:
            n["usable"] += 1
            n["refused"] += not usable
        # The vague twin: every line that names something a reader marked is blanked out.
        terms = [i["term"] for side in (a, b) for i in side[ad["id"]]["items"]]
        marked = {i["line"] for side in (a, b) for i in side[ad["id"]]["items"]}
        pattern = re.compile("|".join(rf"(?<![A-Za-z0-9]){re.escape(t)}(?![A-Za-z0-9])" for t in terms), re.I) if terms else None
        twin = ["" if number in marked or pattern and pattern.search(line) else line for number, line in enumerate(ad["lines"], 1)]
        n["twins"] += 1
        n["accepted"] += tool(ad, twin, reader)[1]
    share = lambda x, y: f"{n[x]}/{n[y]} = {100 * n[x] / max(1, n[y]):.0f}%"
    print(f"{name} {reader.split('/')[-1]}: usable refused {share('refused', 'usable')} | twins accepted {share('accepted', 'twins')} | must found {share('must_found', 'must')} | "
          f"extracted also marked {share('out_ok', 'out')} | priority same {share('same_ok', 'same')} | on a benefits or culture line {n['not_asked']} | readers agree on {share('both', 'either')}")
    if verbose:
        top = lambda d: ", ".join(f"{k} {v}" for k, v in sorted(d.items(), key=lambda x: -x[1])[:60])
        print("  missed:", top(misses), "\n  extra:", top(extra))


if __name__ == "__main__":
    score(sys.argv[1], sys.argv[2], "-v" in sys.argv)
