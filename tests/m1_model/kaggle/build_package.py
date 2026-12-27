"""Build the pinned M1 code Dataset archive and both Kaggle notebooks."""

from argparse import ArgumentParser
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
from textwrap import dedent

from ai_interviewer.llm.config import REGISTRY

from tests.m1_model.cases import CONFIG

from .package_support import ARCHIVE, CODE_MANIFEST, sha256_file


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
FILES = (
    "ai_interviewer", "tests/__init__.py", "tests/m1_model", "tests/test_llm_layer.py",
    "tests/llm_child_fixture.py", "vendor/starter-kit",
)


def _files():
    for name in FILES:
        path = ROOT / name
        for entry in ([path] if path.is_file() else sorted(path.rglob("*"))):
            relative = entry.relative_to(ROOT)
            if (entry.is_file() and not entry.is_symlink() and entry.suffix != ".pyc"
                    and not {"__pycache__", ".git", "runs"}.intersection(relative.parts)):
                yield relative.as_posix(), entry.read_bytes()


def _snapshot():
    git = ["git", "-C", str(ROOT)]
    if (ROOT / ".git-metadata/HEAD").is_file():
        git.extend([f"--git-dir={ROOT / '.git-metadata'}", f"--work-tree={ROOT}"])

    def read(command):
        result = subprocess.run(git + command, capture_output=True, text=True, timeout=15)
        return {"exit": result.returncode, "stdout": result.stdout, "stderr": result.stderr}

    return {"head": read(["rev-parse", "HEAD"]), "status": read(["status", "--short", "--branch"])}


def _cell(kind, source, index):
    cell = {"id": f"m1-{index:02}", "cell_type": kind, "metadata": {},
            "source": dedent(source).strip("\n").splitlines(keepends=True)}
    if kind == "code":
        cell.update(execution_count=None, outputs=[])
    return cell


def _notebook(path, cells, accelerator):
    content = {
        "cells": [_cell(kind, source, index) for index, (kind, source) in enumerate(cells)],
        "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                     "language_info": {"name": "python"}, "accelerator": accelerator},
        "nbformat": 4, "nbformat_minor": 5,
    }
    for index, (kind, source) in enumerate(cells):
        if kind == "code":
            compile(dedent(source), f"{path.name} cell {index}", "exec")
    path.write_text(json.dumps(content, indent=1) + "\n", encoding="utf-8")


def _pins():
    return f"REGISTRY = {REGISTRY!r}\nEXPERIMENT = {CONFIG!r}\nRUNTIME = REGISTRY['runtime']\n"


FETCH_INTRO = """
# M1 artifact fetch

Use a fresh Kaggle Python 3.13 notebook, accelerator **None (CPU)**, **Internet On**.
Set `PART` in the last cell, then run all cells. Run once per part:
`runtime` first, then each model group (`WA-1` … `WA-4`). After each run, create a
**private Kaggle Dataset** from `/kaggle/working/m1-artifacts-<PART>` and pin its version.
"""

MEASURE_INTRO = """
# M1 single-T4 measurement

Attach the pinned **code** Dataset, the pinned **runtime** artifacts Dataset, and the
pinned artifacts Dataset of **one model group** (for example `WA-1`).
Select **GPU T4 x2** and **Internet Off** before the first cell.
Set `PHASE` to `smoke`, `stage_s` or `full` and run all cells. Stage S per group is
a single `stage_s` run. `smoke` checks setup and `full` is for finalists. Download the output zip each time.
"""

