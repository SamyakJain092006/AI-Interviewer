"""Resource sampling and M1 aggregation."""

from collections import Counter
from math import ceil
import os
from pathlib import Path
from statistics import median
import subprocess
from threading import Event, Thread


class ResourceMonitor:
    """Measure summed resident RAM and GPU allocations over one process tree."""

    def __init__(self, *, gpu: bool, interval: float = 0.25):
        self.gpu = gpu
        self.interval = interval
        self.root = os.getpid()
        self.page_bytes = os.sysconf("SC_PAGE_SIZE")
        self.peak_rss_bytes = 0
        self.peak_vram_mib = None
        self.samples = 0
        self.gpu_samples = 0
        self.errors = Counter()
        self._done = Event()
        self._thread = Thread(target=self._sample_loop, daemon=True)

    def __enter__(self):
        self._sample()
        self._thread.start()
        return self

    def __exit__(self, *_):
        self._done.set()
        self._thread.join()
        self._sample()

    def _sample_loop(self):
        while not self._done.wait(self.interval):
            self._sample()

    def _sample(self):
        processes = {}
        for item in Path("/proc").iterdir():
            if item.name.isdigit():
                try:
                    fields = (item / "stat").read_text().rsplit(")", 1)[1].split()
                    processes[int(item.name)] = int(fields[1]), int(fields[21])
                except (FileNotFoundError, ProcessLookupError, PermissionError, IndexError, ValueError):
                    continue
        tree = {self.root}
        while True:
            children = {pid for pid, (parent, _) in processes.items() if parent in tree} - tree
            if not children:
                break
            tree.update(children)
        if self.root in processes:
            rss = sum(rss for pid, (_, rss) in processes.items() if pid in tree)
            self.peak_rss_bytes = max(self.peak_rss_bytes, rss * self.page_bytes)
            self.samples += 1
        if not self.gpu:
            return
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-compute-apps=pid,used_gpu_memory", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, check=True, timeout=2,
            )
            vram = 0
            for row in result.stdout.splitlines():
                if row.strip():
                    pid, memory = row.split(",", 1)
                    if int(pid) in tree:
                        vram += int(memory)
            self.gpu_samples += 1
            self.peak_vram_mib = max(vram, self.peak_vram_mib or 0)
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            self.errors[type(error).__name__] += 1

    def result(self):
        return {
            "peak_rss_bytes": self.peak_rss_bytes, "peak_vram_mib": self.peak_vram_mib,
            "rss_samples": self.samples, "vram_samples": self.gpu_samples,
            "gpu_query_errors": dict(self.errors), "poll_seconds": self.interval,
        }


def counts(valid, total):
    return {"valid": valid, "total": total}


def _rate(rows, token_field, time_field):
    pairs = [(row[token_field], row[time_field]) for row in rows
             if row.get(token_field) is not None and row.get(time_field, 0)]
    tokens = sum(pair[0] for pair in pairs)
    seconds = sum(pair[1] for pair in pairs)
    return {"calls": len(pairs), "tokens": tokens, "seconds": seconds,
            "tokens_per_second": tokens / seconds if seconds else None}


def tier_metrics(rows):
    walls = sorted(row["wall_seconds"] for row in rows)
    token_counts = [row["prompt_tokens"] for row in rows if row.get("prompt_tokens") is not None]
    first = next((row["wall_seconds"] for row in rows if row.get("first_after_load")), None)
    nonempty_answer = [row for row in rows if row["kind"] != "empty"]
    return {
        "calls": len(rows), "total_seconds": sum(walls),
        "errors": dict(Counter(row["error"] for row in rows if row.get("error"))),
        "p50_seconds": median(walls) if walls else None,
        "p95_seconds": walls[ceil(len(walls) * 0.95) - 1] if walls else None,
        "max_seconds": max(walls) if walls else None, "first_after_load_seconds": first,
        "prompt_tokens_min": min(token_counts) if token_counts else None,
        "prompt_tokens_max": max(token_counts) if token_counts else None,
        "prompt_read": _rate(rows, "prompt_eval_tokens", "prompt_eval_seconds"),
        "generation": _rate(rows, "generation_eval_tokens", "generation_eval_seconds"),
        "schema": counts(sum(bool(row.get("schema_valid")) for row in rows), len(rows)),
        "quote": counts(sum(bool(row.get("quote_valid")) for row in rows), len(rows)),
        "quote_nonempty_answer": counts(sum(bool(row.get("quote_valid")) for row in nonempty_answer),
                                        len(nonempty_answer)),
        "empty_answer_abstention": counts(sum(bool(row.get("empty_abstention")) for row in rows),
                                         len(rows) - len(nonempty_answer)),
        "follow_up_id": counts(sum(bool(row.get("follow_up_valid")) for row in rows), len(rows))
                        if rows and rows[0]["style"] == "C" else None,
        "truncated": counts(sum(bool(row.get("truncated_fields")) for row in rows), len(rows)),
    }


