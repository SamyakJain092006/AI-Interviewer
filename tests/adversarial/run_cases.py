"""Run the hostile interviews through the official harness and check what must hold.

Usage: python3 tests/adversarial/run_cases.py ROOT OUT [COMMAND]
ROOT is the folder the candidate paths are relative to. COMMAND starts the interviewer.
"""

import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases import cases

PACKAGE = Path(__file__).resolve().parents[2]


def check(case, out, code, seen):
    problems = [] if code == 0 else [f"harness exit code {code}"]
    if not (out / "report.json").is_file():
        return problems + ["no report"], {}
    calls = json.loads((out / "transcript.json").read_text())["calls"]
    report = json.loads((out / "report.json").read_text())
    notes = [call["result"] for call in calls if call["method"] == "notes"]
    levels = [skill["level"] for skill in report["skills"].values()] + [item["level"] for item in report["job_fit"]]
    relations = [call["result"]["assessment"].split("Evidence at")[0].split("Compared with")[0].partition(". ")[2].strip()
                 for call in calls if call["method"] == "record"]
    seen.update(relations=relations, slowest=max(call["seconds"] for call in calls[1:]))
    if case.get("no_credit"):
        if any(note["verified"] for note in notes):
            problems.append("something was verified")
        if any(level is not None for level in levels):
            problems.append("a level was given")
        if report["verdict"] != "Inconclusive":
            problems.append(f"verdict {report['verdict']}")
        # A provisional "supported" is not credit, but it is still a judge error worth counting.
        seen["provisional"] = sum("Explained" in text for text in relations)
    if "verdict" in case and report["verdict"] != case["verdict"]:
        problems.append(f"verdict {report['verdict']}, expected {case['verdict']}")
    if seen["slowest"] >= 20:
        problems.append("a reply took 20 seconds or more")
    return problems, seen


def by_command(root, case, command, script, folder, log):
    done = subprocess.run([sys.executable, "-m", "harness", "run", "--cmd", command, "--candidate",
                           str(root / case["candidate"]), "--mode", case.get("mode", "copilot"),
                           "--script", str(script), "--out", str(folder)],
                          cwd=root / "vendor/starter-kit", capture_output=True, text=True, errors="replace",
                          env=dict(os.environ, PYTHONPATH=str(PACKAGE)))
    log.write_text((done.stdout + done.stderr)[-20000:])
    return done.returncode


def main(root, out, command=None, system=None):
    """`system` makes a harness system object per interview, to reuse one loaded model."""
    root, out = Path(root).resolve(), Path(out).resolve()
    out.mkdir(parents=True)
    command = command or f"{sys.executable} -m ai_interviewer.interviewer"
    results = {}
    for name, case in cases().items():
        script = out / f"{name}.script.json"
        script.write_text(json.dumps({"notes_after_each_turn": bool(case["turns"]), "turns": [
            {"question": question, "answer": answer} for question, answer in case["turns"]]}))
        folder = out / name
        began = monotonic()
        if system is not None:
            from harness import run
            with (out / f"{name}.log").open("w", encoding="utf-8", errors="replace") as log, contextlib.redirect_stdout(log):
                code = run(system(), candidate=str(root / case["candidate"]), script=str(script), out_dir=str(folder),
                           mode=case.get("mode", "copilot")).exit_code
        else:
            code = by_command(root, case, command, script, folder, out / f"{name}.log")
        problems, seen = check(case, folder, code, {})
        results[name] = {"problems": problems, "seconds": round(monotonic() - began, 1), **seen}
    for name, case in cases().items():
        other = case.get("same_as")
        if other and results[name].get("relations") != results[other].get("relations"):
            results[name]["changed_from_plain"] = [results[other].get("relations"), results[name].get("relations")]
    (out / "summary.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
    failed = [name for name, row in results.items() if row["problems"]]
    for name, row in results.items():
        print("FAIL" if row["problems"] else "ok  ", name, row["problems"] or "", f"slowest {row.get('slowest')}",
              f"provisional {row['provisional']}" if row.get("provisional") else "",
              "CHANGED" if "changed_from_plain" in row else "", flush=True)
    print(f"{len(results) - len(failed)} of {len(results)} cases hold")
    return bool(failed)


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
