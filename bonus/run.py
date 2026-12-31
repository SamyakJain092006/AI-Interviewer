"""Find and verify candidates for a job description, and write a local report."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .directory import parse_record, repository_name, timestamp
from .job import parse_job, wide
from .profiles import available, least, profiles, well_kept
from .transport import GitHub, Incomplete, NotFound, Transport
from .verify import PARTIAL, public, verify_repository

_POLICY = "https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies"


def _now():
    return datetime.now(timezone.utc)


def _record(api, path, number, now):
    try:
        issue = api.object(f"{path}/{number}")
    except NotFound:
        return None
    record = parse_record(issue, now())
    return record if record is not None and record.number == number else None


def _inspect(api, record, requirements, **rules):
    user = api.object(f"/user/{record.account}")
    if (type(user.get("id")) is not int or user["id"] != record.account or user.get("type") != "User"
            or str(user.get("login", "")).casefold() != record.login.casefold()):
        return None
    try:
        created = timestamp(user.get("created_at"))
    except ValueError:
        raise Incomplete("invalid_account_date") from None
    wanted = tuple(dict.fromkeys(term for item in requirements if item["kind"] == "code"
                                 for term in item["technologies"] if term not in item["excluded"]))
    evidence = {}
    eligible = False
    uncertain = False
    notes = set()
    for repo in record.repositories:
        options, disputed, allowed, observations = verify_repository(api, record, repo, wanted, created, **rules)
        for term, option in options.items():
            if term not in evidence or option[0] > evidence[term][0]:
                evidence[term] = option
        eligible |= allowed
        uncertain |= disputed
        notes.update(observations)
    if not eligible:
        return None
    results = []
    for requirement in requirements:
        options = [evidence[term] for term in requirement["technologies"] if term in evidence]
        if requirement["kind"] == "manual_review":
            results.append(dict(requirement, status="manual_review"))
        elif options and max(options, key=lambda pair: pair[0])[1]["attribution"] == "one_very_large_commit":
            results.append(dict(requirement, status="ask_about_it", evidence=[max(options, key=lambda pair: pair[0])[1]]))
        elif options:
            results.append(dict(requirement, status="supported", evidence=[max(options, key=lambda pair: pair[0])[1]]))
        else:
            results.append(dict(requirement, status="not_fully_checked" if PARTIAL in notes else "missing"))
    code = [item for item in results if item["kind"] == "code"]
    # An ad that marks nothing as a must-have is taken at its word: what the work uses counts, then the rest.
    must = next(filter(None, ([item for item in code if item["priority"] == priority] for priority in ("must", "unspecified", "good"))), [])
    shown = sum(item["status"] == "supported" for item in must)
    state = ("verified_for_review" if shown and shown == len(must) else "partly_shown" if 2 * shown >= len(must) and shown
             else "check_incomplete" if PARTIAL in notes else "attribution_uncertain" if uncertain else "missing_evidence")
    until = getattr(record, "valid_until", None)
    return {"account": record.login, "account_id": record.account, **({"valid_until": until.isoformat()} if until else {}),
            "state": state, "must_haves_shown": f"{shown} of {len(must)}", "requirements": results, "notes": sorted(notes)}


def _best_first(rows):
    """By the share of must-haves shown, then by the other requirements shown. Never by popularity."""
    def order(row):
        items = [item for item in row.get("requirements", ()) if item["kind"] == "code"]
        shown = lambda kind: sum(item["status"] == "supported" for item in items if (item["priority"] == "must") is kind)
        return row["state"] != "verified_for_review", -shown(True), -shown(False)
    return sorted(rows, key=order)


def evaluate(job, directory, transport, *, now=_now):
    """Evaluate a job through one bounded GitHub session."""
    report = dict(parse_job(job, wide), sources=[{"policy": _POLICY, "read_date": "2026-12-28"}],
                  search_status="skipped", results=[], ineligible=0, api_calls=0)
    if report["jd_status"] == "refused":
        return report
    api = GitHub(transport)
    report["search_status"] = "complete"
    failure = None
    try:
        if not repository_name(directory):
            raise Incomplete("invalid_directory")
        base = f"/repos/{directory}"
        if not public(api.object(base), directory):
            raise Incomplete("directory_not_public")
        path = f"{base}/issues"
        issues = list(api.pages(path, state="open", labels="opt-in", sort="created", direction="asc"))
        numbers = sorted({item["number"] for item in issues if "pull_request" not in item
                          and type(item.get("number")) is int and item["number"] > 0})
        if len(numbers) > 5:
            failure = "record_limit"
        pending = []
        for number in numbers[:5]:
            try:
                record = _record(api, path, number, now)
                row = _inspect(api, record, report["requirements"]) if record else None
            except Incomplete as error:
                failure = str(error)
                report["results"].append({"state": "check_incomplete", "reason": failure})
                if failure in {"api_call_limit", "rate_limit", "timeout"}:
                    break
                continue
            if row is None:
                report["ineligible"] += 1
            else:
                pending.append((record, row))
        if failure in {"api_call_limit", "rate_limit", "timeout"}:
            pending.clear()
        for record, row in pending:
            try:
                current = _record(api, path, record.number, now)
            except Incomplete as error:
                failure = str(error)
                report["results"].append({"state": "check_incomplete", "reason": failure})
                if failure in {"api_call_limit", "rate_limit", "timeout"}:
                    break
                continue
            if current != record:
                report["ineligible"] += 1
            else:
                report["results"].append(row)
    except Incomplete as error:
        failure = str(error)
    if failure:
        report.update(search_status="check_incomplete", search_reason=failure)
    report["api_calls"] = api.calls
    return report


NOTICE = ("Accounts whose public setting \"Available for hire\" was on when it was read. The setting is not consent to this tool. "
          "Nobody was contacted. A person decides whether to write to anybody.")


def evaluate_profiles(job, transport, *, now=_now):
    """The same check for public accounts that are open to work. Requirements are the only thing that decides."""
    report = dict(parse_job(job, wide), sources=[{"policy": _POLICY, "read_date": "2026-12-28"}], notice=NOTICE,
                  search_status="skipped", results=[], ineligible=0, api_calls=0)
    if report["jd_status"] == "refused":
        return report
    api = GitHub(transport)
    report["search_status"] = "complete"
    failure = None
    try:
        report["funnel"] = {}
        for profile in profiles(api, report["requirements"], now().date(), report["funnel"]):
            try:
                row = _inspect(api, profile, report["requirements"], accept=well_kept, least=least)
                still = row is not None and available(api, profile.account, profile.login)
            except Incomplete as error:
                failure = str(error)
                report["results"].append({"state": "check_incomplete", "reason": failure})
                if failure in {"api_call_limit", "rate_limit", "timeout"}:
                    break
                continue
            if still:
                report["results"].append(dict(row, available_for_hire_read=now().isoformat(timespec="seconds")))
            else:
                report["ineligible"] += 1
    except Incomplete as error:
        failure = str(error)
    if failure:
        report.update(search_status="check_incomplete", search_reason=failure)
    report["results"] = _best_first(report["results"])
    report["api_calls"] = api.calls
    return report


def main(argv=None, *, transport=None, now=_now):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--directory", metavar="OWNER/REPO", help="people who agreed to be listed in this repository")
    source.add_argument("--public", action="store_true", help='public accounts with "Available for hire" switched on; needs a token')
    parser.add_argument("--show-names", action="store_true", help="print account names of public accounts on the screen")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        with args.job.open("rb") as source:
            job = source.read(32 * 1024 + 1)
        if len(job) > 32 * 1024:
            raise ValueError("job size")
        report = (evaluate_profiles(job.decode("utf-8"), transport or Transport(), now=now) if args.public
                  else evaluate(job.decode("utf-8"), args.directory, transport or Transport(), now=now))
        args.out.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile("w", encoding="utf-8", dir=args.out, delete=False) as output:
            temporary = Path(output.name)
            try:
                json.dump(report, output, indent=2, ensure_ascii=True)
                output.write("\n")
                output.close()
                temporary.replace(args.out / "result.json")
            finally:
                temporary.unlink(missing_ok=True)
    except (OSError, ValueError):
        print("Could not read the job or write result.json.")
        return 2
    print(f"Job {report['jd_status']}  Search {report['search_status']}  Calls {report['api_calls']}")
    if report["jd_status"] == "refused":
        print(report["reason"])
        print(report["follow_up"])
    elif report["results"] or report["ineligible"]:
        if args.public:
            print(report["notice"])
        print(f"{'Account':<39} State")
        for number, row in enumerate(report["results"], 1):
            name = f"candidate {number}" if args.public and not args.show_names else row.get("account", "")
            print(f"{name:<39} {row['state']:<22} {row.get('must_haves_shown', '')}")
        if report["ineligible"]:
            print(f"{report['ineligible']:<39} ineligible")
    return int(report["search_status"] == "check_incomplete")


if __name__ == "__main__":
    raise SystemExit(main())
