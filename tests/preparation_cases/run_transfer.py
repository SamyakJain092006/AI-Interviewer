"""Run the public Parcel Tracker cases through the official harness."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

from tests.run_cases import run


FIXTURE = json.loads(Path(__file__).with_name("development.json").read_text(encoding="utf-8"))


def _normalized(value):
    return " ".join(value.split())


def _evidence_matches(evidence, expected, turn, answer, *, answer_required=True):
    lines = {}
    quotes = []
    for item in evidence:
        if item["type"] == "code" and item["repo"] == FIXTURE["repo"]:
            lines.setdefault(item["path"], set()).update(range(item["start_line"], item["end_line"] + 1))
        if item["type"] == "answer" and item["turn"] == turn:
            quote = _normalized(item["quote"])
            if quote and quote in _normalized(answer):
                quotes.append(quote)

    def covers(span):
        return set(range(span["start_line"], span["end_line"] + 1)) <= lines.get(span["path"], set())

    return any(all(covers(FIXTURE["source_spans"][name]) for name in group)
               for group in expected["evidence_options"]) and (
        not answer_required or all(any(_normalized(excerpt) in quote for quote in quotes)
                                   for excerpt in expected["answer_quotes"])
    )


def failures(case, transcript):
    problems = []
    calls = transcript["calls"]
    if (transcript["candidate"] != FIXTURE["candidate"] or transcript["interview_mode"] != case["mode"]
            or transcript["failure"] is not None or any(call["error"] for call in calls)):
        return ["unexpected candidate, mode, or harness failure"]
    turns = case["turns"]
    expected_methods = ["start", *(["suggest", "asked", "record", "notes"] * len(turns)), "report"]
    if [call["method"] for call in calls] != expected_methods:
        return ["wrong number or order of completed turns"]
    questions = FIXTURE["questions"]
    supported = []
    for index, turn in enumerate(turns, 1):
        suggestion, asked, record, notes = calls[1 + 4 * (index - 1):1 + 4 * index]
        expected = turn["expected"]
        if suggestion["result"]["question"] != questions[turn["suggested"]]:
            problems.append(f"turn {index}: wrong suggestion")
        if (asked["params"]["question"] != questions[turn["asked"]]
                or record["params"]["candidate_answer"] != turn["answer"]):
            problems.append(f"turn {index}: wrong actual question or answer")
        feedback = record["result"]
        if feedback["follow_up"] != questions.get(expected["follow_up"]):
            problems.append(f"turn {index}: wrong follow-up")
        if not _evidence_matches(feedback["evidence"], expected, index, turn["answer"]):
            problems.append(f"turn {index}: feedback lacks relevant code or answer evidence")
        group = {"supported": "verified", "contradicted": "contradicted",
                 "incomplete": "unclear"}[expected["assessment"]]
        if not any(_evidence_matches(note["evidence"], expected, index, turn["answer"])
                   for note in notes["result"][group]):
            problems.append(f"turn {index}: expected finding missing from {group} notes")
        if expected["assessment"] == "supported":
            supported.append((expected, index, turn["answer"]))
    report = calls[-1]["result"]
    understanding = report["skills"]["understanding"]
    if (report["verdict"] != case["expected_verdict"] or report["skills"]["ownership"]["level"] is not None
            or any(p["verdict"] != "Inconclusive" for p in report["projects"])):
        problems.append("ownership is unresolved")
    if understanding["level"] != (2 if supported else None):
        problems.append("wrong understanding level")
    if supported and not any(_evidence_matches(understanding["evidence"], *item) for item in supported):
        problems.append("report lacks relevant code or answer evidence")
    return problems


def _verify_snapshot(run_dir):
    reference = run_dir / "reference" / "repos" / f'{FIXTURE["repo"]}.git'
    git = ["git", "--git-dir", str(reference)]
    pinned = subprocess.check_output([*git, "rev-parse", "refs/heads/main"], text=True).strip()
    if pinned != FIXTURE["snapshot"]:
        raise SystemExit(f"Unexpected Parcel Tracker snapshot {pinned}")
    for span in FIXTURE["source_spans"].values():
        source = subprocess.check_output([*git, "show", f'{pinned}:{span["path"]}']).decode("utf-8").split("\n")
        if span["anchor"] not in "\n".join(source[span["start_line"] - 1:span["end_line"]]):
            raise SystemExit(f"Invalid development evidence anchor {span}")


def _negative_control(case, transcript, run_dir, kit, output):
    control = FIXTURE["negative_controls"][0]
    if control["case"] != case["id"]:
        return
    changed = deepcopy(transcript)
    feedback = [call["result"] for call in changed["calls"] if call["method"] == "record"][control["turn"] - 1]
    feedback["evidence"] = [item for item in feedback["evidence"] if item["type"] != "code"]
    for name in control["replace_code_evidence_with"]:
        span = FIXTURE["source_spans"][name]
        feedback["evidence"].append({"type": "code", "repo": FIXTURE["repo"],
                                     **{key: span[key] for key in ("path", "start_line", "end_line")}})
    output.mkdir()
    shutil.copytree(run_dir / "reference", output / "reference")
    shutil.copyfile(run_dir / "latency.json", output / "latency.json")
    (output / "transcript.json").write_text(json.dumps(changed), encoding="utf-8")
    run([sys.executable, "-m", "harness", "check", "--run", str(output)], kit)
    expected = f'turn {control["turn"]}: feedback lacks relevant code or answer evidence'
    if failures(case, changed) != [expected]:
        raise SystemExit("The independent transfer verifier did not reject the unrelated citation as expected.")
    print("PASS unrelated citation control: official pointer check accepted it and transfer verifier rejected it")


def _stress_candidate(original, output):
    shutil.copytree(original, output)
    resume = output / "resume.txt"
    manifest = output / "candidate.json"
    candidate = json.loads(manifest.read_text(encoding="utf-8"))
    url = next(repo["url"] for repo in candidate["repos"] if repo["name"] == FIXTURE["repo"])
    resume.write_text(resume.read_text(encoding="utf-8").replace(
        url, url.replace("https://gitforge.example", "HTTPS://GITFORGE.example:443")), encoding="utf-8")
    build = next(result for result in candidate["build_results"] if result["repo"] == FIXTURE["repo"])
    build["run_exit_code"] = 1
    (output / build["run_output"]).write_text("Synthetic failed run for the preparation checkpoint.\n",
                                              encoding="utf-8")
    manifest.write_text(json.dumps(candidate), encoding="utf-8")
    bundle = output / "repos/roomsplit.bundle"
    repo = output.parent / "stress-roomsplit"
    run(["git", "clone", "-q", str(bundle), str(repo)], output.parent)
    (repo / "oversize.py").write_text("#" * (300 * 1024), encoding="utf-8")
    run(["git", "add", "oversize.py"], repo)
    run(["git", "-c", "user.name=Transfer fixture", "-c", "user.email=transfer@example.invalid",
         "commit", "-qm", "Add oversized fixture file"], repo)
    run(["git", "bundle", "create", str(bundle), "HEAD", "main"], repo)


def _stress_failures(brief):
    projects = {p["repo"]: p for p in brief["projects"]}
    parcel = projects.get(FIXTURE["repo"], {})
    other = projects.get("roomsplit", {})
    problems = []
    if parcel.get("build_status") != "success" or parcel.get("run_status") != "failure":
        problems.append("stressed case does not distinguish build success from run failure")
    if parcel.get("match_reason") != "normalized_url" or parcel.get("snapshot") != FIXTURE["snapshot"]:
        problems.append("stressed case lost the normalized match or pinned snapshot")
    if ("oversize.py" not in other.get("coverage", {}).get("omitted_sources", {})
            or not all(claim["status"] == "unverifiable" for claim in other.get("claims", []))):
        problems.append("stressed case lost coverage limits or promoted unsupported claims")
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    kit, out = args.kit.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    adapter = Path(__file__).resolve().parents[2] / "ai_interviewer" / "interviewer.py"
    candidate = kit / "candidates" / FIXTURE["candidate"]
    stress = out / "stress-candidate"
    _stress_candidate(candidate, stress)
    cases = [(case["id"], case, candidate) for case in FIXTURE["cases"]]
    cases.append(("parcel-stressed-preparation", FIXTURE["cases"][0], stress))
    for label, case, fixture in cases:
        script = out / f"{label}.json"
        script.write_text(json.dumps({"notes_after_each_turn": True, "turns": [
            {"question": FIXTURE["questions"][turn["asked"]] if case["mode"] == "copilot" else None,
             "answer": turn["answer"]} for turn in case["turns"]
        ]}), encoding="utf-8")
        replies = []
        for connection, options in (
            ("class", ["--class", f"{adapter}:Interviewer"]),
            ("jsonl", ["--cmd", shlex.join([sys.executable, str(adapter)])]),
        ):
            case_out = out / f"{label}-{connection}"
            log = run([sys.executable, "-m", "harness", "repro", *options, "--candidate", str(fixture),
                       "--mode", case["mode"], "--script", str(script), "--out", str(case_out)], kit)
            (out / f"{label}-{connection}.log").write_text(log, encoding="utf-8")
            for attempt in ("run1", "run2"):
                run_dir = case_out / attempt
                transcript = json.loads((run_dir / "transcript.json").read_text(encoding="utf-8"))
                _verify_snapshot(run_dir)
                problems = failures(case, transcript)
                if fixture == stress:
                    problems.extend(_stress_failures(transcript["calls"][0]["result"]))
                if problems:
                    raise SystemExit(f"{label} {connection} {attempt}: {', '.join(problems)}")
                replies.append([(call["method"], call["result"]) for call in transcript["calls"]])
                if fixture == candidate and connection == "class" and attempt == "run1":
                    _negative_control(case, transcript, run_dir, kit, out / "unrelated-citation-control")
        if any(reply != replies[0] for reply in replies[1:]):
            raise SystemExit(f"{label}: connection or replay output differs")
        print(f"PASS {label}: both connections, both runs, equal replies")


if __name__ == "__main__":
    main()
