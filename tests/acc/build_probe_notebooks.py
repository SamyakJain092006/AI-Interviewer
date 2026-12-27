"""Build private, Internet Off notebooks from the pinned held-out setup."""
from argparse import ArgumentParser
import base64
import gzip
import hashlib
import json
from pathlib import Path
from tests.acc.run_probs import ACC2_SPLITS, DEV, MODEL_FIELDS

BASE = Path("runs/heldout/kaggle/ai-interviewer-heldout-granite")
OUT = Path("runs/acc1/kaggle")
OWNER = "samyakjain092006"
PLAN = {
    "wb-3": ("granite4.2-3b--c",),
    "wa-3": ("seed-coder-8b",),
    "wa-1": ("qwen3.5-9b", "mellum2.1-12b-a2.5b"),
    "wb-2": ("glm4-9b-0414",),
    "wb-1": ("ministral3-14b", "granite4.2-8b"),
    "wb-5": ("olmo3-7b",),
}
SKIPPED = {"wb-2": {"gemma4-12b": "Registry records an empty thought block with thinking disabled."}}
ESTIMATES = {"wb-3": (25, 45), "wa-3": (30, 60), "wa-1": (55, 110),
             "wb-2": (30, 60), "wb-1": (65, 125), "wb-5": (30, 60)}
OVERLAY = (
    "ai_interviewer/llm/backend.py",
    "ai_interviewer/llm/worker_process.py",
    "ai_interviewer/llm/claim.py",
    "ai_interviewer/llm/prompts.py",
    "ai_interviewer/llm/schemas.py",
    "ai_interviewer/llm/config.py",
    "ai_interviewer/llm/models.json",
    "tests/acc/run_probs.py",
)
RUN = '''import base64, gzip, hashlib, json, subprocess

code = None
try:
    if SETUP_RESULT["ok"]:
        if OVERLAY.keys() != OVERLAY_SHA256.keys():
            raise ValueError("overlay manifest disagrees with the payload")
        decoded = {}
        for name, data in OVERLAY.items():
            relative = safe_name(name)
            payload = gzip.decompress(base64.b64decode(data, validate=True))
            if hashlib.sha256(payload).hexdigest() != OVERLAY_SHA256[name]:
                raise ValueError(f"overlay checksum mismatch: {name}")
            decoded[relative] = payload
        (OUT / "overlay-sha256.json").write_text(json.dumps(OVERLAY_SHA256, indent=2) + "\\n")
        for relative, payload in decoded.items():
            target = SRC / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
        command = [str(PYTHON), "-m", "tests.acc.run_probs",
                   "--out", str(OUT / "probe"), "--artifacts", str(ARTIFACTS),
                   "--models", ",".join(MODELS)]
        if SPLITS:
            for name, path in SPLITS.items():
                command += ["--split", name, path]
        else:
            command += ["--cases", "runs/dev/cases.jsonl"]
        if FAKE:
            command += ["--fake", "--limit", "20"]
        with (OUT / "probe.log").open("w") as log:
            code = subprocess.run(command, cwd=SRC, stdout=log, stderr=subprocess.STDOUT).returncode
        print("probe exit", code)
    else:
        print("setup failed; see setup-error.txt")
finally:
    (OUT / "phase-exit.json").write_text(json.dumps({"phase": ITERATION, "exit": code}) + "\\n")
'''


