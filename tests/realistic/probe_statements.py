"""Experiment: split a spoken answer into its statements and check each one against the code.

Usage: python3 probe_statements.py ITEMS.json OUT.jsonl CPU_FOLDER|-
ITEMS: rows with id, purpose, question, answer and "views" (purpose, question, code of the file view).
First the model writes what the candidate says as at most four short statements in plain English, without adding or correcting anything.
Then each statement is checked on its own, with the code only. The share that the code confirms is the score.
"""

import json
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.llm.claim import VERDICT_CHOICES, VERDICT_PREFIX
from ai_interviewer.llm.notes_judge import _DATA, _DIFF, _FORM, covers_question, data_prompt
from cpu_model import model

SPLIT = ("A candidate answered an interview question about their own code. The answer was spoken or typed fast, so it can have spelling mistakes, "
         "wrong grammar and nearly right names. " + _DATA + "Write down what the candidate says about the code, as one to four separate short "
         "statements in plain English. Each has one fact and makes sense on its own: say what \"it\" is. Correct spelling, and nothing else. Keep "
         "mistakes about the code exactly as they are, leave out filler, and add nothing that the candidate did not say. Use an empty text for the rest. "
         'Return only the JSON object {"s1": "...", "s2": "...", "s3": "...", "s4": "..."}.')
NAMES = ("s1", "s2", "s3", "s4")
FORM = {"type": "object", "properties": {name: {"type": "string", "maxLength": 120} for name in NAMES}, "required": list(NAMES), "additionalProperties": False}
CHECK = ("You check one statement from an interview about the candidate's own code. " + _DATA + _DIFF +
         "Is the statement true of the shown code? Answer yes if the code shows it, also in other words, with a nearly right name or with less detail. "
         "Answer yes for a sensible reason or purpose that fits what the code does. Answer no only if the code clearly does something else. Answer "
         "cannot_tell if the shown code does not settle it, for example speed, plans or other files. " + _FORM)

# The same check without the interview question. On two real answers the question misled the model: "It finds the hunks" got 0.02 with it
# and 0.94 without it.
PLAIN = ("Read the code and decide whether the statement about it is true. " + _DATA + _DIFF + "yes: the code does this, or the statement follows "
         "from it. no: the code does something different. cannot_tell: the code does not show it. People speak loosely: accept other words for the "
         "same thing. " + _FORM)


def statements(backend, renderer, question, answer):
    fields = {"question": question[:1000], "answer": answer[:2500]}
    data = json.dumps({name: renderer._masked(value) for name, value in fields.items()}, ensure_ascii=False)
    result = backend.complete(renderer._chat(SPLIT, "<candidate-data>\n" + data + "\n</candidate-data>"), schema=FORM, max_tokens=150, deadline_s=19)
    return [result.value[name].strip() for name in NAMES if result.value[name].strip()] if result.value else [], result.error


def checked(backend, renderer, question, code, statement):
    text = data_prompt(renderer, CHECK, {"question": question[:1000], "statement": statement}, code, VERDICT_PREFIX)
    found = backend.choice_probs(text, VERDICT_PREFIX, VERDICT_CHOICES, deadline_s=19)
    return [round(found[name], 4) for name in VERDICT_CHOICES]


def plain(backend, renderer, code, statement):
    text = data_prompt(renderer, PLAIN, {"question": statement}, code, VERDICT_PREFIX)
    found = backend.choice_probs(text, VERDICT_PREFIX, VERDICT_CHOICES, deadline_s=19)
    return [round(found[name], 4) for name in VERDICT_CHOICES]


def main(items, out, cpu="-"):
    items, out = json.loads(Path(items).read_text()), Path(out)
    done = {json.loads(line)["id"] for line in out.open()} if out.is_file() else set()
    worker, process = model(cpu)
    backend, renderer = worker.backend, worker.renderer
    with out.open("a") as stream:
        for item in items:
            if item["id"] in done:
                continue
            try:
                purpose, question, code = item["views"]["file"]
                began = monotonic()
                parts, error = statements(backend, renderer, question, item["answer"])
                split_seconds = monotonic() - began
                row = {"id": item["id"], "error": error, "statements": [[part, *checked(backend, renderer, question, code, part)] for part in parts]}
                row["plain"] = [plain(backend, renderer, code, part) for part in parts]
                row["seconds"] = [round(split_seconds, 2), round(monotonic() - began, 2)]
                found = covers_question(backend, renderer, purpose, question, item["answer"])
                row["covers"] = [round(found[name], 4) for name in VERDICT_CHOICES]
            except Exception as problem:   # one failed answer must not end the run
                print("failed", item["id"], repr(problem)[:200], flush=True)
                continue
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
    print("done", len(items), flush=True)
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
