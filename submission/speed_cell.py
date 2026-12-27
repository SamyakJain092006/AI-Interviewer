# Experiment only. The submission notebook has the cells above and its own last cell.
import tarfile

TESTS = ROOT / "tests"
TESTS.mkdir()
archive = next(path for path in INPUT.rglob("test-cases.bin"))
if sha256_file(archive) != CASES_SHA:
    raise ValueError("the attached test cases differ from their pin")
with tarfile.open(archive, "r:gz") as bundle:
    bundle.extractall(TESTS, filter="data")
RESULTS = OUT / "speed"
RESULTS.mkdir()
environment = dict(os.environ, PYTHONPATH=str(SRC), AI_INTERVIEWER_MODEL="glm4-9b-0414", AI_INTERVIEWER_ARTIFACTS=str(ARTIFACTS),
                   CUDA_VISIBLE_DEVICES="0", CUDA_DEVICE_ORDER="PCI_BUS_ID")
failed = []
# Every answer with the two settings that could be submitted, a sample with the other two.
for setting, questions in (("plain", []), ("flash", []), ("flash512", ["60"]), ("mapped", ["60"])):
    done = subprocess.run([str(PYTHON), str(TESTS / "tests/realistic/probe_speed.py"), str(TESTS / "bank.json"), str(RESULTS), setting,
                           *questions], env=environment, capture_output=True, text=True)
    print(setting, done.returncode, (done.stdout + done.stderr)[-2500:], flush=True)
    failed += [setting] * bool(done.returncode)
if setup_error or failed:
    raise RuntimeError(f"setup {setup_error}; failed {failed}")