BOOTSTRAP = """
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

PHASE = globals().get("PHASE", "smoke")  # change to "full" or "stage_s" on a fresh run
WORK = Path(globals().get("WORK", "/kaggle/working")).resolve()
INPUT = Path(globals().get("INPUT", "/kaggle/input")).resolve()
CODE_DATASET_ROOT = globals().get("CODE_DATASET_ROOT")  # optional mounted path
ARTIFACT_DATASET_ROOTS = globals().get("ARTIFACT_DATASET_ROOTS")  # optional list of mounted paths
DATASET_VERSIONS = globals().get("DATASET_VERSIONS", {})  # optional slugs and version numbers
FAKE = globals().get("FAKE", False)  # enabled by the local simulation only
if FAKE and WORK == Path("/kaggle/working"):
    raise ValueError("FakeBackend simulation requires a local working path")
if PHASE not in {"smoke", "full", "stage_s"}:
    raise ValueError("choose smoke, full or stage_s")
STAMP = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
ROOT = Path(tempfile.mkdtemp(prefix=f"m1-{PHASE}-"))
OUT = WORK / f"m1-work-{PHASE}-{STAMP}" / "results"
OUT.mkdir(parents=True, exist_ok=False)
install_offline_guard(OUT / "notebook-blocked-network.jsonl")
(OUT / "notebook-blocked-network.jsonl").touch()
"""

SETUP = r"""
from time import monotonic
import traceback

setup_start = monotonic()
SETUP_RESULT = {"ok": False, "phase": PHASE, "fake": FAKE, "dataset_versions": DATASET_VERSIONS,
                "code_manifest_sha256": CODE_SHA, "python": sys.version}
SETUP_JSON = OUT / "setup.json"
try:
    def capture(command, file):
        with (OUT / file).open("w", encoding="utf-8") as log:
            try:
                subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=30)
            except (OSError, subprocess.SubprocessError) as error:
                log.write(str(error) + "\n")
    capture(["nvidia-smi"], "nvidia-smi.txt")
    capture(["df", "-h", "/kaggle/working", "/tmp"], "disk.txt")
    (OUT / "os-release.txt").write_text(Path("/etc/os-release").read_text())
    memory = Path("/proc/meminfo").read_text().splitlines()
    (OUT / "ram.txt").write_text("\n".join(row for row in memory
                                           if row.startswith(("MemTotal:", "MemAvailable:"))) + "\n")
    SRC = stage_code(Path(CODE_DATASET_ROOT).resolve() if CODE_DATASET_ROOT else INPUT,
                     ROOT / "source", CODE_SHA)
    shutil.copyfile(SRC / CODE_MANIFEST, OUT / CODE_MANIFEST)
    shutil.copyfile(SRC / "GIT_STATE.json", OUT / "GIT_STATE.json")
    if not FAKE:
        probe = (
            "import json; from ai_interviewer.llm.offline import install_offline_guard; "
            "install_offline_guard(); import torch; "
            "print(json.dumps({'torch_version': torch.__version__, 'torch_cuda': torch.version.cuda}))"
        )
        with (OUT / "image-python.txt").open("w", encoding="utf-8") as log:
            subprocess.run([sys.executable, "-c", probe], cwd=SRC, stdout=log,
                           stderr=subprocess.STDOUT, timeout=120)
    ARTIFACTS = ROOT / "artifacts"
    verified_at = monotonic()
    ARTIFACTS_MANIFEST, artifact_hash = stage_artifacts(INPUT, ARTIFACT_DATASET_ROOTS, ARTIFACTS)
    MODELS_PRESENT = ARTIFACTS_MANIFEST["models"]
    shutil.copyfile(ARTIFACTS / ARTIFACT_MANIFEST, OUT / ARTIFACT_MANIFEST)
    SETUP_RESULT.update(artifact_manifest_sha256=artifact_hash, artifact_parts=ARTIFACTS_MANIFEST["parts"],
                        models=MODELS_PRESENT,
                        artifact_verification_seconds=monotonic() - verified_at,
                        artifact_bytes=sum(row["size"] for row in ARTIFACTS_MANIFEST["files"]))
    if FAKE:
        PYTHON = sys.executable
        SETUP_RESULT["install_route"] = "local-fake-skip"
    else:
        PYTHON = install_runtime(SRC, ARTIFACTS, ROOT, OUT, REGISTRY, EXPERIMENT,
                                 ARTIFACTS_MANIFEST["files"], SETUP_RESULT)
    SETUP_RESULT["ok"] = True
except Exception as error:
    SETUP_RESULT["error"] = str(error)
    (OUT / "setup-error.txt").write_text(traceback.format_exc())
    listing = []
    for path in sorted(INPUT.rglob("*"))[:4000]:
        relative = path.relative_to(INPUT)
        if len(relative.parts) <= 6:
            kind = "dir" if path.is_dir() else f"{path.stat().st_size}"
            listing.append(f"{kind:>14}  {relative.as_posix()}")
    (OUT / "input-listing.txt").write_text("\n".join(listing) + "\n")
finally:
    SETUP_RESULT["setup_seconds"] = monotonic() - setup_start
    SETUP_JSON.write_text(json.dumps(SETUP_RESULT, sort_keys=True, indent=2) + "\n")
print(SETUP_RESULT)
"""

