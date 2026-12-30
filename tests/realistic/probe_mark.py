"""The grade and both completeness needs for proposals, to decide on their mark. Usage: python3 probe_mark.py ROWS.json OUT.jsonl CPU_FOLDER|-"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.llm import gist, notes_judge as judge
from cpu_model import model
from probe_proposals import NEEDS

OLD = {"adapt": "whether the code copes with the new situation and, if it does not, what to change", "next": "which part to change and what the callers would notice"}


def main(rows, out, cpu="-"):
    rows = json.loads(Path(rows).read_text())
    worker, process = model(cpu)
    backend, renderer = worker.backend, worker.renderer
    with Path(out).open("w") as stream:
        for row in rows:
            purpose, question, code = row["purpose"], row["judged"], row["code"]
            notes = judge.ask_for_notes(backend, renderer, purpose, question, code)
            notes = notes.value["answer"] if notes.value else ""
            for kind, answer in row["answers"].items():
                covers = {}
                for name, need in (("now", OLD[purpose]), ("own", NEEDS[purpose])):
                    judge.ANSWER_NEEDS = {purpose: need}
                    covers[name] = judge.covers_question(backend, renderer, purpose, question, answer)["yes"]
                stream.write(json.dumps({"key": row["key"], "purpose": purpose, "kind": kind, "covers": covers,
                                         "correct": gist.score(gist.grades(backend, renderer, question, code, notes, answer, 19))}) + "\n")
                stream.flush()
    print("done", len(rows), flush=True)
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
