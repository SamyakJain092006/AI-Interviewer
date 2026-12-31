"""Test C: what a plain GitHub search hands over, and what is left after verification. Prints totals only.

usage: BONUS_GITHUB_TOKEN=... python3 -m tests.bonus.real.compare_search JOBS.json OUT.json COUNT
JOBS: job ads with id and lines. The first COUNT usable ones with a programming language are used.
"""

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from time import monotonic

from bonus.job import parse_job, wide
from bonus.profiles import OWN_COMMITS, OWN_SHARE, Profile, _quoted, least, queries
from bonus.run import _inspect, evaluate_profiles
from bonus.signals import language
from bonus.transport import GitHub, Incomplete, Transport

LEADS = 10
_PLAIN = """query($q: String!) { search(type: REPOSITORY, query: $q, first: 50) { nodes { ... on Repository {
nameWithOwner isFork owner { __typename ... on User { id databaseId login isHireable } } } } } }"""


def plain(requirements):
    """What somebody would type: the first language and the first other technology, best match first."""
    text = queries(requirements, datetime.now(timezone.utc).date())[0]
    text = " ".join(part for part in text.split(" ") if not part.startswith(("stars:", "size:", "pushed:")))
    api, leads = GitHub(Transport()), {}
    for node in filter(None, api.graph(_PLAIN, q=text)["search"]["nodes"]):
        owner = node.get("owner") or {}
        if owner.get("__typename") == "User":
            leads.setdefault(owner["databaseId"], (owner, node["nameWithOwner"]))
    rows = []
    for account, (owner, repo) in list(leads.items())[:LEADS]:
        api = GitHub(Transport())
        name = repo.split("/")
        target = api.graph(f'query {{ repository(owner: {_quoted(name[0])}, name: {_quoted(name[1])}) {{ defaultBranchRef {{ target {{ ... on Commit {{ all: history {{ totalCount }} '
                           f'own: history(author: {{ id: {_quoted(owner["id"])} }}) {{ totalCount }} }} }} }} }} }}')["repository"]["defaultBranchRef"]["target"]
        own = target["own"]["totalCount"] >= OWN_COMMITS and target["own"]["totalCount"] >= OWN_SHARE * target["all"]["totalCount"]
        try:
            row = _inspect(api, Profile(account, owner["login"], (repo,)), requirements, least=least)
            state = row["state"] if row else "ineligible"
        except Incomplete as error:
            state = f"not read: {error}"
        rows.append({"open": owner["isHireable"] is True, "own": own, "state": state})
    return rows


def main(jobs, out, count):
    results = []
    for job in json.loads(Path(jobs).read_text()):
        text = "\n".join(job["lines"])
        found = parse_job(text, wide)
        if found["jd_status"] != "usable" or not any(language(term) for item in found["requirements"] for term in item["technologies"]):
            continue
        began = monotonic()
        report = evaluate_profiles(text, Transport())
        seconds = round(monotonic() - began, 1)
        ours = Counter(row["state"] for row in report["results"])
        shown = [row.get("must_haves_shown") for row in report["results"]]
        leads = plain(found["requirements"])
        results.append({"id": job["id"], "funnel": report.get("funnel"), "ours": ours, "must_haves_shown": shown, "ineligible": report["ineligible"], "calls": report["api_calls"],
                        "seconds": seconds, "status": report["search_status"], "reason": report.get("search_reason"), "plain": leads})
        Path(out).write_text(json.dumps(results, indent=1) + "\n")
        print(job["id"], report["funnel"], dict(ours), shown, report["search_status"], report.get("search_reason"), report["api_calls"], "calls", seconds, "s | plain:", len(leads), "leads,",
              sum(lead["open"] for lead in leads), "open to work,", sum(lead["own"] for lead in leads), "own work,", dict(Counter(lead["state"] for lead in leads)), flush=True)
        if len(results) == int(count):
            break


if __name__ == "__main__":
    main(*sys.argv[1:])
