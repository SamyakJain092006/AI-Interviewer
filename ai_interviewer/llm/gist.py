"""Grade the gist of a spoken answer in one short call.

A strict yes or no fell to about 0 for nearly every answer of the first two real candidates, because people get a detail wrong. The model
chooses a grade here, and the score is the mean of the grades' values, weighted with their probabilities. It writes no text.
"""

from .config import LIMITS
from .notes_judge import _DATA, _DIFF, data_prompt

GRADES = ("A", "B", "C", "D", "E")
PREFIX = '{"grade": "'
GIST = ("A candidate answers a question about their own project from memory, quickly and without looking at the code. " + _DATA + _DIFF +
        "Judge whether they know what the code does, as a fair senior engineer would. Ignore spelling, grammar, missing details and names that are only "
        "nearly right. Grades: A = the main idea is right. B = the main idea is right, with one wrong side detail. C = only a small part is right, or it "
        "is true but does not say what was asked. D = the main idea is wrong for this code. E = it says nothing about the code that could be checked. "
        'Return only the JSON object {"grade": "A" | "B" | "C" | "D" | "E"}.')
VALUES = (1.0, 0.75, 0.35, 0.0, 0.0)


def grades(backend, renderer, question, code, notes, answer, deadline_s=LIMITS["call_seconds"]) -> dict:
    fields = {"question": question[:LIMITS["question_chars"]], **({"notes": notes} if notes else {}), "answer": answer[:4000]}
    return backend.choice_probs(data_prompt(renderer, GIST, fields, code, PREFIX), PREFIX, GRADES, deadline_s=deadline_s)


def score(found: dict) -> float:
    return sum(found[grade] * value for grade, value in zip(GRADES, VALUES))
