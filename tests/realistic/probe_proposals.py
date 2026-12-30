"""Raw scores of several grading prompts for answers that propose a change, and for answers about a commit.

Usage: python3 probe_proposals.py ROWS.json OUT.jsonl CPU_FOLDER|-
ROWS: purpose, judged (the question as the judge reads it), code, answers {kind: text}. A rule chooses the variant later, from the tuning rows alone.
"""

import json
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.interviewer import ANSWER_NEEDS
from ai_interviewer.llm import gist, notes_judge as judge
from cpu_model import model

_GRADE = 'Return only the JSON object {"grade": "A" | "B" | "C" | "D" | "E"}.'
_FAST = "quickly and without looking at the code. " + judge._DATA
_LANGUAGE = "Ignore spelling, grammar, missing details and names that are only nearly right. "
PROPOSAL = ("A candidate says what they would change in their own code for a new situation, " + _FAST + "The excerpt shows the code as it is today, so the "
            "proposed change is not in it, and that is no fault. Judge as a fair senior engineer whether the proposal is sound for this code. Many different "
            "changes are good, also ones that the notes do not mention. " + _LANGUAGE + "Grades: A = it names a real part or limit of this code and a specific "
            "change that would help in the situation, or shows correctly that the code already copes. B = the same, with one wrong side detail. C = general "
            "advice without a specific change, or it only describes the code. D = it misreads what this code does, or the change would not help in the "
            "situation. E = it says nothing about the code or a change. " + _GRADE)
PROPOSAL_STEPS = PROPOSAL.replace("Grades: A", "Ask three things: is the part or limit it speaks about real in this code, is the change specific enough to start "
                                  "building it, and would it help in the situation? Grades: A")
COMMIT = ("A candidate explains one of their own commits from memory, " + _FAST + judge._DIFF + "When there are only + lines, there was no such code before, and "
          "what the new code provides is what was missing. Judge as a fair senior engineer whether they know this change. The reason for a change and the rest of "
          "the program are often not visible in it: a plausible statement about them is no mistake unless the shown lines contradict it. " + _LANGUAGE +
          "Grades: A = what they say about the change is right, and they say what it is for. B = the same, with one wrong side detail. C = only a small part is "
          "right, or it is true but does not say what the change is for. D = the main statement is wrong for these lines. E = it says nothing about the change "
          "that could be checked. " + _GRADE)
VARIANTS = {"adapt": {"now": gist.GIST, "own": PROPOSAL, "steps": PROPOSAL_STEPS}, "change": {"now": gist.GIST, "own": COMMIT}}
VARIANTS["next"] = VARIANTS["adapt"]
NEEDS = {"adapt": "what the candidate would change in the code for the new situation, or why the code already copes",
         "next": "which part of the code the candidate would change first and how",
         "change": "what the change does and what it is for"}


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
                began = monotonic()
                fields = {"question": question[:judge.LIMITS["question_chars"]], "notes": notes, "answer": answer[:4000]}
                grades = {name: backend.choice_probs(judge.data_prompt(renderer, text, fields, code, gist.PREFIX), gist.PREFIX, gist.GRADES, deadline_s=19)
                          for name, text in VARIANTS[purpose].items()}
                covers = {}
                for name, need in (("now", ANSWER_NEEDS[purpose]), ("own", NEEDS[purpose])):
                    kept, judge.ANSWER_NEEDS = judge.ANSWER_NEEDS, {purpose: need}
                    covers[name] = judge.covers_question(backend, renderer, purpose, question, answer)["yes"]
                    judge.ANSWER_NEEDS = kept
                check = judge.check_answer(backend, renderer, purpose, question, code, notes, answer, 19)["yes"]
                stream.write(json.dumps({"key": row["key"], "purpose": purpose, "kind": kind, "grades": grades, "covers": covers, "check": check, "notes": notes,
                                         "seconds": round(monotonic() - began, 2)}, ensure_ascii=False) + "\n")
                stream.flush()
    print("done", len(rows), flush=True)
    if process is not None:
        process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
