"""Build the submission notebook: pinned setup, MyCopilot, and the last cell the harness requires."""
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path

here = Path(__file__).resolve().parent
# The judge model and the pinned part of the attached inputs that holds it. AI_INTERVIEWER_BUILD_MODEL builds with another one.
MODEL = os.environ.get("AI_INTERVIEWER_BUILD_MODEL", "qwen3.5-9b")
PART, FETCH, PART_SHA = {
    "glm4-9b-0414": ("WB-2", "wb-2", "24675b07dc7596576233da4afa445680bced9bba754ee7cbc952f157a7ab5134"),
    "qwen3.5-9b": ("WA-1", "wa-1", "75b02c8c1c19f7b090cbe376c4b5e9774c9dd2437dae027418f344ff82afd7b6"),
}[MODEL]
out = here.parent / "runs/submission"
out.mkdir(parents=True, exist_ok=True)
# The measured setup cells: pinned runtime, hash checks and offline guard.
reference = here / "base"
notebook = json.loads((reference / "notebook.ipynb").read_text())
metadata = json.loads((reference / "kernel-metadata.json").read_text())
cells = notebook["cells"]
overlay = {}
manifest = {}
for path in sorted((here.parent / "ai_interviewer").rglob("*")):
    if not path.is_file() or path.suffix not in {".py", ".json", ".toml", ".txt"} or "__pycache__" in path.parts:
        continue
    payload = path.read_bytes()
    manifest[path.relative_to(here.parent).as_posix()] = hashlib.sha256(payload).hexdigest()
    overlay[path.relative_to(here.parent).as_posix()] = base64.b64encode(gzip.compress(payload, mtime=0)).decode()
manifest_text = json.dumps(manifest, sort_keys=True, indent=2) + "\n"
manifest_sha = hashlib.sha256(manifest_text.encode()).hexdigest()
(out / "adapter-manifest.json").write_text(manifest_text)

def set_cell(index, source):
    cells[index]["source"] = source.splitlines(keepends=True)
    if cells[index]["cell_type"] == "code":
        cells[index].update(outputs=[], execution_count=None)

configuration = "\n".join(
    line for line in "".join(cells[0]["source"]).splitlines()
    if not line.startswith(("FINALISTS", "CLAIM_MODEL", "OVERLAY", "CASES_B64", "RUNNER"))
)
guard = "".join(cells[2]["source"])
# Keep the network guard's names alive while Python shuts down.
assert guard.count("def audit(event, args):") == 1
guard = guard.replace("def audit(event, args):", "def audit(event, args, _SOCKET_EVENTS=_SOCKET_EVENTS, socket=socket):")
set_cell(0, configuration + "\n\n" + guard)
set_cell(1, """# AI Interviewer
Settings: GPU T4, Internet Off, the attached inputs at their pinned versions.

The next cell installs the pinned runtime and checks every attached file against its SHA-256. The cell after it defines `MyCopilot`. The last cell runs one interview, or the ranking, from the harness environment variables: `HARNESS_CANDIDATE`, `HARNESS_SCRIPT`, `HARNESS_MODE`, `HARNESS_OUT`, `HARNESS_JOB_DESCRIPTION` and `HARNESS_RANK_RUNS`. With no script set, the interview is interactive and you type the answers.
""")
setup = "".join(cells[3]["source"])
setup = setup[:setup.index("from time import monotonic\nimport traceback")]
set_cell(3, setup + f"""
import base64
import gzip
from time import monotonic

OVERLAY = {overlay!r}
ADAPTER_MANIFEST = {manifest_text!r}
ADAPTER_SHA = {manifest_sha!r}
SRC = stage_code(Path(CODE_DATASET_ROOT).resolve() if CODE_DATASET_ROOT else INPUT,
                 ROOT / "source", CODE_SHA)
for name, compressed in OVERLAY.items():
    target = SRC.joinpath(*safe_name(name).parts)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(gzip.decompress(base64.b64decode(compressed)))
    _checked_file(SRC, name, json.loads(ADAPTER_MANIFEST)[name])
actual = {{path.relative_to(SRC).as_posix() for path in (SRC / "ai_interviewer").rglob("*")
          if path.is_file() and path.suffix in {{".py", ".json", ".toml", ".txt"}}
          and "__pycache__" not in path.parts}}
if actual != set(read_manifest(ADAPTER_MANIFEST.encode(), ADAPTER_SHA)):
    raise ValueError("staged adapter differs from the current manifest")
(OUT / "adapter-manifest.json").write_text(ADAPTER_MANIFEST)
status = {{"code_manifest_sha256": CODE_SHA, "adapter_manifest_sha256": ADAPTER_SHA}}
ARTIFACTS = ROOT / "artifacts"
PYTHON = sys.executable
setup_error = None
started = monotonic()
try:
    artifacts, _ = stage_artifacts(INPUT, ARTIFACT_DATASET_ROOTS, ARTIFACTS)
    expected = {{
        "runtime": "5f3cf18be6297af8995c2afeb8e4f0b66b4e49235db0af435839f4081895c4bf",
        "{PART}": "{PART_SHA}",
    }}
    actual = {{part["part"]: part["manifest_sha256"] for part in artifacts["parts"]}}
    status["artifacts"] = actual
    if actual != expected:
        raise ValueError("attached model or runtime manifest differs from its pin")
    PYTHON = install_runtime(SRC, ARTIFACTS, ROOT, OUT, REGISTRY, EXPERIMENT,
                             artifacts["files"], status)
except Exception as error:
    setup_error = f"{{type(error).__name__}}: {{error}}"
    print("model_error", setup_error, flush=True)
try:
    # Every file above was hashed. Pass that on, so that no interview hashes the 6 GB model again.
    if setup_error is None:
        sys.path.insert(0, str(SRC))
        from ai_interviewer.llm.config import CHECKED_ENV, MODELS, file_state, model_folder
        pin = MODELS["{MODEL}"]
        os.environ[CHECKED_ENV] = file_state(model_folder(ARTIFACTS, "{MODEL}") / pin["gguf"], pin["gguf_sha256"])
except Exception as error:   # each interview then hashes the model itself
    print("model check not passed on:", error)
status.update(model_error=setup_error, setup_seconds=monotonic() - started)
(OUT / "setup.json").write_text(json.dumps(status, indent=2) + "\\n")
""")
set_cell(4, (here / "copilot_cell.py").read_text().replace("glm4-9b-0414", MODEL))
# The harness requires this cell to be exactly these two lines.
set_cell(5, "from harness import run\nrun(MyCopilot())")
del cells[2]
del cells[5:]
for cell in cells:
    cell["source"] = [line.replace("'samyakjain092006/ai-interviewer-m1-fetch-wb-3': 1",
                                   f"'samyakjain092006/ai-interviewer-m1-fetch-{FETCH}': 1")
                      for line in cell["source"]]
