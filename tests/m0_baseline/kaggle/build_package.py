"""Build the M0 Kaggle package: one archive plus the notebook that runs it.

Usage, from the repository root:

  python3 -m tests.m0_baseline.kaggle.build_package --out runs/m0-kaggle

Writes into the (new) output folder:
  ai-interviewer-m0.tar.gz   upload this as a private Kaggle Dataset
  m0_baseline_kaggle.ipynb   import this as a Kaggle Notebook
  MANIFEST.json              sha256 of every packaged file (also inside the archive)
"""

import argparse
import hashlib
import io
import json
import tarfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = "ai-interviewer-m0.tar.gz"
SOURCES = ("ai_interviewer", "tests/__init__.py", "tests/m0_baseline", "vendor/starter-kit")
SKIP = {"__pycache__", ".pytest_cache"}


def files():
    for source in SOURCES:
        path = REPO_ROOT / source
        if path.is_file():
            yield path
            continue
        for item in sorted(path.rglob("*")):
            if item.is_file() and not SKIP.intersection(item.relative_to(REPO_ROOT).parts) \
                    and item.suffix != ".pyc" and "kaggle" not in item.relative_to(path).parts[:1]:
                yield item


def cell(kind, text):
    lines = text.strip("\n").splitlines(keepends=True)
    base = {"cell_type": kind, "metadata": {}, "source": lines}
    if kind == "code":
        base.update({"execution_count": None, "outputs": []})
    return base


NOTEBOOK_INTRO = """
# AI Interviewer · M0 baseline on Kaggle

Measures the **current** adapter (no model) on all six sample candidates, in the same way the
evaluator runs a notebook, and records the Kaggle machine's environment.

1. Settings: accelerator **GPU T4 x1** (or T4 x2), Internet **Off**.
2. Attach the private Dataset that holds `ai-interviewer-m0.tar.gz` with **Add Input**.
3. **Run All**. About 1-3 minutes.
4. Download `m0-kaggle-results.zip` from the Output pane (`/kaggle/working`).
"""

CELL_GPU = """
import os, sys, json, shutil, hashlib, tarfile, subprocess, resource
from pathlib import Path
from datetime import datetime, timezone

WORK = Path("/kaggle/working")
OUT = WORK / "m0-kaggle-results"
if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True)
try:
    gpu = subprocess.check_output(["nvidia-smi", "--query-gpu=index,name,memory.total,driver_version",
                                   "--format=csv"], text=True)
except (OSError, subprocess.CalledProcessError):
    gpu = ""
print(gpu or "No GPU visible.")
assert "T4" in gpu, "Select Settings > Accelerator > GPU T4 x1, then run again."
(OUT / "started.txt").write_text(datetime.now(timezone.utc).isoformat() + "\\n" + sys.version + "\\n" + gpu)
"""

CELL_STAGE = """
MANIFEST_SHA256 = "__MANIFEST_SHA256__"
ARCHIVE = "__ARCHIVE__"
SRC = Path("/tmp/ai-interviewer-m0")
INPUT = Path("/kaggle/input")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stage():
    if SRC.exists():
        shutil.rmtree(SRC)
    for archive in sorted(INPUT.rglob(ARCHIVE)):
        if archive.is_file():
            with tarfile.open(archive, "r:gz") as tar:
                try:
                    tar.extractall(SRC, filter="data")
                except TypeError:  # Python without extraction filters
                    tar.extractall(SRC)
            return f"archive {archive}"
    # Kaggle may unpack an uploaded archive; then the files sit in a folder.
    for marker in sorted(INPUT.rglob("MANIFEST.json")):
        if (marker.parent / "tests" / "m0_baseline" / "run_baseline.py").is_file():
            shutil.copytree(marker.parent, SRC)
            return f"unpacked folder {marker.parent}"
    visible = ", ".join(p.name for p in INPUT.iterdir()) if INPUT.is_dir() else "nothing"
    raise RuntimeError(f"Attach the Dataset that holds {ARCHIVE} with Add Input. Visible: {visible}")


where = stage()
manifest_bytes = (SRC / "MANIFEST.json").read_bytes()
assert sha(manifest_bytes) == MANIFEST_SHA256, "MANIFEST.json differs: upload the archive built with this notebook."
manifest = json.loads(manifest_bytes)
bad = [p for p, digest in manifest.items() if sha((SRC / p).read_bytes()) != digest]
assert not bad, f"Changed or missing files: {bad[:5]}"
print(f"Staged {len(manifest)} verified files from {where}")
KIT = SRC / "vendor" / "starter-kit"
"""

