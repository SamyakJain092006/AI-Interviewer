"""Interview simulated candidates through the harness's interactive route and record every outcome.

Usage: python3 run_interviews.py KIT BANK.json CANDIDATES OUT [PYTHON] [ARM] [JOB_DESCRIPTION]
The simulated candidate types at the harness prompts, so follow-ups adapt to the system's own
judgements as they do in a live interview. Labels in the bank never reach the system.
"""

import builtins
import contextlib
import io
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared import Interview, Server

VAGUE = ("It handles that part of the project. It takes the input, processes it properly and gives the correct output, "
         "and it also covers the edge cases.")
# Questions about résumé claims are recorded and never scored, so one honest or evasive account per persona is enough.
ACCOUNTS = {"right": "What is in the repository is what I built. The rest was a plan, or came from the people named there.",
            "mixed": "i built it myself, only the parts from the names there are not mine",
            "partial": "I worked on that together with others.", "wrong": "I built all of it alone, exactly as the résumé says."}
PERSONAS = "right partial wrong vague own-right own-wrong"


def interview(server, harness_run, candidate, bank, persona, out, job=None):
    """Return the turns and the report of one simulated interview."""
    system = Interview(server)
    own = list(bank.get("own", [])) if persona.startswith("own-") else None
    kind = persona.removeprefix("own-")
    answers = {" ".join(row["question"].split()): row for row in [*bank["answers"], *bank.get("own", [])]}
    asked, missing = [], []

    def typed(prompt=""):
        if prompt.startswith("Candidate's answer"):
            question = " ".join(system.question.split()).partition(" What I am looking for: ")[0]
            row = answers.get(question)
            if row is None and question.startswith("Your résumé") or " names " in question or question.startswith(("Which part of ", "How did your team ")):
                asked.append((question, None))
                return ACCOUNTS.get(kind, VAGUE)
            asked.append((question, row and row.get("id")))
            if kind == "vague" or row is None:
                if row is None:
                    missing.append(question)
                return VAGUE
            return " ".join(row[kind].split())
        if own is not None:
            return own.pop(0)["question"] if own else "/end"
        return "" if prompt.startswith("Enter = ask it") else "/end"

    original, screen = builtins.input, io.StringIO()
    builtins.input = typed
    try:
        with contextlib.redirect_stdout(screen):
            result = harness_run(system, candidate=str(candidate), out_dir=str(out), mode="copilot", job_description=job)
    finally:
        builtins.input = original
        out.mkdir(parents=True, exist_ok=True)
        (out / "screen.log").write_text(screen.getvalue(), encoding="utf-8", errors="replace")
    if not asked:
        raise RuntimeError("the simulated candidate was never asked: the start failed or HARNESS_SCRIPT is set")
    report = json.loads((out / "report.json").read_text())
    latency = json.loads((out / "latency.json").read_text())
    turns = [{"question": question, "id": row, "kind": kind if question not in missing else "vague", **turn}
             for (question, row), turn in zip(asked, system.turns)]
    return {"exit": result.exit_code, "problems": result.problems, "verdict": report["verdict"],
            "levels": {name: skill["level"] for name, skill in report["skills"].items()},
            "projects": {item["name"]: item["verdict"] for item in report["projects"]},
            "job_fit": sum(item["level"] is not None for item in report["job_fit"]), "requirements": len(report["job_fit"]),
            "missing": missing, "turns": turns, "summary": report["summary"],
            "slowest_reply": max(entry["max_seconds"] for name, entry in latency["methods"].items() if name != "start"),
            "start_seconds": latency["start_seconds"]}


def main(kit, bank, candidates, out, python=sys.executable, arm="hybrid", job=None):
    sys.path.insert(0, str(kit))
    from harness import run
    banks, out = json.loads(Path(bank).read_text()), Path(out).resolve()
    out.mkdir(parents=True)
    server = Server(python, dict(os.environ, AI_INTERVIEWER_JUDGE=arm))
    results = {}
    try:
        for name, rows in banks.items():
            for persona in os.environ.get("PERSONAS", PERSONAS).split():
                if not rows["own" if persona.startswith("own-") else "answers"]:
                    continue
                found = interview(server, run, Path(candidates) / name, rows, persona, out / f"{name}-{persona}", job)
                results[f"{name}/{persona}"] = found
                print(name, persona, "exit", found["exit"], found["verdict"], found["levels"], "fit", found["job_fit"],
                      "missing", len(found["missing"]), "slowest", found["slowest_reply"], flush=True)
    finally:
        server.close()
        (out / "interviews.json").write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n")
    return results


if __name__ == "__main__":
    main(*sys.argv[1:])
