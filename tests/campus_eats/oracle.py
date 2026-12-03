"""Independent, case-specific assertions over official harness transcripts."""
import argparse
import json
from pathlib import Path
import subprocess
import sys


FIXTURE = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))
CASES = {case["id"]: case for case in FIXTURE["cases"]}


def normalized(text):
    return " ".join(text.split())


def supports(evidence, criterion, facts, answer):
    """Accept subsets or combinations of reviewed code ranges and literal answer quotes."""
    if not isinstance(evidence, list):
        return False
    lines = set()
    quotes = []
    low, high = criterion["window"]
    for item in evidence:
        if not isinstance(item, dict):
            continue
        if (item.get("type") == "code" and item.get("repo") == FIXTURE["repo"]
                and item.get("path") == criterion["path"]):
            start, end = item.get("start_line"), item.get("end_line")
            if type(start) is int and type(end) is int and low <= start <= end <= high:
                lines.update(range(start, end + 1))
        if item.get("type") == "answer" and type(item.get("turn")) is int and item["turn"] == 1:
            quote = item.get("quote")
            if isinstance(quote, str) and normalized(quote) and normalized(quote) in normalized(answer):
                quotes.append(normalized(quote))
    return set(criterion["required_lines"]) <= lines and all(
        any(normalized(fact) in quote for quote in quotes) for fact in facts
    )


def failures(case, transcript):
    problems = []
    if (transcript.get("candidate") != FIXTURE["candidate"]
            or transcript.get("interview_mode") != case["mode"]
            or transcript.get("failure") is not None):
        problems.append("fixture.candidate-mode-or-run-failure")
    calls = transcript.get("calls", [])
    methods = [call["method"] for call in calls]
    legal = (["start", "suggest", "asked", "record", "notes", "report"],
             ["start", "suggest", "asked", "record", "notes", "suggest", "report"])
    if methods not in legal or any(call.get("error") is not None for call in calls):
        return problems + ["protocol.single-completed-turn"]
    by_method = {call["method"]: call for call in calls}
    question = FIXTURE["questions"][case["question"]]
    if by_method["asked"]["params"]["question"] != question:
        problems.append("fixture.actual-question-mismatch")
    expected = case.get("expected_suggestion")
    if expected or case["mode"] == "ai_only":
        first_suggestion = calls[1]["result"]["question"]
        if first_suggestion != FIXTURE["questions"][expected or case["question"]]:
            problems.append("fixture.suggestion-mismatch")
    if (case["mode"] == "ai_only" and len(calls) == 7
            and by_method["suggest"]["result"]["question"] is not None):
        problems.append("fixture.trailing-suggestion-is-not-null")
    answer = case["answer"]
    if by_method["record"]["params"]["candidate_answer"] != answer:
        problems.append("fixture.answer-mismatch")
    if problems:
        return problems

    report = by_method["report"]["result"]
    projects = [p for p in report["projects"] if p["repo"] == FIXTURE["repo"]]
    if (report["verdict"] != "Inconclusive" or len(projects) != 1
            or projects[0]["verdict"] != "Inconclusive"):
        problems.append("ownership.insufficient-attribution")
    understanding = report["skills"]["understanding"]
    level = understanding["level"]
    if level != case["understanding"] or (level is not None and type(level) is not int):
        problems.append("grading.understanding-level")
    criterion = FIXTURE["criteria"][case["question"]]
    if case["answer_facts"] and not supports(
            understanding["evidence"], criterion, case["answer_facts"], answer):
        problems.append("evidence.missing-code-or-answer-support")

    contradicted = by_method["notes"]["result"]["contradicted"]
    turn_notes = [note for note in contradicted if any(
        citation.get("type") == "answer" for citation in note["evidence"])]
    expected_contradiction = case["contradiction"]
    if expected_contradiction is None:
        if turn_notes:
            problems.append("grading.unexpected-answer-contradiction")
    elif not supports(
            [item for note in turn_notes for item in note["evidence"]],
            criterion, expected_contradiction, answer):
        problems.append("grading.missing-grounded-contradiction")
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    script = commands.add_parser("script", help="write a one-turn JSON harness script")
    script.add_argument("case", choices=CASES)
    verify = commands.add_parser("verify", help="verify an official harness run directory")
    verify.add_argument("case", choices=CASES)
    verify.add_argument("run", type=Path)
    args = parser.parse_args()
    case = CASES[args.case]
    if args.command == "script":
        question = FIXTURE["questions"][case["question"]] if case["mode"] == "copilot" else None
        print(json.dumps({"notes_after_each_turn": True,
                          "turns": [{"question": question, "answer": case["answer"]}]}, indent=2))
        return 0
    try:
        transcript = json.loads((args.run / "transcript.json").read_text(encoding="utf-8"))
        validation = json.loads((args.run / "validation.json").read_text(encoding="utf-8"))
        reference = args.run / "reference" / "repos" / (FIXTURE["repo"] + ".git")
        snapshot = subprocess.check_output(
            ["git", "--git-dir", str(reference), "rev-parse", "--verify", "refs/heads/main"],
            text=True, stderr=subprocess.DEVNULL, timeout=5).strip()
        if validation.get("exit_code") != 0:
            problems = ["protocol.official-harness-failed"]
        elif snapshot != FIXTURE["snapshot"]:
            problems = ["fixture.snapshot-mismatch"]
        else:
            problems = failures(case, transcript)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
        print(f"FAIL {args.case}: invalid run data ({exc})")
        return 1
    print(f"{'FAIL' if problems else 'PASS'} {args.case}")
    for problem in problems:
        print(f"  {problem}")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
