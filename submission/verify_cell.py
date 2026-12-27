# Verification only. The submission notebook has the cells above and its own last cell.
import contextlib
import io
import tarfile
import threading
from time import sleep, monotonic
import traceback

import harness
from harness import run

TESTS = ROOT / "tests"
TESTS.mkdir()
archive = next(path for path in INPUT.rglob("test-cases.bin"))
if sha256_file(archive) != CASES_SHA:
    raise ValueError("the attached test cases differ from their pin")
with tarfile.open(archive, "r:gz") as bundle:
    bundle.extractall(TESTS, filter="data")
RESULTS = OUT / "verify"
RESULTS.mkdir()
gpu_probe = shutil.which("nvidia-smi")
peaks = {}


def tree_rss(pid):
    proc = Path("/proc") / str(pid)
    try:
        own = next((int(line.split()[1]) for line in (proc / "status").read_text().splitlines()
                    if line.startswith("VmRSS:")), 0)
        children = (proc / "task" / str(pid) / "children").read_text().split()
    except OSError:
        return 0
    return own + sum(tree_rss(child) for child in children)


def watch(stop, seen):
    while not stop.is_set():
        seen["rss_gb"] = max(seen.get("rss_gb", 0), sum(tree_rss(task) for task in [os.getpid()]) * 1024 / 1e9)
        if gpu_probe:
            sample = subprocess.run([gpu_probe, "-i", "0", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                    capture_output=True, text=True)
            if sample.stdout.strip().isdigit():
                seen["vram_gb"] = max(seen.get("vram_gb", 0), int(sample.stdout) * 1024**2 / 1e9)
        stop.wait(0.25)


def save(name, value):
    (RESULTS / f"{name}.json").write_text(json.dumps(value, indent=1, ensure_ascii=False) + "\n")


HARNESS_NAMES = ("HARNESS_CANDIDATE", "HARNESS_SCRIPT", "HARNESS_MODE", "HARNESS_OUT", "HARNESS_JOB_DESCRIPTION",
                 "HARNESS_RANK_RUNS")


def evaluate(name, **settings):
    """Set only the harness variables, then run the submission's last cell."""
    for key in HARNESS_NAMES:
        os.environ.pop(key, None)
    os.environ.update(settings, HARNESS_OUT=str(RESULTS / "contract" / name))
    stop, seen = threading.Event(), {}
    watcher = threading.Thread(target=watch, args=(stop, seen))
    watcher.start()
    began, screen = monotonic(), io.StringIO()
    try:
        with contextlib.redirect_stdout(screen):
            system = MyCopilot()
            loaded = monotonic() - began
            result = run(system)
    finally:
        stop.set()
        watcher.join()
        for key in HARNESS_NAMES:
            os.environ.pop(key, None)
    row = {"exit": result.exit_code, "valid": result.valid, "problems": result.problems, "warnings": result.warnings,
           "wall_seconds": round(monotonic() - began, 2), "load_seconds": round(loaded, 2), **{key: round(value, 2) for key, value in seen.items()}}
    latency = Path(result.out_dir) / "latency.json" if result.out_dir else None
    if latency and latency.is_file():
        row["latency"] = json.loads(latency.read_text())
    print(name, json.dumps({key: row[key] for key in row if key != "latency"})[:600],
          "start", (row.get("latency") or {}).get("start_seconds"), flush=True)
    return row


def part(name, action):
    began = monotonic()
    try:
        action()
        print("PART", name, "finished in", round(monotonic() - began), "s", flush=True)
    except Exception:
        failures.append(name)
        print("PART", name, "FAILED\n", traceback.format_exc(), flush=True)


failures = []
kit = Path(KIT)
demo = json.loads((TESTS / "scripts.json").read_text())


def contract():
    rows = {}
    script = ROOT / "contract-script.json"
    script.write_text(json.dumps(demo["contract"]))
    ai_script = ROOT / "ai-only-script.json"
    ai_script.write_text(json.dumps(demo["ai_only"]))
    folders = [*sorted((kit / "candidates").iterdir()), *sorted((TESTS / "runs/unseen/candidates").iterdir())]
    shared_jd = str(kit / "ranking/job_description.md")
    for folder in folders:
        rows[folder.name] = evaluate(folder.name, HARNESS_CANDIDATE=str(folder), HARNESS_SCRIPT=str(script))
    rows["ai-only"] = evaluate("ai-only", HARNESS_CANDIDATE=str(folders[2]), HARNESS_SCRIPT=str(ai_script), HARNESS_MODE="ai_only")
    for folder in (folders[3], folders[4]):
        rows[f"rank-{folder.name}"] = evaluate(f"rank-{folder.name}", HARNESS_CANDIDATE=str(folder), HARNESS_SCRIPT=str(script),
                                               HARNESS_JOB_DESCRIPTION=shared_jd)
    rows["ranking"] = evaluate("ranking", HARNESS_RANK_RUNS=":".join(
        str(RESULTS / "contract" / f"rank-{folder.name}") for folder in (folders[3], folders[4])))
    rows["candidate_01-repeat"] = evaluate("candidate_01-repeat", HARNESS_CANDIDATE=str(folders[0]), HARNESS_SCRIPT=str(script))
    first, second = (json.loads((RESULTS / "contract" / name / "transcript.json").read_text())["calls"]
                     for name in ("candidate_01", "candidate_01-repeat"))
    rows["repeat_identical"] = [call["result"] for call in first] == [call["result"] for call in second]
    print("repeat identical:", rows["repeat_identical"], flush=True)
    save("contract", rows)
    if any(row["exit"] for row in rows.values() if isinstance(row, dict)) or not rows["repeat_identical"]:
        raise RuntimeError("a contract run failed")


part("contract", contract)

sys.path[:0] = [str(TESTS / "tests/realistic"), str(TESTS / "tests/adversarial")]
os.environ.update(PYTHONPATH=str(SRC), AI_INTERVIEWER_MODEL="glm4-9b-0414",
                  AI_INTERVIEWER_ARTIFACTS=str(ROOT / "unavailable" if setup_error else ARTIFACTS))
import run_cases
import run_interviews
from shared import Interview, Server

vendor = TESTS / "vendor"
if not vendor.exists():
    vendor.symlink_to(SRC / "vendor", target_is_directory=True)
UNSEEN = TESTS / "runs/unseen/candidates"


def script(name, *arguments):
    """Run one test script in the pinned environment."""
    done = subprocess.run([str(PYTHON), str(TESTS / "tests/realistic" / name), *map(str, arguments)], capture_output=True, text=True)
    print((done.stdout + done.stderr)[-1500:], flush=True)
    if done.returncode:
        raise RuntimeError(f"{name} ended with {done.returncode}")


def adversarial():
    server = Server(PYTHON, dict(os.environ, AI_INTERVIEWER_JUDGE="hybrid"))
    try:
        failed = run_cases.main(TESTS, RESULTS / "adversarial", system=lambda: Interview(server))
    finally:
        server.close()
    if failed:
        raise RuntimeError("an adversarial case did not hold")


def interviews(name, bank, candidates, arm="hybrid", design="notes"):
    os.environ["AI_INTERVIEWER_JUDGE_DESIGN"] = design
    try:
        run_interviews.main(kit, TESTS / bank, candidates, RESULTS / name, PYTHON, arm)
    finally:
        del os.environ["AI_INTERVIEWER_JUDGE_DESIGN"]


# The final check of the frozen system. The sealed test set is judged once, here.
part("adversarial", adversarial)
part("interviews", lambda: interviews("interviews-hybrid", "bank.json", kit / "candidates"))
part("test set", lambda: script("probe_judges.py", TESTS / "bank-unseen.json", RESULTS / "probe-test.jsonl", "reference,covers,answer,whole", "-"))
part("claims", lambda: [script("probe_extra.py", "claims", TESTS / f"claims-{name}.json", folder, RESULTS / f"claims-{name}.jsonl", "-")
                        for name, folder in (("samples", kit / "candidates"), ("unseen", UNSEEN))])
part("styles", lambda: script("probe_extra.py", "styles", TESTS / "styles.json", RESULTS / "styles.jsonl", "-"))
part("interviews unseen", lambda: interviews("interviews-unseen", "bank-unseen.json", UNSEEN))
part("matching", lambda: [script("probe_picks.py", TESTS / bank, folder, RESULTS / f"picks-{name}.jsonl", "-", 2)
                          for name, bank, folder in (("samples", "bank.json", kit / "candidates"), ("unseen", "bank-unseen.json", UNSEEN))])
part("tuning set", lambda: script("probe_judges.py", TESTS / "bank.json", RESULTS / "probe-tuning.jsonl", "reference,covers,answer", "-"))
# One archive instead of thousands of files. The copied candidate repositories are left out.
with tarfile.open(OUT / "verify.tar.gz", "w:gz") as bundle:
    bundle.add(RESULTS, "verify", filter=lambda item: None if {"data", "reference"} & set(item.name.split("/")) else item)
shutil.rmtree(RESULTS)
print("setup:", json.dumps(status)[:800])
if setup_error or failures:
    raise RuntimeError(f"setup {setup_error}; failed parts: {failures}")
