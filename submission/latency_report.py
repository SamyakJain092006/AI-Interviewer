"""Write doc/LATENCY_REPORT.md from a T4 verification run.

Usage: python3 submission/latency_report.py RESULTS_FOLDER SETUP.json
"""

import json
from pathlib import Path
import sys

results, setup = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())
contract = json.loads((results / "contract.json").read_text())
runs = {name: row for name, row in contract.items() if isinstance(row, dict) and row.get("latency")}
interviews = {name: row for name, row in runs.items() if name.startswith(("candidate_0", "unseen_")) and "repeat" not in name}


def seconds(value):
    return f"{value:.2f}" if value is not None else "–"


lines = [
    "# Latency report", "",
    "Measured on Kaggle, one Tesla T4, Internet Off, through the submission notebook's own last cell. Every interview "
    "starts a fresh process. The model loads when the system object is created, before the harness clock starts, and is "
    "listed on its own.", "",
    f"Notebook setup, once: {setup['setup_seconds']:.0f} s (hash checks and offline installation).", "",
    "| Candidate | Model load (s) | Preparation (s) | Suggestion mean / max (s) | Question asked mean / max (s) | Answer judged mean / max (s) "
    "| RAM (GB) | VRAM (GB) |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
for name, row in interviews.items():
    methods = row["latency"]["methods"]
    pairs = [f"{seconds(methods[key]['mean_seconds'])} / {seconds(methods[key]['max_seconds'])}" for key in ("suggest", "asked", "record")]
    lines.append(f"| {name} | {seconds(row.get('load_seconds'))} | {seconds(row['latency']['start_seconds'])} | {' | '.join(pairs)} | {row.get('rss_gb', '–')} | {row.get('vram_gb', '–')} |")
slowest = max(entry["max_seconds"] for row in runs.values() for name, entry in row["latency"]["methods"].items() if name not in {"start", "rank"})
starts = [row["latency"]["start_seconds"] for row in interviews.values()]
lines += ["", f"- Limits: preparation 600 s, every other call 20 s. Longest preparation here: {max(starts):.1f} s. Slowest other call in these interviews, which use short scripted answers: {slowest:.2f} s.",
          "- The model writes its first notes about the code in the `asked` call. With the kit's harness the answer box appears after "
          "that call, so a person waits for both columns: once before typing and once after the answer.",
          "- `candidate_0N` are the kit's samples. `unseen_0N` are our own test candidates, including Flask and Gson.",
          "- RAM is the whole process tree with the notebook kernel. VRAM is the device total from `nvidia-smi`, sampled every 0.25 s."]
Path(__file__).resolve().parents[1].joinpath("doc/LATENCY_REPORT.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
