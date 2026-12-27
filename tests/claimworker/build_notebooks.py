"""Build private Kaggle notebooks measuring the shipped ClaimWorker (reuses the prompt-fix notebooks)."""
import base64, gzip, hashlib, json
from pathlib import Path

OUT = Path("runs/claimworker")
CASES = Path("runs/prompt-fixes/cases.jsonl")          # 60 Test 2b + 72 Test 2 cases
PLAN = {"granite": ("runs/prompt-fixes/kaggle/ai-interviewer-fixes-granite", "samyakjain092006", "granite4.2-3b--c"),
        "mellum": ("runs/prompt-fixes/kaggle/ai-interviewer-fixes-mellum", "second-account", "mellum2.1-12b-a2.5b--c")}
OVERLAY = ["ai_interviewer/interviewer.py", "ai_interviewer/llm/schemas.py", "ai_interviewer/llm/worker.py",
           "ai_interviewer/llm/claim.py", "ai_interviewer/llm/prompts.py", "ai_interviewer/llm/config.py",
           "ai_interviewer/llm/models.json", "tests/claimworker/__init__.py", "tests/claimworker/run_claimworker.py"]
blob = lambda p: base64.b64encode(gzip.compress(Path(p).read_bytes(), mtime=0)).decode()
RUN = '''import base64, gzip, subprocess, json
(SRC / "tests/claimworker").mkdir(parents=True, exist_ok=True)
for name, data in OVERLAY.items():
    (SRC / name).write_bytes(gzip.decompress(base64.b64decode(data)))
CASES = OUT / "claim-cases.jsonl"
CASES.write_bytes(gzip.decompress(base64.b64decode(CASES_B64)))
code = None
if SETUP_RESULT["ok"]:
    command = [str(PYTHON), "-m", "tests.claimworker.run_claimworker", "--cases", str(CASES),
               "--out", str(OUT / "fixes"), "--artifacts", str(ARTIFACTS), "--models", CLAIM_MODEL]
    with (OUT / "claimworker.log").open("w") as log:
        code = subprocess.run(command, cwd=SRC, stdout=log, stderr=subprocess.STDOUT).returncode
    print("exit", code); print((OUT / "claimworker.log").read_text()[-2000:])
else:
    print("setup failed", SETUP_RESULT)
(OUT / "phase-exit.json").write_text(json.dumps({"phase": "claimworker", "exit": code}) + "\\n")
'''
for name, (source, owner, model) in PLAN.items():
    nb = json.loads(Path(source, "notebook.ipynb").read_text())
    meta = json.loads(Path(source, "kernel-metadata.json").read_text())
    cells = nb["cells"]
    lines = [l for l in "".join(cells[0]["source"]).splitlines()
             if not l.startswith(("FINALISTS", "CLAIM_MODEL", "OVERLAY", "CASES_B64", "RUNNER"))]
    lines += [f"FINALISTS = []", f"CLAIM_MODEL = {model!r}",
              f"OVERLAY = {dict((p, blob(p)) for p in OVERLAY)!r}", f"CASES_B64 = {blob(CASES)!r}"]
    cells[0]["source"] = "\n".join(lines) + "\n"
    cells[1]["source"] = "# ClaimWorker measurement (private)\nSetup cells copied from the M1b measurement notebook.\n"
    cells[4] = {**cells[4], "source": RUN, "outputs": [], "execution_count": None}
    cells[5]["source"] = "".join(cells[5]["source"]).replace("fixes-results-", "claimworker-results-")
    slug = f"ai-interviewer-claimworker-{name}"
    out = OUT / "kaggle" / slug
    out.mkdir(parents=True, exist_ok=True)
    (out / "notebook.ipynb").write_text(json.dumps(nb, indent=1))
    meta = {**meta, "id": f"{owner}/{slug}", "title": slug, "is_private": True, "enable_internet": False, "enable_gpu": True}
    (out / "kernel-metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(out, meta["dataset_sources"], meta["kernel_sources"])
for p in OVERLAY:
    print(p, hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16])
