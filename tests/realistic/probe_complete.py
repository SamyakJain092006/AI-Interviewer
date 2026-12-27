"""Two extra checks for the notes judge: does the answer cover the question, and are the notes themselves right?

Usage: python3 probe_complete.py BANK.json NOTES.jsonl OUT.jsonl CPU_FOLDER|- [notes]
NOTES.jsonl is the output of probe_judges.py, whose notes are reused. "notes" adds the check of the notes.

covers    question, notes and answer, without the code
asks      question and answer only
notes_ok  "does the code confirm the answer?" asked about the notes themselves
Finished rows are skipped, so a run can be resumed.
"""

import json
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.llm.claim import VERDICT_CHOICES, VERDICT_PREFIX
from ai_interviewer.llm.notes_judge import _DATA, _FORM
from ai_interviewer.llm.prompts import _ESCAPE
from cpu_model import model
import judges

NEEDS = {
    "how": "what the code does in the asked situation, up to its result",
    "what": "what the project does for its users",
    "change": "both what the code did or lacked before and why it was changed",
    "why": "a reason or benefit for building it this way",
    "case": "what the code does in that case",
    "example": "one concrete input or state and what the code does with it",
    "next": "which part to change and what the callers would notice",
    "adapt": "whether the code copes with the new situation and, if it does not, what to change",
}
START = ("You check whether a spoken answer from a technical interview is complete. " + _DATA)
RULE = ("Judge only completeness, not whether the answer is correct. A complete answer to this question says {need}. Answer yes if "
        "it does, even if it is short, informal or leaves out small details. Answer no if it gives only one part, one "
        "isolated detail or some background, and leaves the main point of the question open. ")
NOTES_LINE = "The notes show one full answer. The candidate may use other words and may mention less. "


def prompt(renderer, instructions, fields):
    data = json.dumps({name: renderer._masked(value) for name, value in fields.items()}, ensure_ascii=False,
                      separators=(",", ":")).translate(_ESCAPE)
    return renderer._chat(instructions, "<candidate-data>\n" + data + "\n</candidate-data>")


def covers(worker, purpose, question, answer, notes=None):
    rule = START + (NOTES_LINE if notes else "") + RULE.format(need=NEEDS[purpose]) + _FORM
    fields = {"question": question[:4096], **({"notes": notes} if notes else {}), "answer": answer[:4000]}
    found = worker.backend.choice_probs(prompt(worker.renderer, rule, fields), VERDICT_PREFIX, VERDICT_CHOICES, deadline_s=19)
    return [round(found[name], 4) for name in VERDICT_CHOICES]


def main(bank, notes_file, out, cpu, extra=""):
    worker, process = model(cpu)
    entries = {entry["id"]: entry for rows in json.loads(Path(bank).read_text()).values() for entry in rows["answers"] + rows["own"]}
    rows = [json.loads(line) for line in open(notes_file)]
    out = Path(out)
    done = {(row["id"], row["kind"]) for row in map(json.loads, out.open())} if out.is_file() else set()
    checked = {}
    with out.open("a") as stream:
        for row in rows:
            entry = entries.get(row["id"])
            if entry is None or row["kind"] not in entry or (row["id"], row["kind"]) in done:
                continue
            began = monotonic()
            found = {"covers": covers(worker, row["purpose"], entry["question"], entry[row["kind"]], row["notes"]),
                     "asks": covers(worker, row["purpose"], entry["question"], entry[row["kind"]])}
            spent = monotonic() - began
            if extra == "notes":
                if row["id"] not in checked:
                    checked[row["id"]] = judges.judge(worker, entry["question"], entry["code"], row["notes"], "", ["answer"])["answer"]
                found["notes_ok"] = checked[row["id"]]
            stream.write(json.dumps({"id": row["id"], "purpose": row["purpose"], "kind": row["kind"], "reference": row["reference"],
                                     **found, "seconds": round(spent, 2)}) + "\n")
            stream.flush()
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
