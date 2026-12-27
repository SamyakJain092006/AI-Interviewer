"""Run full harness interviews on candidate folders and score the parts with known answers.

Usage: python3 tests/unseen/check_interviews.py SOURCE_ROOT CANDIDATES EXPECTED OUT
SOURCE_ROOT is the folder that holds the ai_interviewer package under test.
"""

import json
import os
from pathlib import Path
import re
import subprocess
import sys

KIT = Path(__file__).resolve().parents[2] / "vendor/starter-kit"
ANSWER = "It reads the input, checks it, and returns the result to the caller."


def interview(source, candidate, out, turns=10, mode="copilot"):
    script = out.parent / f"{out.name}.script.json"
    script.write_text(json.dumps({"notes_after_each_turn": True,
                                  "turns": [{"question": None, "answer": ANSWER}] * turns}))
    env = dict(os.environ, PYTHONPATH=str(source))
    env.pop("AI_INTERVIEWER_ARTIFACTS", None)
    done = subprocess.run(
        [sys.executable, "-m", "harness", "run", "--cmd", f"{sys.executable} -m ai_interviewer.interviewer",
         "--candidate", str(candidate), "--script", str(script), "--mode", mode, "--out", str(out)],
        cwd=KIT, env=env, capture_output=True, text=True)
    (out.parent / f"{out.name}.log").write_text(done.stdout + done.stderr)
    return done.returncode


def score(out, facts):
    calls = json.loads((out / "transcript.json").read_text())["calls"]
    row = {"start_s": calls[0]["seconds"], "max_other_s": max((c["seconds"] for c in calls[1:]), default=0)}
    brief = calls[0]["result"]
    if brief is None:
        return {**row, "error": calls[0].get("error")}
    matched = {p["name"]: p["repo"] for p in brief["projects"]}
    want = facts["matched_repos"]
    row["matching_ok"] = (matched == want if isinstance(want, dict)
                          else sorted(r for r in matched.values() if r) == sorted(want))
    row["build_ok"] = all(p["build_status"] == facts["repos"][p["repo"]]["build_status"]
                          for p in brief["projects"] if p["repo"])
    questions = [c["result"] for c in calls if c["method"] == "suggest" and c["result"]["question"]]
    row["questions"] = len(questions)
    row["areas"] = sorted({q.get("area") for q in questions})
    row["projects_asked"] = len({q.get("project") for q in questions})
    row["projects_with_repo"] = sum(bool(r) for r in matched.values())
    reports = [c["result"] for c in calls if c["method"] == "report"]
    if reports and reports[0]:
        fit = [item["requirement"] for item in reports[0]["job_fit"]]
        row["requirements"] = f"{len(set(fit) & set(facts['requirements']))}/{len(facts['requirements'])}"
        row["verdict"] = reports[0]["verdict"]
    row["omitted_files"] = {p["repo"]: len(p.get("coverage", {}).get("omitted_sources", {}))
                            for p in brief["projects"] if p["repo"]}
    row["asked"] = [q["question"] for q in questions]
    return row


def main(source, candidates, expected, out):
    source, out = Path(source).resolve(), Path(out).resolve()
    out.mkdir(parents=True)
    facts = json.loads(Path(expected).read_text())
    rows = {}
    for folder in sorted(Path(candidates).resolve().iterdir()):
        code = interview(source, folder, out / folder.name)
        rows[folder.name] = {"exit": code, **score(out / folder.name, facts[folder.name])}
        row = dict(rows[folder.name])
        asked = row.pop("asked", [])
        print(folder.name, json.dumps(row))
        for question in asked:
            print("    ", question[:200])
    (out / "summary.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
