"""Build private Test 2b Kaggle notebooks from the M1b measurement notebooks.

Setup cells (code staging, artifact verification, pinned wheel install) are copied verbatim;
only the run cell is new. Cases and the runner are embedded (private kernels only).
"""
import base64
import gzip
import json
from pathlib import Path

ROOT = Path(".")
PLAN = {
    "granite": ("runs/kaggle-cli/ai-interviewer-m1-measure-wb-3-m1b", "samyakjain092006",
                ["granite4.2-3b--c", "granite4.2-3b--fa", "granite4.2-3b--strict"]),
    "mellum": ("runs/kaggle-cli-second/ai-interviewer-m1-measure-wa-1-m1b", "second-account",
               ["mellum2.1-12b-a2.5b--c", "mellum2.1-12b-a2.5b--after-data", "mellum2.1-12b-a2.5b--fewshot2"]),
}
blob = lambda p: base64.b64encode(gzip.compress(Path(p).read_bytes(), mtime=0)).decode()
RUN = '''import base64, gzip, subprocess, json
T2B = SRC / "tests/test2b"
T2B.mkdir(exist_ok=True)
(T2B / "__init__.py").write_text("")
(T2B / "run_test2b.py").write_bytes(gzip.decompress(base64.b64decode(RUNNER)))
CASES = OUT / "test2b-cases.jsonl"
CASES.write_bytes(gzip.decompress(base64.b64decode(CASES_B64)))
if SETUP_RESULT["ok"]:
    command = [str(PYTHON), "-m", "tests.test2b.run_test2b", "--cases", str(CASES),
               "--out", str(OUT / "test2b"), "--artifacts", str(ARTIFACTS), "--models", ",".join(FINALISTS)]
    with (OUT / "test2b.log").open("w") as log:
        code = subprocess.run(command, cwd=SRC, stdout=log, stderr=subprocess.STDOUT).returncode
    (OUT / "phase-exit.json").write_text(json.dumps({"phase": "test2b", "exit": code}) + "\\n")
    print("test2b exit", code)
    print((OUT / "test2b.log").read_text()[-3000:])
else:
    print("setup failed", SETUP_RESULT)
'''
for name, (source, owner, models) in PLAN.items():
    nb = json.loads((ROOT / source / "notebook.ipynb").read_text())
    old_meta = json.loads((ROOT / source / "kernel-metadata.json").read_text())
    cells = nb["cells"]
    head = "".join(cells[0]["source"])
    assert head.startswith("PHASE = 'full'") and "FINALISTS" in head
    lines = [l for l in head.splitlines() if not l.startswith("FINALISTS")]
    lines.append(f"FINALISTS = {models!r}")
    lines.append(f"RUNNER = {blob('tests/test2b/run_test2b.py')!r}")
    lines.append(f"CASES_B64 = {blob('runs/test2b/cases.jsonl')!r}")
    cells[0]["source"] = "\n".join(lines) + "\n"
    cells[1]["source"] = "# Test 2b (private): SWE-QA option judging\nSetup cells copied from the M1b measurement notebook.\n"
    zip_cell = cells[8]
    assert "make_archive" in "".join(zip_cell["source"])
    "".join(zip_cell["source"])
    zip_cell["source"] = "".join(zip_cell["source"]).replace("m1-results-", "test2b-results-")
    run_cell = {**cells[4], "source": RUN, "outputs": [], "execution_count": None}
    nb["cells"] = cells[:4] + [run_cell, zip_cell]
    slug = f"ai-interviewer-test2b-{name}"
    out = ROOT / "runs/test2b/kaggle" / slug
    out.mkdir(parents=True, exist_ok=True)
    (out / "notebook.ipynb").write_text(json.dumps(nb, indent=1))
    meta = {**old_meta, "id": f"{owner}/{slug}", "title": slug, "is_private": True,
            "enable_internet": False, "enable_gpu": True}
    (out / "kernel-metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(out, meta["kernel_sources"], meta["dataset_sources"])
