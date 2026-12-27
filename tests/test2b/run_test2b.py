"""Run Test 2b cases through settings variants, reusing the M1 benchmark call path unchanged.

T4:   python -m tests.test2b.run_test2b --cases cases.jsonl --out OUT --artifacts ART --models a,b
Fake: python -m tests.test2b.run_test2b --cases cases.jsonl --out OUT --fake --models a,b
"""
from argparse import ArgumentParser
from dataclasses import asdict
import json
from pathlib import Path
import sys
from time import monotonic

from ai_interviewer.llm.config import known_models
from ai_interviewer.llm.offline import install_offline_guard
from ai_interviewer.llm.schemas import output_schema
from ai_interviewer.llm.worker_process import WorkerProcess
from tests.m1_model.run import FOLLOW_UPS, _model_call, _model_renderer


def run_model(model, cases, args, manifest):
    renderer = _model_renderer(args.artifacts, manifest, model, args.fake)
    schema = output_schema("C", tuple(FOLLOW_UPS))
    rows, loads = [], {}
    with WorkerProcess(None if args.fake else model, None if args.fake else args.artifacts,
                       audit_log=args.out / "blocked-network.jsonl") as worker:
        state = {**asdict(worker.load()), "first": True}
        loads["cold"] = {k: v for k, v in state.items() if k != "first"}
        for case in cases:
            if state.get("error"):
                row = {"id": case["id"], "error": "load_failed", "error_detail": state.get("error_detail")}
            else:
                row = _model_call(worker, renderer, schema, "C", case, state["first"], "repeat-1", True)
            state["first"] = False
            row["model"] = model
            rows.append(row)
            if not state.get("error") and worker.pid is None:
                recovery = asdict(worker.load())
                loads[f"recovery-{len(loads)}"] = recovery
                state.update(recovery, first=True)
    return rows, loads


def main():
    parser = ArgumentParser()
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path)
    parser.add_argument("--models", required=True)
    parser.add_argument("--fake", action="store_true")
    args = parser.parse_args()
    models = args.models.split(",")
    if any(m not in known_models() for m in models):
        parser.error("unknown model")
    args.out.mkdir(parents=True, exist_ok=True)
    install_offline_guard(args.out / "blocked-network.jsonl")
    cases = [json.loads(line) for line in args.cases.read_text(encoding="utf-8").splitlines() if line]
    manifest = {"files": []} if args.fake else json.loads((args.artifacts / "ARTIFACTS.json").read_bytes())
    summary = {}
    for model in models:
        started = monotonic()
        try:
            rows, loads = run_model(model, cases, args, manifest)
        except Exception as error:  # one arm must not stop the others
            summary[model] = {"error": f"{type(error).__name__}: {error}"}
            print(model, "failed:", error, flush=True)
            continue
        with (args.out / f"{model}.jsonl").open("w", encoding="utf-8") as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
        summary[model] = {"calls": len(rows), "errors": sum(bool(r.get("error")) for r in rows),
                          "schema_valid": sum(bool(r.get("schema_valid")) for r in rows),
                          "seconds": monotonic() - started, "loads": loads}
        print(model, json.dumps({k: v for k, v in summary[model].items() if k != "loads"}), flush=True)
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    return 0 if all("error" not in v for v in summary.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
