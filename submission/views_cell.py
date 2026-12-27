# Experiment only. The submission notebook has the cells above and its own last cell.
import tarfile

TESTS = ROOT / "tests"
TESTS.mkdir()
archive = next(path for path in INPUT.rglob("test-cases.bin"))
if sha256_file(archive) != CASES_SHA:
    raise ValueError("the attached test cases differ from their pin")
with tarfile.open(archive, "r:gz") as bundle:
    bundle.extractall(TESTS, filter="data")
RESULTS = OUT / "views"
RESULTS.mkdir()
environment = dict(os.environ, PYTHONPATH=str(SRC), AI_INTERVIEWER_MODEL="glm4-9b-0414", AI_INTERVIEWER_ARTIFACTS=str(ARTIFACTS))
done = subprocess.run([str(PYTHON), str(TESTS / "tests/realistic/probe_views.py"), str(TESTS / "bank.json"), str(TESTS / "styles.json"),
                       str(TESTS / "earlier.jsonl"), str(RESULTS), "-"], env=environment, capture_output=True, text=True)
print((done.stdout + done.stderr)[-4000:], flush=True)
if setup_error or done.returncode:
    raise RuntimeError(f"setup {setup_error}; exit {done.returncode}")