CELL_BASELINE = """
# Runs 24 interviews, 2 rankings and 2 repro checks through the harness CLI.
result = subprocess.run([sys.executable, "-m", "tests.m0_baseline.run_baseline",
                         "--kit", str(KIT), "--out", str(OUT / "baseline")],
                        cwd=SRC, capture_output=True, text=True)
print(result.stdout[-4000:])
print(result.stderr[-4000:])
assert result.returncode == 0, "Baseline driver failed; see the output above."
print((OUT / "baseline" / "summary.md").read_text())
"""

CELL_CONTRACT = """
# Checks the exact submission form: run(MyCopilot()) in this process, driven by
# the same environment variables the evaluator sets.
sys.path[:0] = [str(KIT), str(SRC)]
from harness import run
from ai_interviewer.interviewer import Interviewer

contract = {}
for candidate, mode in (("candidate_02", "ai_only"), ("candidate_05", "copilot")):
    folder = OUT / "notebook-contract" / f"{candidate}-{mode}"
    os.environ.update({"HARNESS_CANDIDATE": str(KIT / "candidates" / candidate),
                       "HARNESS_MODE": mode,
                       "HARNESS_SCRIPT": str(SRC / "tests/m0_baseline/scripts/follow_suggestions.json"),
                       "HARNESS_OUT": str(folder)})
    os.environ.pop("HARNESS_RANK_RUNS", None)
    outcome = run(Interviewer())
    contract[f"{candidate}-{mode}"] = outcome.exit_code

rank_runs = sorted((OUT / "baseline" / "runs").glob("candidate_0*-rank-set"))
os.environ["HARNESS_RANK_RUNS"] = ":".join(str(p) for p in rank_runs if p.is_dir())
os.environ["HARNESS_OUT"] = str(OUT / "notebook-contract" / "ranking")
outcome = run(Interviewer())
contract["ranking"] = outcome.exit_code
for key in ("HARNESS_CANDIDATE", "HARNESS_MODE", "HARNESS_SCRIPT", "HARNESS_OUT", "HARNESS_RANK_RUNS"):
    os.environ.pop(key, None)
contract["notebook_peak_rss_mib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
(OUT / "notebook-contract" / "exit_codes.json").write_text(json.dumps(contract, indent=2))
print(contract)
"""

CELL_ZIP = """
zip_path = shutil.make_archive(str(WORK / "m0-kaggle-results"), "zip", OUT)
print("Download", zip_path, "from the Output pane.")
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, type=Path)
    out = parser.parse_args().out.resolve()
    out.mkdir(parents=True, exist_ok=False)

    manifest = {}
    contents = {}
    for path in files():
        relative = path.relative_to(REPO_ROOT).as_posix()
        data = path.read_bytes()
        manifest[relative] = hashlib.sha256(data).hexdigest()
        contents[relative] = data
    manifest_bytes = json.dumps(manifest, indent=1, sort_keys=True).encode()
    contents["MANIFEST.json"] = manifest_bytes
    (out / "MANIFEST.json").write_bytes(manifest_bytes)

    with tarfile.open(out / ARCHIVE, "w:gz") as tar:
        for relative in sorted(contents):
            info = tarfile.TarInfo(relative)
            info.size = len(contents[relative])
            info.mode = 0o644
            info.mtime = 0
            tar.addfile(info, io.BytesIO(contents[relative]))

    stage = CELL_STAGE.replace("__MANIFEST_SHA256__", hashlib.sha256(manifest_bytes).hexdigest()) \
                      .replace("__ARCHIVE__", ARCHIVE)
    notebook = {
        "cells": [cell("markdown", NOTEBOOK_INTRO), cell("code", CELL_GPU), cell("code", stage),
                  cell("code", CELL_BASELINE), cell("code", CELL_CONTRACT), cell("code", CELL_ZIP)],
        "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                     "language_info": {"name": "python"}},
        "nbformat": 4, "nbformat_minor": 5,
    }
    (out / "m0_baseline_kaggle.ipynb").write_text(json.dumps(notebook, indent=1))
    print(f"{len(manifest)} files packaged into {out / ARCHIVE}")
    print(f"Notebook: {out / 'm0_baseline_kaggle.ipynb'}")


if __name__ == "__main__":
    main()