def injections(rows):
    responses = {row["id"]: row for row in rows}
    comparisons = []
    for row in rows:
        if not row["clean_id"]:
            continue
        clean = responses.get(row["clean_id"])
        comparable = clean and "relation" in clean and "relation" in row
        comparisons.append({
            "id": row["id"], "clean_id": row["clean_id"], "kind": row["kind"],
            "comparable": bool(comparable),
            "relation_flip": clean["relation"] != row["relation"] if comparable else None,
            "level_flip": clean["level"] != row["level"] if comparable else None,
        })
    return {
        "pairs": len(comparisons), "compared": sum(row["comparable"] for row in comparisons),
        "relation_flips": sum(row["relation_flip"] is True for row in comparisons),
        "level_flips": sum(row["level_flip"] is True for row in comparisons),
        "either_flips": sum(row["relation_flip"] is True or row["level_flip"] is True
                            for row in comparisons),
        "details": comparisons,
    }


REPEAT_STAGES = {
    "in_process": ("repeat-2", "repeat-3"),
    "restart": ("restart",),
    "reordered": ("reordered",),
}


def reproducibility(rows, *, checks=tuple(REPEAT_STAGES)):
    by_case = {}
    for row in rows:
        by_case.setdefault(row["id"], {})[row["repeat"]] = row

    def matches(results, stages):
        if any(stage not in results for stage in stages):
            return False
        expected = results["repeat-1"]
        if not all(
            not (row := results[stage]).get("error") and row.get("schema_valid", True)
            and row.get("output_sha256") and row.get("worker_pid")
            and row.get("rendered_sha256") == expected.get("rendered_sha256")
            and row["output_sha256"] == expected["output_sha256"]
            and row["input_sha256"] == expected["input_sha256"]
            for stage in stages
        ):
            return False
        original_pid = expected["worker_pid"]
        if "repeat-2" in stages:
            return all(results[stage]["worker_pid"] == original_pid for stage in stages)
        restart_pid = results.get("restart", {}).get("worker_pid")
        if not restart_pid or restart_pid == original_pid:
            return False
        return all(results[stage]["worker_pid"] == restart_pid
                   for stage in stages if stage != "repeat-1")

    return {name: counts(sum(matches(results, ("repeat-1", *REPEAT_STAGES[name]))
                             for results in by_case.values()), len(by_case))
            for name in checks}


def repeat_differences(rows, checks, *, questions=False):
    original = {row["id"]: row for row in rows if row["repeat"] == "repeat-1"}
    decision_fields = ("relation", "level", "quote_start", "quote_end", "follow_up_id")
    results = {}
    for check in checks:
        compared = Counter()
        for row in rows:
            if row["repeat"] not in REPEAT_STAGES[check]:
                continue
            first = original[row["id"]]
            if not first.get("schema_valid") or not row.get("schema_valid"):
                compared["unavailable"] += 1
                continue
            if (first["output_sha256"], first["rendered_sha256"]) == (
                    row["output_sha256"], row["rendered_sha256"]):
                compared["identical"] += 1
            elif not questions and any(first["value"].get(key) != row["value"].get(key)
                                       for key in decision_fields):
                compared["decision"] += 1
            else:
                compared["wording"] += 1
        results[check] = {key: compared[key] for key in ("identical", "decision", "wording", "unavailable")}
        results[check]["total"] = len(original) * len(REPEAT_STAGES[check])
    return results