def blob(data):
    return base64.b64encode(gzip.compress(data, mtime=0)).decode("ascii")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--round", choices=("1", "2"), default="1", dest="round_number")
    parser.add_argument("--groups", default="wb-3,wb-2", help="Round 2 fetch groups (comma-separated)")
    parser.add_argument("--models", default="", help="Round 2 model override for a single group")
    parser.add_argument("--owner", default=OWNER)
    args = parser.parse_args()
    round_two = args.round_number == "2"
    iteration = f"acc{args.round_number}"
    out = Path("runs/acc2/kaggle") if round_two else OUT
    plan = {key: PLAN[key] for key in args.groups.split(",")} if round_two else PLAN
    if round_two and args.models:
        assert len(plan) == 1, "--models needs exactly one group"
        plan = {key: tuple(args.models.split(",")) for key in plan}
    splits = {name: path.as_posix() for name, path in ACC2_SPLITS.items()} if round_two else {}
    payloads = {name: Path(name).read_bytes() for name in OVERLAY}
    if round_two:
        for name in splits.values():
            # Export only model inputs. Keep answer keys and provability labels local.
            rows = (json.loads(line) for line in Path(name).read_bytes().splitlines() if line.strip())
            payloads[name] = "".join(
                json.dumps({key: row[key] for key in MODEL_FIELDS}, ensure_ascii=False) + "\n"
                for row in rows
            ).encode("utf-8")
    else:
        payloads[DEV.as_posix()] = DEV.read_bytes()
    manifest = {name: hashlib.sha256(data).hexdigest() for name, data in payloads.items()}
    overlay = {name: blob(data) for name, data in payloads.items()}
    registry = json.loads(payloads["ai_interviewer/llm/models.json"])
    for group, models in plan.items():
        for model in models:
            base = model.split("--")[0]
            pin = registry["models"][base]
            if pin["group"].lower() != group or pin["enable_thinking"]:
                raise ValueError(f"{model} has the wrong group or thinking is enabled")
            if model != base and model not in registry["variants"]:
                raise ValueError(f"unknown model variant {model}")
        slug = f"ai-interviewer-{iteration}-{group}"
        notebook = json.loads((BASE / "notebook.ipynb").read_bytes())
        metadata = json.loads((BASE / "kernel-metadata.json").read_bytes())
        metadata.update(id=f"{args.owner}/{slug}", title=slug, is_private=True,
                        enable_gpu=True, enable_internet=False)
        metadata["kernel_sources"] = [f"{args.owner}/ai-interviewer-m1-fetch-runtime-fixed/1",
                                      f"{args.owner}/ai-interviewer-m1-fetch-{group}/1"]
        metadata["dataset_sources"] = [ref.replace(OWNER + "/", args.owner + "/", 1) for ref in metadata["dataset_sources"]]
        versions = {ref.rsplit("/", 1)[0]: int(ref.rsplit("/", 1)[1])
                    for ref in metadata["dataset_sources"] + metadata["kernel_sources"]}
        cells = notebook["cells"]
        cells[0]["source"] = (
            f"PHASE = 'full'\nDATASET_VERSIONS = {versions!r}\nMODELS = {models!r}\n"
            f"ITERATION = {iteration!r}\nSPLITS = {splits!r}\n"
            f"OVERLAY = {overlay!r}\nOVERLAY_SHA256 = {manifest!r}\n"
        )
        low, high = ESTIMATES[group]
        if round_two:
            # Three splits and four arms, roughly three times the round-1 call volume.
            low, high = low * 3, high * 3
        notes = f"# Accuracy iteration {args.round_number}\n\nAccelerator: **one T4**. Private. Internet Off.\n\n"
        notes += f"Models: {', '.join(models)}. Estimate: {low}–{high} GPU minutes.\n"
        if splits:
            notes += "\nOne model load. Output splits: " + ", ".join(splits) + ".\n"
        skipped = {} if round_two else SKIPPED.get(group, {})
        for model, reason in skipped.items():
            notes += f"Skipped {model}: {reason}\n"
        cells[1]["source"] = notes
        cells[4]["source"] = RUN
        cells[5]["source"] = "".join(cells[5]["source"]).replace("heldout-results-", f"{iteration}-{group}-")
        for index, cell in enumerate(cells):
            if cell["cell_type"] == "code":
                compile("".join(cell["source"]), f"{slug}:cell-{index}", "exec")
                cell.update(outputs=[], execution_count=None)
        dest = out / slug
        dest.mkdir(parents=True, exist_ok=False)
        (dest / "notebook.ipynb").write_text(json.dumps(notebook, indent=1) + "\n", encoding="utf-8")
        (dest / "kernel-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n",
                                                   encoding="utf-8")
        (dest / "NOTES.md").write_text(notes, encoding="utf-8")
        (dest / "overlay-sha256.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(dest, ", ".join(models), f"{low}–{high} GPU minutes", skipped)


if __name__ == "__main__":
    main()
