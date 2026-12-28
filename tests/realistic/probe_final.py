"""Score every answer of a bank with the judge class that the submission uses, unchanged.

Usage: python3 probe_final.py BANK.json OUT.jsonl CPU_FOLDER|-
Earlier probes called the model with their own copies of the steps. This one builds the request that an interview builds and
takes the relation that NotesJudge returns, so views, marks, filter, completeness check and second opinion are all the real ones.
"calls" keeps the probabilities (yes, no, cannot_tell) of each short check, in order. Rows are appended; finished ones are skipped.
"""

import json
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.interviewer import Request
from ai_interviewer.llm.notes_judge import THRESHOLDS, NotesJudge, view
from ai_interviewer.repository import SourceFile
from ai_interviewer.retrieval import SourceExcerpt
from cpu_model import model

KINDS = ("right", "partial", "wrong")


class Listening:
    """The backend, with a record of the probabilities it gave."""

    def __init__(self, backend):
        self.backend, self.calls = backend, []

    def complete(self, *arguments, **options):
        return self.backend.complete(*arguments, **options)

    def choice_probs(self, *arguments, **options):
        found = self.backend.choice_probs(*arguments, **options)
        self.calls.append([round(value, 4) for value in found.values()])
        return found


def source_of(entry):
    """An excerpt that both views read exactly as the bank stores them."""
    code, shown = entry["code"], entry["shown"]
    if shown == code:   # a commit
        source = type("Hunk", (), {"text": code})()
    else:
        path, text = shown.split("\n", 1)
        above = text[:len(text) - len(code)].count("\n")
        source = SourceExcerpt(SourceFile("bank", "0" * 40, path.removeprefix("File "), text), above + 1,
                               above + 1 + code.count("\n"), code)
    question = entry["judged"]
    if view("file", entry["purpose"], question, source)[2] != shown or view("excerpt", entry["purpose"], question, source)[1:] != (
            entry["question"], code):
        raise ValueError(f"{entry['id']}: the judge would not see what the bank stores")
    return source


def main(bank, out, cpu="-"):
    entries = [entry for rows in json.loads(Path(bank).read_text()).values() for entry in rows["answers"] + rows["own"]]
    sources = {entry["id"]: source_of(entry) for entry in entries}   # stop before the model loads if one does not fit
    out = Path(out)
    done = {(row["id"], row["kind"]) for row in map(json.loads, out.open())} if out.is_file() else set()
    worker, process = model(cpu)
    backend = Listening(worker.backend)
    judge = NotesJudge(backend, worker.renderer, THRESHOLDS)
    with out.open("a") as stream:
        for entry in entries:
            for kind in KINDS:
                if (entry["id"], kind) in done:
                    continue
                backend.calls = []
                began = monotonic()
                found = judge.propose(Request(1, entry["id"], entry["judged"], entry[kind], sources[entry["id"]], None, entry["purpose"]))
                stream.write(json.dumps({"id": entry["id"], "area": entry["area"], "purpose": entry["purpose"], "kind": kind,
                                         "relation": found.relation, "calls": backend.calls,
                                         "seconds": round(monotonic() - began, 2)}) + "\n")
            stream.flush()
    print("done", len(entries), "questions", flush=True)
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
