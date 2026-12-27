"""Build the private, offline T4 notebook for the held-out claim prompt comparison."""
import ast
import base64
import gzip
import hashlib
import json
from pathlib import Path


BASE = Path("runs/heldout/kaggle/ai-interviewer-heldout-granite")
CASES = Path("runs/heldout/cases.jsonl")
SLUG = "ai-interviewer-heldout-variants"
OUT = Path("runs/heldout-variants/kaggle") / SLUG
UPDATES = (
    "ai_interviewer/llm/claim.py",
    "tests/claimworker/run_adapter.py",
)
RUN = '''import base64, gzip, subprocess, json

code = None
if SETUP_RESULT["ok"]:
    for name, data in OVERLAY.items():
        target = SRC / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(gzip.decompress(base64.b64decode(data)))
    CASES = OUT / "claim-cases.jsonl"
    CASES.write_bytes(gzip.decompress(base64.b64decode(CASES_B64)))
    command = [str(PYTHON), "-m", "tests.claimworker.run_adapter", "--cases", str(CASES),
               "--out", str(OUT / "variants"), "--artifacts", str(ARTIFACTS), "--variants"]
    with (OUT / "claimworker.log").open("w") as log:
        code = subprocess.run(command, cwd=SRC, stdout=log, stderr=subprocess.STDOUT).returncode
    print("exit", code)
    print((OUT / "claimworker.log").read_text()[-2000:])
else:
    print("setup failed", SETUP_RESULT)
(OUT / "phase-exit.json").write_text(json.dumps({"phase": "heldout-variants", "exit": code}) + "\\n")
'''


def blob(data):
    return base64.b64encode(gzip.compress(data, mtime=0)).decode("ascii")


def main():
    notebook = json.loads((BASE / "notebook.ipynb").read_text(encoding="utf-8"))
    metadata = json.loads((BASE / "kernel-metadata.json").read_text(encoding="utf-8"))
    cells = notebook["cells"]
    lines = "".join(cells[0]["source"]).splitlines()
    existing_overlay = next(line for line in lines if line.startswith("OVERLAY = "))
    overlay = ast.literal_eval(existing_overlay.removeprefix("OVERLAY = "))
    # Reuse the previously measured adapter snapshot for every non-experimental file.
    for path in UPDATES:
        data = Path(path).read_bytes()
        overlay[path] = blob(data)
        print(path, hashlib.sha256(data).hexdigest())
    lines = [line for line in lines if not line.startswith(("OVERLAY = ", "CASES_B64 = "))]
    lines += [f"OVERLAY = {overlay!r}", f"CASES_B64 = {blob(CASES.read_bytes())!r}"]
    cells[0]["source"] = "\n".join(lines) + "\n"
    cells[1]["source"] = "# Held-out ClaimWorker variants\nCompare whole, focus and focus_strict in one T4 session.\n"
    cells[4]["source"] = RUN
    cells[5]["source"] = "".join(cells[5]["source"]).replace("heldout-results-", "heldout-variants-results-")
    for cell in cells:
        if cell["cell_type"] == "code":
            cell.update(outputs=[], execution_count=None)
    owner = metadata["id"].split("/", 1)[0]
    metadata.update(id=f"{owner}/{SLUG}", title=SLUG,
                    is_private=True, enable_gpu=True, enable_internet=False)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "notebook.ipynb").write_text(json.dumps(notebook, indent=1) + "\n", encoding="utf-8")
    (OUT / "kernel-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(OUT, metadata["dataset_sources"], metadata["kernel_sources"])


if __name__ == "__main__":
    main()
