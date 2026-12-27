"""Record raw judge probabilities for the speaking-style and resume-claim tests.

Usage: python3 probe_extra.py styles STYLES.json OUT.jsonl CPU_FOLDER|-
       python3 probe_extra.py claims CLAIMS.json CANDIDATES OUT.jsonl CPU_FOLDER|-
"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.llm.claim import VERDICT_CHOICES
from cpu_model import model
from ai_interviewer.llm.notes_judge import check_answer, check_claim, write_notes


def values(found):
    return [round(found[name], 4) for name in VERDICT_CHOICES]


def styles(path, out, cpu="-"):
    worker, process = model(cpu)
    notes = {}
    with open(out, "w") as stream:
        for item in sorted(json.loads(Path(path).read_text()), key=lambda item: item["source"]):
            key = item["purpose"], item["question"]
            if key not in notes:
                notes[key] = write_notes(worker.backend, worker.renderer, item["purpose"], item["question"], item["code"])
            found = {style: values(check_answer(worker.backend, worker.renderer, item["purpose"], item["question"], item["code"],
                                                notes[key], text)) for style, text in item["styles"].items()}
            stream.write(json.dumps({key: item[key] for key in ("id", "source", "purpose", "kind")} | {"styles": found}) + "\n")
            stream.flush()
    if process is not None:
        process.close()


def claims(path, candidates, out, cpu="-"):
    from questions import open_session
    worker, process = model(cpu)
    sessions = {}
    with open(out, "w") as stream:
        for row in json.loads(Path(path).read_text()):
            name = row["candidate"]
            if name not in sessions:
                sessions[name] = open_session(Path(candidates) / name)
            found = {}
            for kind in ("claim", "false_claim"):
                excerpts = sessions[name].claim_excerpts(row[kind], row["repo"])
                code = "\n\n".join(f"{excerpt.source.path}:\n{excerpt.text}" for excerpt in excerpts)
                found[kind] = values(check_claim(worker.backend, worker.renderer, row[kind], code)) if excerpts else [0, 0, 1]
                found[f"{kind}_hit"] = any(excerpt.source.path == row["path"] and excerpt.first <= (row["last"] or 0)
                                           and excerpt.last >= (row["first"] or 0) for excerpt in excerpts)
            stream.write(json.dumps({"id": row["id"], "label": row["label"], **found}) + "\n")
            stream.flush()
    if process is not None:
        process.close()


if __name__ == "__main__":
    {"styles": styles, "claims": claims}[sys.argv[1]](*sys.argv[2:])
