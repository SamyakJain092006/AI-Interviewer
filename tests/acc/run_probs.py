"""Collect sentence verdict probabilities for one or more named splits per model load."""
from argparse import ArgumentParser
from dataclasses import asdict
import hashlib
import json
from math import ceil
from pathlib import Path
from time import monotonic

from ai_interviewer.llm.claim import (
    CLAIM_EXAMPLES, ClaimWorker, VERDICT_CHOICES, VERDICT_PREFIX, ranked_spans,
)
from ai_interviewer.llm.config import known_models
from ai_interviewer.llm.offline import install_offline_guard
from ai_interviewer.llm.worker_process import WorkerProcess
from tests.m1_model.metrics import ResourceMonitor
from tests.m1_model.run import _model_renderer

MAX = 5
ARMS = tuple((variant, few_shot) for variant in ("whole", "focus_strict")
             for few_shot in (False, True))
DEV = Path("runs/dev/cases.jsonl")
ACC2_SPLITS = {
    "cosqa-practice": Path("runs/cosqa/practice.jsonl"),
    "cosqa-test": Path("runs/cosqa/test.jsonl"),
    "sweqa-heldout": Path("runs/heldout/cases.jsonl"),
}
MODEL_FIELDS = ("id", "question", "answer", "excerpts")


def example_families(cases):
    ids = {example[0] for example in CLAIM_EXAMPLES}
    return {case["row_index"] for case in cases if case["id"] in ids}


def practice_sample(cases, limit):
    examples = example_families(cases)
    return [case for case in cases if case.get("row_index") not in examples][:limit]


def probe_cases(model, cases, claim, stream):
    seconds = []
    skipped = 0
    for case_index, case in enumerate(cases):
        evidence = "\n\n".join(case["excerpts"])
        spans = ranked_spans(case["answer"], evidence, MAX)
        calls = []
        for rank, (score, index, (start, end)) in enumerate(spans, 1):
            # Rotate execution order while keeping the on-disk order fixed.
            offset = (case_index + rank - 1) % len(ARMS)
            for variant, few_shot in ARMS[offset:] + ARMS[:offset]:
                started = monotonic()
                prompt = claim._prompt(case["question"], evidence, case["answer"][start:end], 1,
                                       variant=variant, few_shot=few_shot,
                                       assistant_prefix=VERDICT_PREFIX)
                row = {"variant": variant, "few_shot": few_shot, "rank": rank,
                       "sentence_index": index, "sentence_score": score}
                if prompt is None:
                    skipped += 1
                    row.update(p_yes=None, p_no=None, p_cannot=None,
                               seconds=monotonic() - started, skipped="prompt_limit")
                else:
                    probs = claim.backend.choice_probs(prompt, VERDICT_PREFIX, VERDICT_CHOICES)
                    elapsed = monotonic() - started
                    seconds.append(elapsed)
                    row.update(p_yes=probs["yes"], p_no=probs["no"], p_cannot=probs["cannot"],
                               seconds=elapsed)
                calls.append(row)
        calls.sort(key=lambda row: (row["rank"], row["variant"], row["few_shot"]))
        stream.write(json.dumps({"model": model, "id": case["id"], "calls": calls},
                                allow_nan=False) + "\n")
    seconds.sort()
    return {"calls": len(seconds), "skipped": skipped,
            "p95_seconds": seconds[ceil(.95 * len(seconds)) - 1] if seconds else None,
            "max_seconds": seconds[-1] if seconds else None,
            "total_call_seconds": sum(seconds)}


def main():
    parser = ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--cases", type=Path)
    inputs.add_argument("--split", action="append", nargs=2, metavar=("NAME", "PATH"),
                        help="Repeat for each named output split")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--models", required=True, help="Comma-separated registry IDs")
    parser.add_argument("--artifacts", type=Path)
    parser.add_argument("--fake", action="store_true")
    parser.add_argument("--limit", type=int, help="Smoke-run size, excluding example families")
    args = parser.parse_args()
    models = args.models.split(",")
    if set(models) - set(known_models()) or len(set(models)) != len(models):
        parser.error("provide distinct registry model IDs")
    if not args.fake and args.artifacts is None:
        parser.error("--artifacts is required on a real run")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")

    splits = args.split or [("", args.cases or DEV)]
    if args.split and (any(name not in ACC2_SPLITS for name, _ in splits)
                       or len({name for name, _ in splits}) != len(splits)):
        parser.error("provide distinct round-2 split names")
    cases_by_split, sources = {}, {}
    for name, path in splits:
        payload = Path(path).read_bytes()
        rows = [json.loads(line) for line in payload.splitlines() if line.strip()]
        if args.limit is not None:
            rows = practice_sample(rows, args.limit)
        if not rows or len({row["id"] for row in rows}) != len(rows):
            parser.error("each split must contain unique IDs")
        cases_by_split[name] = [{key: row[key] for key in MODEL_FIELDS} for row in rows]
        sources[name] = {"cases": len(rows), "sha256": hashlib.sha256(payload).hexdigest()}
    args.out.mkdir(parents=True, exist_ok=False)
    audit = args.out / "blocked-network.jsonl"
    audit.touch()
    install_offline_guard(audit)
    manifest = {} if args.fake else json.loads((args.artifacts / "ARTIFACTS.json").read_bytes())
    summary = {"mode": "fake" if args.fake else "llama.cpp", "models": {}}
    if args.split:
        summary["splits"] = sources
    else:
        summary.update(sources[""])
    for model in models:
        info = summary["models"][model] = {}
        with ResourceMonitor(gpu=not args.fake) as resources:
            try:
                start = monotonic()
                renderer = _model_renderer(args.artifacts, manifest, model, args.fake)
                info["renderer_seconds"] = monotonic() - start
                with WorkerProcess(None if args.fake else model, None if args.fake else args.artifacts,
                                   audit_log=audit) as worker:
                    loaded = worker.load()
                    info["load"] = asdict(loaded)
                    if loaded.error:
                        raise RuntimeError(f"load failed ({loaded.error})")
                    claim = ClaimWorker(worker, renderer)
                    metrics = {}
                    for name, cases in cases_by_split.items():
                        folder = args.out / name
                        folder.mkdir(exist_ok=True)
                        file = folder / f"{model}.jsonl"
                        partial = file.with_suffix(".partial")
                        with partial.open("w", encoding="utf-8") as stream:
                            metrics[name] = probe_cases(model, cases, claim, stream)
                        partial.rename(file)
                    if args.split:
                        info["splits"] = metrics
                    else:
                        info.update(metrics[""])
            except Exception as error:
                info["error"] = f"{type(error).__name__}: {error}"
        info["resources"] = resources.result()
        print(model, json.dumps(info), flush=True)
        (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return int(any("error" in row for row in summary["models"].values()) or audit.stat().st_size > 0)


if __name__ == "__main__":
    raise SystemExit(main())
