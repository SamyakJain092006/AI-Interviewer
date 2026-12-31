"""One private try-out notebook and one private dataset for each candidate folder made with make_candidate.py.

Usage: python3 submission/build_candidate_notebooks.py CANDIDATE_FOLDER [CANDIDATE_FOLDER ...]
Run submission/build_notebook.py first: these notebooks are copies of its try-out notebook with other settings.
Writes runs/submission/candidate-NAME (dataset) and runs/submission/try-NAME (notebook). Uploads nothing.
"""

import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "runs/submission"
sys.path.insert(0, str(HERE.parent / "vendor/starter-kit"))
from harness.candidate import validate_candidate_folder

SETTINGS = '''MODE = "ai_only"     # "ai_only": the system interviews you. "copilot": an interviewer can change the questions.

# Unpack the attached candidate: resume, job description and Git history.
import tarfile
CANDIDATE_SHA = {sha!r}
found = [path for path in INPUT.rglob("candidate.bin") if sha256_file(path) == CANDIDATE_SHA]
if not found:
    raise RuntimeError("Add the private dataset {dataset} under Input on the right, then run this cell again.")
folder = ROOT / "candidate" / {name!r}
if not folder.exists():
    folder.mkdir(parents=True)
    with tarfile.open(found[0], "r:gz") as bundle:
        bundle.extractall(folder, filter="data")
os.environ["HARNESS_CANDIDATE"] = str(folder)
os.environ["HARNESS_MODE"] = MODE
print("Candidate folder ready:", folder)
'''


# What the guide says about the scoring of the model that build_notebook.py was run with.
GUIDE = {
    "glm4-9b-0414": {"trial": "", "mark": "40", "rates":
                     "In the last test the system confirmed about 85 of 100 right answers, but only about 43 of 100 that were mostly right with one wrong "
                     "detail. One wrong detail can still bring correctness close to 0."},
    "qwen3.5-9b": {"trial": "- The model is Qwen 3.5 9B and grades the main idea of an answer. This is version 2.4: it grades like version 2.2, and its questions ask for everything that is graded.\n",
                   "mark": "68", "rates":
                   "On six projects that were never used before, version 2 of 28 December confirmed 78 of 100 right written answers, 38 of 100 that were mostly right with one wrong "
                   "detail, and 1 of 100 wrong ones. Quick spoken answers score lower: in three practice sessions it confirmed 10 of 18 right ones."},
}


def pack(folder):
    """The same folder always gives the same bytes."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as archive:
        for path in sorted(path for path in folder.rglob("*") if path.is_file()):
            info = tarfile.TarInfo(path.relative_to(folder).as_posix())
            info.size = path.stat().st_size
            archive.addfile(info, io.BytesIO(path.read_bytes()))
    return gzip.compress(raw.getvalue(), mtime=0)


def main(*folders):
    notebook = json.loads((OUT / "try/notebook.ipynb").read_text())
    metadata = json.loads((OUT / "try/kernel-metadata.json").read_text())
    guide = (HERE / "candidate_guide.md").read_text()
    for name, text in GUIDE[os.environ.get("AI_INTERVIEWER_BUILD_MODEL", "qwen3.5-9b")].items():
        guide = guide.replace("{" + name + "}", text)
    for folder in map(Path, folders):
        problems = validate_candidate_folder(str(folder))
        if problems:
            raise SystemExit("\n".join(problems))
        name = folder.name
        dataset, slug = f"ai-interviewer-candidate-{name}", f"ai-interviewer-try-{name}"
        data = OUT / f"candidate-{name}"
        data.mkdir(exist_ok=True)
        packed = pack(folder)
        (data / "candidate.bin").write_bytes(packed)
        (data / "dataset-metadata.json").write_text(json.dumps({
            "id": f"samyakjain092006/{dataset}", "title": dataset, "licenses": [{"name": "other"}]}) + "\n")
        repos = [repo["name"] for repo in json.loads((folder / "candidate.json").read_text())["repos"]]
        texts = {"markdown": guide.replace("{repos}", ", ".join(f"`{repo}`" for repo in repos)),
                 "code": SETTINGS.format(sha=hashlib.sha256(packed).hexdigest(), dataset=dataset, name=name)}
        compile(texts["code"], "settings", "exec")
        cells = json.loads(json.dumps(notebook["cells"]))
        assert "HARNESS_CANDIDATE" in "".join(cells[-2]["source"]) and cells[-3]["cell_type"] == "markdown"
        cells[-3]["source"] = texts["markdown"].splitlines(keepends=True)
        cells[-2]["source"] = texts["code"].splitlines(keepends=True)
        target = OUT / f"try-{name}"
        target.mkdir(exist_ok=True)
        (target / "notebook.ipynb").write_text(json.dumps({**notebook, "cells": cells}, indent=1) + "\n")
        (target / "kernel-metadata.json").write_text(json.dumps({
            **metadata, "id": f"samyakjain092006/{slug}", "title": slug, "is_private": True, "enable_internet": False,
            "dataset_sources": [*metadata["dataset_sources"], f"samyakjain092006/{dataset}"]}, indent=2) + "\n")
        print(name, len(packed) // 1024, "KB", ", ".join(repos))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