metadata["kernel_sources"] = [s.replace("fetch-wb-3", f"fetch-{FETCH}") for s in metadata["kernel_sources"]]
metadata.update(is_private=True, enable_gpu=True, enable_internet=False)


def write(folder, slug, **extra):
    folder.mkdir(exist_ok=True)
    for index, cell in enumerate(cells):
        if cell["cell_type"] == "code":
            compile("".join(cell["source"]), f"cell {index}", "exec")
    (folder / "notebook.ipynb").write_text(json.dumps(notebook, indent=1) + "\n")
    (folder / "kernel-metadata.json").write_text(json.dumps(
        dict(metadata, id=f"samyakjain092006/{slug}", title=slug, **extra), indent=2) + "\n")


write(out / "submission", "ai-interviewer-final")
# For trying the system by hand. Saved without a GPU so it needs no queue; switch the T4 on in the editor.
last = cells.pop()
RESULTS = {   # as in GUIDE of build_candidate_notebooks.py
    "glm4-9b-0414": {"trial": "", "mark": "40", "rates": "On test answers to the new questions the judge confirmed 85% of right answers, 43% of mostly right ones with "
                     "one wrong detail, 4% of partly right and 4% of wrong ones. One wrong detail can still bring correctness close to 0."},
    "qwen3.5-9b": {"trial": "The model is Qwen 3.5 9B and grades the main idea of an answer. ",
                   "mark": "68", "rates": "On six projects that were never used before, version 2 of the judge confirmed 78% of right answers, 38% of mostly right ones with one wrong detail, "
                   "4% of partly right and 1% of wrong ones. Short spoken answers are confirmed less often than these written ones."},
}[MODEL]
guide = (here / "try_guide.md").read_text()
for name, text in RESULTS.items():
    guide = guide.replace("{" + name + "}", text)
cells.append({"cell_type": "markdown", "metadata": {}, "source": guide.splitlines(keepends=True)})
cells.append({"cell_type": "code", "metadata": {}, "outputs": [], "execution_count": None,
              "source": (here / "try_cell.py").read_text().replace("glm4-9b-0414", MODEL).splitlines(keepends=True)})
cells.append(last)
write(out / "try", "ai-interviewer-try", enable_gpu=False)
if not (out / "cases.sha256").exists():   # the notebooks below run our own tests on a data set that is not in the repository
    print(manifest_sha)
    raise SystemExit
del cells[4:6]
# The same setup and class, then a driver that sets only the harness environment variables.
set_cell(4, f"CASES_SHA = {(out / 'cases.sha256').read_text()!r}\n" + (here / "verify_cell.py").read_text().replace("glm4-9b-0414", MODEL))
write(out / "verify", "ai-interviewer-verify",
      dataset_sources=[*metadata["dataset_sources"], "samyakjain092006/ai-interviewer-test-cases-2"])
set_cell(4, f"CASES_SHA = {(out / 'cases.sha256').read_text()!r}\n" + (here / "lab_cell.py").read_text().replace("glm4-9b-0414", MODEL))
write(out / "lab", "ai-interviewer-lab",
      dataset_sources=[*metadata["dataset_sources"], "samyakjain092006/ai-interviewer-test-cases-2"])
set_cell(4, f"CASES_SHA = {(out / 'cases.sha256').read_text()!r}\n" + (here / "speed_cell.py").read_text().replace("glm4-9b-0414", MODEL))
write(out / "speed", "ai-interviewer-speed",
      dataset_sources=[*metadata["dataset_sources"], "samyakjain092006/ai-interviewer-test-cases-2"])
set_cell(4, f"CASES_SHA = {(out / 'cases.sha256').read_text()!r}\n" + (here / "views_cell.py").read_text().replace("glm4-9b-0414", MODEL))
write(out / "views", "ai-interviewer-views",
      dataset_sources=[*metadata["dataset_sources"], "samyakjain092006/ai-interviewer-test-cases-2"])
print(manifest_sha)
