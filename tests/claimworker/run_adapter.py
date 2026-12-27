"""End-to-end T4 check of ai_interviewer.llm.adapter: real load path, hybrid worker, accept().

Records the outcome per Test 2b case and peak GPU memory (nvidia-smi) and RAM (child RSS).
python -m tests.claimworker.run_adapter --cases C --out O --artifacts A
Add --variants to evaluate all three claim prompts with one model load.
"""
from argparse import ArgumentParser
import json
from math import ceil
from pathlib import Path
import subprocess
import sys
import threading
from time import monotonic, sleep


def watch(stop, peaks, pid_box):
    while not stop.is_set():
        try:
            used = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                  capture_output=True, text=True, timeout=10).stdout.split()
            peaks["vram_mib"] = max(peaks["vram_mib"], max(map(int, used)) if used else 0)
            pid = pid_box.get("pid")
            if pid:
                rss = int(Path(f"/proc/{pid}/status").read_text().split("VmRSS:")[1].split()[0])
                peaks["child_rss_kib"] = max(peaks["child_rss_kib"], rss)
        except Exception:
            pass
        sleep(0.5)


def main():
    parser = ArgumentParser()
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--variants", action="store_true")
    args = parser.parse_args()
    from ai_interviewer.interviewer import Request, accept
    from ai_interviewer.llm import claim
    from ai_interviewer.llm.adapter import ModelInterviewer
    from ai_interviewer.retrieval import SourceExcerpt
    from ai_interviewer.repository import SourceFile

    cases = [json.loads(line) for line in args.cases.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not cases:
        parser.error("--cases must contain at least one case")
    original_variant = claim.CLAIM_VARIANT
    variants = claim.CLAIM_VARIANTS if args.variants else (claim.CLAIM_CONFIG["variant"],)
    rows = {variant: [] for variant in variants}
    args.out.mkdir(parents=True, exist_ok=True)
    peaks, pid_box, stop = {"vram_mib": 0, "child_rss_kib": 0}, {}, threading.Event()
    thread = threading.Thread(target=watch, args=(stop, peaks, pid_box), daemon=True)
    thread.start()
    adapter = None
    try:
        started = monotonic()
        adapter = ModelInterviewer(artifacts=str(args.artifacts))
        if args.variants and adapter.worker.claim is not None:
            adapter.worker.claim.use_probabilities = False
        load_seconds = monotonic() - started
        pid_box["pid"] = getattr(adapter.process, "pid", None)
        for index, case in enumerate(cases):
            text = "\n\n".join(case["excerpts"])
            source = SourceExcerpt(SourceFile("repo", "0" * 40, "file.py", text), 1, text.count("\n") + 1, text)
            request = Request(1, "claim", case["question"], case["answer"], source)
            # Rotate which variant goes first while preserving case order in each file.
            offset = (index + index // len(variants)) % len(variants)
            for variant in variants[offset:] + variants[:offset]:
                claim.CLAIM_VARIANT = variant
                t0 = monotonic()
                finding = accept(request, adapter.worker.propose(request))
                rows[variant].append({
                    "id": case["id"], "relation": finding.relation if finding else "unresolved",
                    "quote": finding.quote if finding else "", "model_verdict": adapter.worker.model_verdict,
                    "seconds": monotonic() - t0,
                })
    finally:
        claim.CLAIM_VARIANT = original_variant
        stop.set()
        thread.join(2)
        if adapter is not None and adapter.process:
            adapter.process.close()

    timings = {}
    for variant, results in rows.items():
        name = f"adapter-{variant}.jsonl" if args.variants else "adapter.jsonl"
        with (args.out / name).open("w", encoding="utf-8") as stream:
            for row in results:
                stream.write(json.dumps(row) + "\n")
        seconds = sorted(row["seconds"] for row in results)
        timings[variant] = {"max_seconds": seconds[-1], "p95_seconds": seconds[ceil(.95 * len(seconds)) - 1]}
    summary = {"model_error": adapter.model_error, "load_seconds": load_seconds, "cases": len(cases),
               "peak_vram_gb": peaks["vram_mib"] / 1024, "peak_child_rss_gb": peaks["child_rss_kib"] / 1048576}
    if args.variants:
        summary["variants"] = timings
    else:
        summary["max_seconds"] = timings[variants[0]]["max_seconds"]
    (args.out / "adapter-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary))
    return 0 if adapter.model_error is None else 1


if __name__ == "__main__":
    sys.exit(main())