DRIVER = r"""
def run_phase(name):
    if PHASE != name:
        return
    if not SETUP_RESULT["ok"]:
        print("Setup failed. Download the results zip for diagnostics.")
        return
    models = globals().get("FINALISTS", MODELS_PRESENT) if name == "full" else MODELS_PRESENT
    variants = REGISTRY.get("variants", {})
    if (not models or len(set(models)) != len(models)
            or any(variants.get(model, {}).get("model", model) not in MODELS_PRESENT for model in models)):
        raise ValueError("FINALISTS must be unique attached models or settings variants of them")
    command = [str(PYTHON), "-m", "tests.m1_model.run", "--kit", str(SRC / "vendor/starter-kit"),
               "--out", str(OUT / name), "--phase", name, "--artifacts", str(ARTIFACTS),
               "--setup", str(SETUP_JSON), "--models", ",".join(models)]
    if FAKE:
        command.append("--fake")
    with (OUT / (name + ".log")).open("w", encoding="utf-8") as log:
        exit_code = subprocess.run(command, cwd=SRC, stdout=log, stderr=subprocess.STDOUT).returncode
    (OUT / "phase-exit.json").write_text(json.dumps({"phase": name, "exit": exit_code}) + "\n")
    print(f"{name} phase exit {exit_code}. See {name}/summary.md or {name}.log.")
"""

ZIP = """
zip_path = shutil.make_archive(str(WORK / f"m1-results-{PHASE}-{STAMP}"), "zip", OUT)
print("Download", zip_path)
shutil.rmtree(ROOT)
"""

README = """
# M1 Kaggle handoff (wave A screen)

Twelve models in four download groups, plus one shared runtime part:

| Part | Contents | Download |
|---|---|---|
| `runtime` | CUDA 13 llama-cpp-python wheel, dependency wheels, source fallback, retrieval models | about 1.5 GB |
| `WA-1` | Mellum2.1 12B-A2.5B, Qwen3.5-9B | 13.8 GB |
| `WA-2` | Gemma 4 E4B, Jamba2-3B, Ministral 3 8B | 13.8 GB |
| `WA-3` | Qwen3-4B-2507 (M-A, baseline), Qwen3.5-4B (M-B), Seed-Coder-8B | 13.8 GB |
| `WA-4` | MiniCPM5-2B, Ministral 3 3B, Phi-4-mini, SmolLM3-3B | 13.7 GB |

## A. Fetch each part (CPU only, Internet On, no GPU quota)

1. Import `fetch_artifacts.ipynb`. Settings: accelerator **None**, **Internet On**.
2. In the last cell set `PART = "runtime"`, then **Save Version → Save & Run All**.
   Wait for `Verified … files`.
3. Open the saved version's **Output** tab, choose **New Dataset** from the folder
   `m1-artifacts-runtime`, keep it **private**, name it `ai-interviewer-m1-runtime`,
   and note the version.
4. Repeat steps 2–3 with `PART` set to `WA-1`, `WA-2`, `WA-3` and `WA-4`, naming the
   Datasets `ai-interviewer-m1-wa-1` … `ai-interviewer-m1-wa-4`. Each takes roughly
   15–40 minutes, depending on Kaggle's download speed.

## B. Upload the code

Upload `ai-interviewer-m1.tar.gz` from this folder as a **private** Dataset named
`ai-interviewer-m1-code` (keep the file as-is) and note its version.

## C. Screen one group at a time (Stage S)

1. Import `m1_measure_kaggle.ipynb`. With **Add Input**, attach exactly three Datasets:
   the code, the runtime, and **one** group (start with `WA-3`, which holds the baseline).
   Check that the version shown for each matches the one you noted.
2. Settings: **GPU T4 x2** and **Internet Off** before running anything. The notebook
   uses GPU 0 only and checks that exactly one T4 is visible to the measurement.
3. Leave `PHASE = "smoke"` and **Run All** (about 10–20 minutes). Download the
   `m1-results-smoke-*.zip` from Output. If setup failed, send that zip before going on.
4. Restart the session, set `PHASE = "stage_s"` in the first code cell, **Run All** again
   (about 25–50 minutes), and download the `m1-results-stage_s-*.zip`.
5. Remove the group input, attach the next group, and repeat 3–4 for every group.

`full` is for finalists only (Stage F). It runs every case and is not part of the screen.

Put every downloaded zip into `runs/m1-incoming/` in the repository.

Budget: the four groups take roughly 3 GPU-hours in total. The measurement installs the
wheel offline into a temporary venv (allow about 6 GB of free disk). If the wheel fails
to import, the notebook compiles llama.cpp for the T4 from the pinned source, which adds
10–20 minutes. Results zips hold logs and synthetic case data, no model weights.
"""


