"""Measure the shipped ClaimWorker (ai_interviewer/llm/claim.py) on Test 2b + Test 2 cases.

Per model: pass A and pass B in one process (repeatability), then pass C after a worker restart.
Writes <out>/<model>--claimworker.jsonl (one row per case per pass) and summary.json.
T4:   python -m tests.claimworker.run_claimworker --cases C --out O --artifacts A --models m1,m2
Fake: python -m tests.claimworker.run_claimworker --cases C --out O --fake --models m1
"""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys
from time import monotonic


class _Source:
    def __init__(self, text):
        self.text = text


def run_pass(worker, cases, label):
    from ai_interviewer.interviewer import Request
    rows = []
    for case in cases:
        request = Request(1, "claim", case["question"], case["answer"], _Source("\n\n".join(case["excerpts"])))
        started = monotonic()
        proposal = worker.propose(request)
        rows.append({"id": case["id"], "pass": label, "relation": proposal.relation,
                     "span": list(proposal.span), "seconds": monotonic() - started})
    return rows


class Counting:
    def __init__(self, backend):
        self.backend, self.calls = backend, 0

    def complete(self, *args, **kwargs):
        self.calls += 1
        return self.backend.complete(*args, **kwargs)


def main():
    parser = ArgumentParser()
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path)
    parser.add_argument("--models", required=True)
    parser.add_argument("--fake", action="store_true")
    args = parser.parse_args()
    from ai_interviewer.llm.claim import ClaimWorker
    from ai_interviewer.llm.offline import install_offline_guard
    from ai_interviewer.llm.worker_process import WorkerProcess
    from tests.m1_model.run import _model_renderer

    args.out.mkdir(parents=True, exist_ok=True)
    install_offline_guard(args.out / "blocked-network.jsonl")
    cases = [json.loads(l) for l in args.cases.read_text(encoding="utf-8").splitlines() if l]
    manifest = {"files": []} if args.fake else json.loads((args.artifacts / "ARTIFACTS.json").read_bytes())
    summary = {}
    for model in args.models.split(","):
        try:
            renderer = _model_renderer(args.artifacts, manifest, model, args.fake)
            rows, calls, loads = [], 0, []
            for labels in (("A", "B"), ("C",)):
                with WorkerProcess(None if args.fake else model, None if args.fake else args.artifacts,
                                   audit_log=args.out / "blocked-network.jsonl") as process:
                    loads.append(str(process.load()))
                    backend = Counting(process)
                    worker = ClaimWorker(backend, renderer)
                    for label in labels:
                        rows += run_pass(worker, cases, label)
                    calls += backend.calls
            with (args.out / f"{model}--claimworker.jsonl").open("w", encoding="utf-8") as stream:
                for row in rows:
                    stream.write(json.dumps(row) + "\n")
            summary[model] = {"rows": len(rows), "model_calls": calls, "loads": loads}
            print(model, json.dumps(summary[model])[:400], flush=True)
        except Exception as error:
            summary[model] = {"error": f"{type(error).__name__}: {error}"}
            print(model, "failed:", error, flush=True)
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return 0 if all("error" not in v for v in summary.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
