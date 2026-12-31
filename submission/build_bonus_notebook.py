"""Build the separate notebook of the bonus feature. Usage: python3 submission/build_bonus_notebook.py

Writes runs/submission/bonus (notebook and metadata). Uploads nothing. The notebook needs Internet On and no GPU, and has nothing to do with
the interview notebook. The GitHub token is a Kaggle secret of the person who runs it; it is never in this file, the notebook or its output.
"""

import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "runs/submission/bonus"

INTRO = """# From a job description to people whose public code shows it

Bonus feature of the AI Interviewer. It runs on its own, needs **Internet On** and no GPU.

1. **Reads the job description.** Too vague: it refuses, says why and asks one question. Otherwise it lists must-haves and nice-to-haves, each with the sentence it comes from.
2. **Searches public GitHub** for people whose own setting "Available for hire" is on.
3. **Verifies each one:** only lines count that GitHub links to that account, in a project that is mostly their own. Every requirement gets a file, a line and a commit, or stays open.

**Before the first run:** Add-ons → Secrets → add `BONUS_GITHUB_TOKEN`, a fine-grained GitHub token with read access to public repositories only. Without it, the last cell shows the same pipeline on made-up accounts.

**What it never does:** it contacts nobody, stores no e-mail address, does not run anybody's code and does not rank by stars or followers. "Available for hire" is not consent to this tool, so names and links stay hidden unless you set `SHOW_NAMES = True`. Keep the output private then.
"""

STAGE = '''import base64, gzip, hashlib, io, os, sys, tarfile, tempfile
from pathlib import Path

CODE_SHA = {sha!r}
CODE = {code!r}
data = gzip.decompress(base64.b64decode(CODE))
if hashlib.sha256(data).hexdigest() != CODE_SHA:
    raise ValueError("the attached code differs from its pin")
ROOT = Path(tempfile.mkdtemp(prefix="bonus-"))
with tarfile.open(fileobj=io.BytesIO(data)) as bundle:
    bundle.extractall(ROOT, filter="data")
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
for name in [name for name in sys.modules if name == "tests" or name.startswith("tests.")]:   # Kaggle has a package with this name
    del sys.modules[name]
from tests.bonus import score
print("Self-check on 50 made-up cases:", "passed" if score.main() == 0 else "FAILED")
'''

JOB = '''JOB = """Backend developer

Requirements
- Python
- Experience with FastAPI or Flask
- PostgreSQL

Nice to have
- Docker
- Redis"""
SHOW_NAMES = False   # True shows accounts and links. Keep the notebook private then.
'''

RUN = '''from bonus.show import run_and_show
run_and_show(JOB, show_names=SHOW_NAMES)
'''


def code():
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as archive:
        for path in sorted([ROOT / "tests/__init__.py", *(ROOT / "bonus").glob("*.py"), ROOT / "bonus/vocabulary.json", *(ROOT / "ai_interviewer").glob("*.py"), *(ROOT / "tests/bonus").glob("*.py"),
                            *(ROOT / "tests/bonus/data").glob("*.json")]):
            info = tarfile.TarInfo(path.relative_to(ROOT).as_posix())
            info.size = path.stat().st_size
            archive.addfile(info, io.BytesIO(path.read_bytes()))
    data = raw.getvalue()
    return hashlib.sha256(data).hexdigest(), base64.b64encode(gzip.compress(data, mtime=0)).decode()


def main():
    sha, packed = code()
    cells = [("markdown", INTRO), ("code", STAGE.format(sha=sha, code=packed)), ("code", JOB), ("code", RUN)]
    for kind, text in cells:
        if kind == "code":
            compile(text, "cell", "exec")
    notebook = {"cells": [{"cell_type": kind, "metadata": {}, "source": text.splitlines(keepends=True), **({"outputs": [], "execution_count": None} if kind == "code" else {})}
                          for kind, text in cells],
                "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 4}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "notebook.ipynb").write_text(json.dumps(notebook, indent=1) + "\n")
    (OUT / "kernel-metadata.json").write_text(json.dumps({
        "id": "samyakjain092006/ai-interviewer-bonus", "title": "ai-interviewer-bonus", "code_file": "notebook.ipynb", "language": "python", "kernel_type": "notebook",
        "is_private": True, "enable_gpu": False, "enable_tpu": False, "enable_internet": True, "dataset_sources": [], "competition_sources": [], "kernel_sources": []}, indent=2) + "\n")
    print("code", sha[:12], len(packed) // 1024, "KB")


if __name__ == "__main__":
    main()