def build_package(out):
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    contents = dict(_files())
    contents["GIT_STATE.json"] = (json.dumps(_snapshot(), indent=2) + "\n").encode()
    manifest = {name: hashlib.sha256(data).hexdigest() for name, data in sorted(contents.items())}
    payload = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    contents[CODE_MANIFEST] = payload
    (out / CODE_MANIFEST).write_bytes(payload)
    archive_path = out / ARCHIVE
    with archive_path.open("wb") as stream, gzip.GzipFile(filename="", mode="wb", fileobj=stream, mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w") as archive:
            for name, data in sorted(contents.items()):
                info = tarfile.TarInfo(name)
                info.size = len(data)
                info.mode = 0o644
                archive.addfile(info, io.BytesIO(data))
    manifest_sha = hashlib.sha256(payload).hexdigest()
    (out / (ARCHIVE + ".sha256")).write_text(f"{sha256_file(archive_path)}  {ARCHIVE}\n")

    guard = (ROOT / "ai_interviewer/llm/offline.py").read_text().replace("from .config import RUNTIME\n", "")
    support = (HERE / "package_support.py").read_text()
    installer = (HERE / "install.py").read_text().replace("from .package_support import sha256_file\n", "")
    fetch = (HERE / "fetch.py").read_text()
    _notebook(out / "fetch_artifacts.ipynb", [
        ("markdown", FETCH_INTRO),
        ("code", _pins() + fetch),
        ("code", 'PART = "runtime"  # then "WA-1", "WA-2", "WA-3", "WA-4"\n'
                 'fetch_artifacts(Path(f"/kaggle/working/m1-artifacts-{PART}"), REGISTRY, EXPERIMENT, PART)'),
    ], "none")
    _notebook(out / "m1_measure_kaggle.ipynb", [
        ("markdown", MEASURE_INTRO),
        ("code", _pins() + guard + BOOTSTRAP),
        ("code", f"CODE_SHA = {manifest_sha!r}\n" + support + installer + SETUP),
        ("code", DRIVER),
        *[("code", f"run_phase({phase!r})") for phase in ("smoke", "full", "stage_s")],
        ("code", ZIP),
    ], "GPU")
    (out / "README.md").write_text(dedent(README).strip() + "\n", encoding="utf-8")
    print(f"Packaged {len(manifest)} files in {archive_path}")
    print(f"Code manifest SHA-256 {manifest_sha}")
    return out


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    build_package(parser.parse_args().out)


if __name__ == "__main__":
    main()
