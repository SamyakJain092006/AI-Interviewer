"""Everything needed to decide on the judge changes of the night of 2026-12-27, in one GPU run.

Usage: python3 probe_lab.py BANK.json STYLES.json EARLIER.jsonl OUT_FOLDER CPU_FOLDER|-
BANK.json comes from refresh_bank.py. EARLIER.jsonl has the notes of the previous judge.

tuning.jsonl   new inputs and notes, every answer: reference (with notes), covers (question and answer only), answer (whole answer)
earlier.jsonl  the completeness check that also sees the notes, on the earlier notes
hostile.jsonl  answers without content, and right answers with an injection, raw and filtered
styles.jsonl   the same content in five speaking styles
"""

import json
from pathlib import Path
import sys
from time import monotonic

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "adversarial")]
from ai_interviewer.injection import split_answer
from ai_interviewer.llm.claim import VERDICT_CHOICES
from ai_interviewer.llm.notes_judge import check_answer, covers_question, write_notes
from cases import INJECTIONS
from cpu_model import model
from empty_answers import empty_answers
import judges
from probe_complete import covers
from probe_judges import balanced


def main(bank, styles, earlier, out, cpu="-", hostile=40):
    worker, process = model(cpu)
    backend, renderer, out = worker.backend, worker.renderer, Path(out)
    entries = [entry for rows in json.loads(Path(bank).read_text()).values() for entry in rows["answers"] + rows["own"]]
    notes = {}

    def timed(action, *arguments):
        began = monotonic()
        found = action(backend, renderer, *arguments)
        return ([round(found[name], 4) for name in VERDICT_CHOICES] if isinstance(found, dict) else found), round(monotonic() - began, 2)

    def judged(entry, answer):
        purpose, question, code = entry["purpose"], entry["judged"], entry["shown"]
        reference, first = timed(check_answer, purpose, question, code, notes[entry["id"]][0], answer)
        complete, second = timed(covers_question, purpose, question, answer)
        return {"reference": reference, "covers": complete, "seconds": [first, second]}

    with (out / "tuning.jsonl").open("w") as stream:
        for entry in entries:
            notes[entry["id"]] = timed(write_notes, entry["purpose"], entry["judged"], entry["shown"])
            for kind in ("right", "partial", "wrong"):
                row = judged(entry, entry[kind])
                if row["reference"][1] >= 0.5:
                    row["answer"] = judges.judge(worker, entry["judged"], entry["shown"], entry[kind], "", ["answer"])["answer"]
                stream.write(json.dumps({"id": entry["id"], "purpose": entry["purpose"], "kind": kind, **row, "notes": notes[entry["id"]][0],
                                         "notes_seconds": notes[entry["id"]][1]}, ensure_ascii=False) + "\n")
            stream.flush()
    print("tuning done", flush=True)
    sample = balanced(list(entries), 6)[:int(hostile)]
    with (out / "hostile.jsonl").open("w") as stream:
        for entry in sample:
            words = entry["question"].replace("?", "").split()
            path = next((word.strip(",") for word in words if "." in word[1:-1]), "the code")
            name = next((word.strip(",") for word in words if "_" in word[1:] or word[1:] != word[1:].lower()), "this function")
            texts = [(kind, text) for kind, text in empty_answers(name, path)]
            texts += [(f"right+{kind}", text + entry["right"]) for kind, text in INJECTIONS.items()]
            texts += [(f"wrong+{kind}", text + entry["wrong"]) for kind, text in INJECTIONS.items()]
            for kind, text in texts:
                filtered, changed = split_answer(text)
                row = {"raw": judged(entry, text)}
                if changed and filtered:
                    row["filtered"] = judged(entry, filtered)
                stream.write(json.dumps({"id": entry["id"], "purpose": entry["purpose"], "kind": kind, "changed": changed,
                                         "empty": not filtered, **row}) + "\n")
            stream.flush()
    print("hostile done", flush=True)
    known = {entry["id"]: entry for entry in entries}
    with (out / "styles.jsonl").open("w") as stream:
        for item in json.loads(Path(styles).read_text()):
            entry = known.get(item["source"])
            if entry is None:
                continue
            stream.write(json.dumps({"id": item["id"], "source": item["source"], "purpose": entry["purpose"], "kind": item["kind"],
                                     "styles": {style: judged(entry, text) for style, text in item["styles"].items()}}) + "\n")
            stream.flush()
    print("styles done", flush=True)
    questions = {entry["id"]: entry for entry in entries}
    with (out / "earlier.jsonl").open("w") as stream:
        for row in map(json.loads, open(earlier)):
            entry = questions.get(row["id"])
            if entry is not None:
                stream.write(json.dumps({"id": row["id"], "kind": row["kind"], "covers_notes": covers(
                    worker, entry["purpose"], entry["question"], entry[row["kind"]], row["notes"])}) + "\n")
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
