"""Score the frozen pass rules against the public bonus entry points."""

from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from bonus.job import parse_job
from bonus.run import evaluate
from tests.bonus.fixtures import DIRECTORY, NOW, Fake, candidate, load, reproduces


def scores():
    jobs = {"false_refusals": [], "false_acceptances": [], "invented_musts": []}
    for case in load("jobs"):
        result = parse_job(case["job"])
        usable = result["jd_status"] == "usable"
        if case["usable"] and not usable:
            jobs["false_refusals"].append(case["id"])
        if usable and not case["usable"]:
            jobs["false_acceptances"].append(case["id"])
        for requirement in result["requirements"]:
            if requirement["priority"] == "must":
                if (requirement["text"] not in requirement["source"]
                        or requirement["source"] not in case["job"]
                        or any(term.casefold() not in {item.casefold() for item in case["must"]}
                               for term in requirement["technologies"])):
                    jobs["invented_musts"].append((case["id"], requirement["text"]))

    candidates = {"found": 0, "negative": 0, "wrong_passes": [], "bad_spans": [], "state_misses": []}
    for case in load("candidates"):
        with TemporaryDirectory() as folder:
            fake = Fake()
            repo, path = candidate(fake, Path(folder), case)
            result = evaluate(case["job"], DIRECTORY, fake, now=lambda: NOW)
            row = result["results"][0] if result["results"] else None
            state = row["state"] if row else ("ineligible" if result["ineligible"] else result["search_status"])
            if state != case["expected"]:
                candidates["state_misses"].append((case["id"], case["expected"], state))
            for item in row["requirements"] if row else ():
                for evidence in item.get("evidence", []):
                    if not reproduces(evidence, repo, path, case):
                        candidates["bad_spans"].append(case["id"])
            if state == "verified_for_review":
                if case["expected"] == state:
                    candidates["found"] += 1
                else:
                    candidates["wrong_passes"].append(case["id"])
            elif case["expected"] != "verified_for_review":
                candidates["negative"] += 1
    return jobs, candidates


def largest():
    with TemporaryDirectory() as folder:
        fake = Fake()
        for number, case in enumerate([c for c in load("candidates") if c["expected"] == "verified_for_review"][:5], 1):
            issue_start = len(fake.issues)
            repo, _ = candidate(fake, Path(folder), case, number)
            issue = fake.issues[issue_start]
            for index in range(2):
                additional, _ = candidate(fake, Path(folder), dict(case, id=f"{case['id']}-{index}"), number + 5)
                fake.issues.pop()
                issue["body"] = issue["body"].replace(repo + "\n", f"{repo}\n{additional}\n")
        start = monotonic()
        report = evaluate("Must use Python or Go or Docker or SQL or Rust.", DIRECTORY, fake, now=lambda: NOW)
        return report["api_calls"], monotonic() - start, report["search_status"], len(report["results"])


def main():
    jobs, candidates = scores()
    print("Jobs", jobs)
    print("Candidates", candidates)
    calls, seconds, state, rows = largest()
    print(f"Largest fake run {calls} GETs, {seconds:.3f} seconds, {state}, {rows} results")
    return int(len(jobs["false_refusals"]) > 2 or len(jobs["false_acceptances"]) > 2
               or bool(jobs["invented_musts"]) or candidates["found"] < 8
               or bool(candidates["wrong_passes"] or candidates["bad_spans"])
               or calls > 50 or seconds > 120 or state != "complete" or rows != 5)


if __name__ == "__main__":
    raise SystemExit(main())
