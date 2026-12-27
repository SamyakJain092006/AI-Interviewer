"""Pack the test candidates, scripts and answer banks into one private Kaggle dataset."""
import hashlib
import io
import json
from pathlib import Path
import tarfile

root = Path(__file__).resolve().parents[1]
out = root / "runs/submission/cases-2"
out.mkdir(parents=True, exist_ok=True)
vague = "It handles that part of the project, takes the input, processes it and gives the correct output."
script = {"notes_after_each_turn": True, "turns": [
    *[{"question": None, "answer": vague}] * 4,
    {"question": "What was your personal role in this project?", "answer": "I designed it and wrote most of the code."},
    {"question": "How would you change it for ten times more users?", "answer": "I would add a cache and measure first."},
    {"question": None, "answer": ""}, *[{"question": None, "answer": "I do not remember that part, sorry."}] * 3]}
files = {"scripts.json": json.dumps({"contract": script, "ai_only": {
             "notes_after_each_turn": True, "turns": [{**turn, "question": None} for turn in script["turns"]]}}).encode(),
         **{name: (root / "runs/realistic" / source).read_bytes() for name, source in (
             ("bank.json", "bank-v7.json"), ("bank-unseen.json", "bank-unseen-v7.json"), ("styles.json", "styles.json"),
             ("claims-samples.json", "claims-samples.json"), ("claims-unseen.json", "claims-unseen.json"))}}
files["earlier.jsonl"] = (root / "runs/realistic/probe-tuning-v1.jsonl").read_bytes()   # the first notes judge on the T4
for folder in ("runs/unseen/candidates", "tests/realistic", "tests/adversarial"):
    for path in sorted((root / folder).rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            files[path.relative_to(root).as_posix()] = path.read_bytes()
with tarfile.open(out / "test-cases.bin", "w:gz", compresslevel=1) as archive:
    for name, data in files.items():
        info = tarfile.TarInfo(name)
        info.size = len(data)
        archive.addfile(info, io.BytesIO(data))
(out / "dataset-metadata.json").write_text(json.dumps({
    "id": "samyakjain092006/ai-interviewer-test-cases-2", "title": "ai-interviewer-test-cases-2",
    "licenses": [{"name": "other"}]}) + "\n")
digest = hashlib.sha256((out / "test-cases.bin").read_bytes()).hexdigest()
(out.parent / "cases.sha256").write_text(digest)
print(len(files), "files", (out / "test-cases.bin").stat().st_size, digest)
