"""Compare ways to load the judge: memory, speed, and whether the decisions stay the same. One process per setting.

Usage: python3 probe_speed.py BANK.json OUT_FOLDER SETTING [QUESTIONS]
Writes SETTING.jsonl (one row per answer, the same fields as probe_lab.py) and SETTING.json (memory and times).
"""

import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.llm.backend import FakeBackend, LlamaCppBackend
from ai_interviewer.llm.claim import VERDICT_CHOICES
from ai_interviewer.llm.notes_judge import check_answer, confirm_wrong, covers_question, write_notes
from ai_interviewer.llm.prompts import PromptRenderer
from probe_judges import balanced

MODEL = "glm4-9b-0414"
SETTINGS = {
    "mapped": {"use_mmap": True},                          # as measured until 2026-12-27
    "plain": {"use_mmap": False},
    "flash": {"use_mmap": False, "flash_attn": True},
    "flash512": {"use_mmap": False, "flash_attn": True, "n_ubatch": 512},
}


def peak_ram():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 / 1e9


def gpu_memory():
    probe = shutil.which("nvidia-smi")
    if not probe:
        return None
    found = subprocess.run([probe, "-i", "0", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True)
    return int(found.stdout) * 1024**2 / 1e9 if found.stdout.strip().isdigit() else None


def load(setting):
    if os.environ.get("AI_INTERVIEWER_NO_MODEL"):   # rehearsal
        return FakeBackend(text='{"answer":"notes"}'), PromptRenderer(lambda system, user: system + user, len)
    artifacts = Path(os.environ["AI_INTERVIEWER_ARTIFACTS"])
    manifest, prefix = json.loads((artifacts / "ARTIFACTS.json").read_bytes()), f"models/{MODEL}/tokenizer/"
    renderer = PromptRenderer.from_artifacts(artifacts, MODEL, tokenizer_hashes={
        row["name"][len(prefix):]: row["sha256"] for row in manifest["files"] if row["name"].startswith(prefix)})
    backend = LlamaCppBackend(MODEL, artifacts)
    backend.settings["load"] = {**backend.settings["load"], **SETTINGS[setting]}
    return backend, renderer


def main(bank, out, setting, questions=None):
    entries = [entry for rows in json.loads(Path(bank).read_text()).values() for entry in rows["answers"] + rows["own"]]
    entries = balanced(entries, len(entries))[:int(questions) if questions else None]
    backend, renderer = load(setting)
    before, began = peak_ram(), monotonic()
    loaded = backend.load()
    stats = {"setting": setting, "ram_before_gb": before, "ram_after_load_gb": peak_ram(), "start_seconds": monotonic() - began,
             "hash_seconds": loaded.verification_seconds, "load_seconds": loaded.load_seconds}
    times = {"notes": [], "check": [], "covers": [], "confirm": []}

    def timed(name, action, *arguments):
        began = monotonic()
        found = action(backend, renderer, *arguments)
        times[name].append(round(monotonic() - began, 3))
        return [round(found[choice], 4) for choice in VERDICT_CHOICES] if isinstance(found, dict) else found

    with (Path(out) / f"{setting}.jsonl").open("w") as stream:
        for entry in entries:
            purpose, question, code = entry["purpose"], entry["judged"], entry["shown"]
            notes = timed("notes", write_notes, purpose, question, code)
            for kind in ("right", "partial", "wrong"):
                row = {"reference": timed("check", check_answer, purpose, question, code, notes, entry[kind]),
                       "covers": timed("covers", covers_question, purpose, question, entry[kind])}
                if row["reference"][1] >= 0.5:
                    row["answer"] = timed("confirm", confirm_wrong, question, code, entry[kind])
                stream.write(json.dumps({"id": entry["id"], "purpose": purpose, "kind": kind, **row, "notes": notes}, ensure_ascii=False) + "\n")
            stream.flush()
    for name, values in times.items():
        values = sorted(values)
        if values:
            stats[name] = {"count": len(values), "mean": sum(values) / len(values), "p95": values[int(0.95 * (len(values) - 1))], "max": values[-1]}
    stats.update(ram_peak_gb=peak_ram(), vram_gb=gpu_memory())
    (Path(out) / f"{setting}.json").write_text(json.dumps(stats, indent=1) + "\n")
    print(json.dumps(stats), flush=True)
    backend.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
