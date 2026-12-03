"""Exercise the adapter through the official harness and independent verifier."""

import argparse
import json
from pathlib import Path
import shlex
import subprocess
import sys


def run(command, cwd):
    result = subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=False)
    if result.returncode:
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        raise SystemExit(result.returncode)
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    parser.add_argument("oracle", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    kit, oracle, out = (item.resolve() for item in (args.kit, args.oracle, args.out))
    out.mkdir(parents=True, exist_ok=False)
    adapter = Path(__file__).resolve().parents[1] / "ai_interviewer" / "interviewer.py"
    manifest = json.loads(oracle.with_name("cases.json").read_text(encoding="utf-8"))
    for case in manifest["cases"]:
        case_id = case["id"]
        script = out / (case_id + ".json")
        script.write_text(run([sys.executable, str(oracle), "script", case_id], kit), encoding="utf-8")
        harness = [sys.executable, "-m", "harness"]
        common = ["--candidate", "candidates/candidate_02", "--mode", case["mode"],
                  "--script", str(script)]
        for label, connection in (
            ("class", ["--class", f"{adapter}:Interviewer"]),
            ("jsonl", ["--cmd", shlex.join([sys.executable, str(adapter)])])
        ):
            case_out = out / f"{case_id}-{label}"
            log = run(harness + ["repro"] + connection + common + ["--out", str(case_out)], kit)
            (out / f"{case_id}-{label}.log").write_text(log, encoding="utf-8")
            for attempt in ("run1", "run2"):
                run([sys.executable, str(oracle), "verify", case_id, str(case_out / attempt)], kit)
        outputs = []
        for label in ("class", "jsonl"):
            path = out / f"{case_id}-{label}" / "run1" / "transcript.json"
            calls = json.loads(path.read_text(encoding="utf-8"))["calls"]
            outputs.append([(event["method"], event["result"]) for event in calls])
        if outputs[0] != outputs[1]:
            raise SystemExit(f"Connection outputs differ for {case_id}")
        print(f"PASS {case_id}: both connections, both runs, equal replies")


if __name__ == "__main__":
    main()
