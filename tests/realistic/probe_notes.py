"""Grades for proposals with the notes of today, with notes that state facts only, and without notes. Usage: python3 probe_notes.py ROWS.json OUT.jsonl CPU_FOLDER|-"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.llm import gist, notes_judge as judge
from cpu_model import model


def main(rows, out, cpu="-"):
    rows = json.loads(Path(rows).read_text())
    worker, process = model(cpu)
    backend, renderer = worker.backend, worker.renderer
    with Path(out).open("w") as stream:
        for row in rows:
            purpose, question, code = row["purpose"], row["judged"], row["code"]
            notes = {"none": ""}
            for name, kind in (("now", purpose), ("facts", "why")):
                found = judge.ask_for_notes(backend, renderer, kind, question, code)
                notes[name] = found.value["answer"] if found.value else ""
            for kind, answer in row["answers"].items():
                scores = {name: gist.score(gist.grades(backend, renderer, question, code, text, answer, 19)) for name, text in notes.items()}
                stream.write(json.dumps({"key": row["key"], "set": row["set"], "purpose": purpose, "kind": kind, "scores": scores,
                                         "complete": judge.covers_question(backend, renderer, purpose, question, answer)["yes"]}) + "\n")
                stream.flush()
    print("done", len(rows), flush=True)
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
