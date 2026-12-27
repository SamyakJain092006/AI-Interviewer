"""Build private Kaggle notebooks for the prompt-fix measurement (skeptic prompt, claim check).

Reuses the Test 2b notebooks (setup cells copied verbatim from M1b). The staged code is the
code-10 dataset; prompts.py, config.py and models.json are overlaid with the working-tree copies,
which differ from code-10 only by the added skeptic modes and variants (checked by sha below).
Cases: the 60 Test 2b cases plus the 72 clean Test 2 template cases (from the M1b Granite run).
"""
import base64
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(".")
OUT = ROOT / "runs/prompt-fixes"
T2 = "runs/m1-results/ai-interviewer-m1-measure-wb-3-m1b-v1/full/cases.json"
clean = {json.loads(l)["case_id"] for l in open("runs/test2-labelling/test2-template.jsonl")}
t2 = [c for c in json.loads(Path(T2).read_text()) if c["id"] in clean]
assert len(t2) == 72
cases = [json.loads(l) for l in open("runs/test2b/cases.jsonl") if l.strip()]
assert len(cases) == 60
OUT.mkdir(parents=True, exist_ok=True)
case_path = OUT / "cases.jsonl"
case_path.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases + t2))

PLAN = {
    "granite": ("runs/test2b/kaggle/ai-interviewer-test2b-granite", "samyakjain092006",
                ["granite4.2-3b--c", "granite4.2-3b--skeptic"], "granite4.2-3b--c"),
    "mellum": ("runs/test2b/kaggle/ai-interviewer-test2b-mellum", "second-account",
               ["mellum2.1-12b-a2.5b--after-data", "mellum2.1-12b-a2.5b--skeptic",
                "mellum2.1-12b-a2.5b--after-data-skeptic"], "mellum2.1-12b-a2.5b--c"),
}
OVERLAY = ["ai_interviewer/llm/prompts.py", "ai_interviewer/llm/config.py", "ai_interviewer/llm/models.json",
           "tests/test2b/run_test2b.py", "tests/test2b/claim_check.py"]
blob = lambda p: base64.b64encode(gzip.compress(Path(p).read_bytes(), mtime=0)).decode()
RUN = '''import base64, gzip, subprocess, json
T2B = SRC / "tests/test2b"
T2B.mkdir(exist_ok=True)
(T2B / "__init__.py").write_text("")
for name, data in OVERLAY.items():
    (SRC / name).write_bytes(gzip.decompress(base64.b64decode(data)))
CASES = OUT / "fix-cases.jsonl"
CASES.write_bytes(gzip.decompress(base64.b64decode(CASES_B64)))
codes = {}
if SETUP_RESULT["ok"]:
    for phase, module, models in (("prompt", "tests.test2b.run_test2b", FINALISTS),
                                  ("claim", "tests.test2b.claim_check", [CLAIM_MODEL])):
        command = [str(PYTHON), "-m", module, "--cases", str(CASES), "--out", str(OUT / "fixes"),
                   "--artifacts", str(ARTIFACTS), "--models", ",".join(models)]
        with (OUT / f"{phase}.log").open("w") as log:
            codes[phase] = subprocess.run(command, cwd=SRC, stdout=log, stderr=subprocess.STDOUT).returncode
        print(phase, "exit", codes[phase])
        print((OUT / f"{phase}.log").read_text()[-2000:])
    (OUT / "phase-exit.json").write_text(json.dumps({"phase": "prompt-fixes", "exit": codes}) + "\\n")
else:
    print("setup failed", SETUP_RESULT)
'''
for name, (source, owner, models, claim_model) in PLAN.items():
    nb = json.loads((ROOT / source / "notebook.ipynb").read_text())
    old_meta = json.loads((ROOT / source / "kernel-metadata.json").read_text())
    cells = nb["cells"]
    head = "".join(cells[0]["source"])
    lines = [l for l in head.splitlines() if not l.startswith(("FINALISTS", "RUNNER", "CASES_B64"))]
    lines.append(f"FINALISTS = {models!r}")
    lines.append(f"CLAIM_MODEL = {claim_model!r}")
    lines.append(f"OVERLAY = {dict((p, blob(p)) for p in OVERLAY)!r}")
    lines.append(f"CASES_B64 = {blob(case_path)!r}")
    cells[0]["source"] = "\n".join(lines) + "\n"
    cells[1]["source"] = "# Prompt fixes (private): skeptic prompt and claim check on Test 2b + Test 2\nSetup cells copied from the M1b measurement notebook.\n"
    assert "make_archive" in "".join(cells[5]["source"])
    cells[5]["source"] = "".join(cells[5]["source"]).replace("test2b-results-", "fixes-results-")
    cells[4] = {**cells[4], "source": RUN, "outputs": [], "execution_count": None}
    slug = f"ai-interviewer-fixes-{name}"
    out = OUT / "kaggle" / slug
    out.mkdir(parents=True, exist_ok=True)
    (out / "notebook.ipynb").write_text(json.dumps(nb, indent=1))
    meta = {**old_meta, "id": f"{owner}/{slug}", "title": slug, "is_private": True,
            "enable_internet": False, "enable_gpu": True}
    (out / "kernel-metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(out, meta["kernel_sources"], meta["dataset_sources"])
print("cases", len(cases) + len(t2), hashlib.sha256(case_path.read_bytes()).hexdigest())
for p in OVERLAY:
    print(p, hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16])
