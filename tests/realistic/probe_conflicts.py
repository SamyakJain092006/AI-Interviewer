"""Grades and second opinions for every answer that the scores do not confirm, to choose when an answer is called a conflict.

Usage: python3 probe_conflicts.py ITEMS.json OUT.jsonl CPU_FOLDER|-      (rows as for probe_items.py)
"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.llm import gist, notes_judge as judge
from cpu_model import model


def main(items, out, cpu="-"):
    items = json.loads(Path(items).read_text())
    worker, process = model(cpu)
    backend, renderer, notes = worker.backend, worker.renderer, {}
    with Path(out).open("w") as stream:
        for item in items["items"] if isinstance(items, dict) else items:
            purpose, question, code = key = tuple(item["views"]["file"])
            if key not in notes:
                found = judge.ask_for_notes(backend, renderer, *key)
                notes[key] = found.value["answer"] if found.value else ""
            answer = judge.split_answer(item["answer"])[0]
            grades = gist.grades(backend, renderer, question, code, notes[key], answer, 19)
            row = {"id": item["id"], "purpose": purpose, "grades": grades, "correct": gist.score(grades)}
            if row["correct"] < judge.SCORING["qwen3.5-9b"]["gist_mark"]:
                row["second"] = judge.confirm_wrong(backend, renderer, question, code, answer, 19)
            stream.write(json.dumps(row) + "\n")
            stream.flush()
    print("done", flush=True)
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
