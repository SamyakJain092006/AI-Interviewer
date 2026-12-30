"""Split a spoken answer into its statements and check each one against the code.

A real answer often has the main point right and a detail wrong. Judged as a whole it fails; statement by statement the score is the
share that is right, and the feedback can show which part. The model only rewrites and answers yes or no. It never gives a score.
"""

import json

from .claim import VERDICT_CHOICES, VERDICT_PREFIX
from .config import LIMITS
from .notes_judge import _DATA, _DIFF, _FORM, data_prompt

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

SETTLED = 0.5       # above this probability of cannot_tell the shown code does not settle a statement
TRUE, FALSE = 0.5, 0.2   # shown as right from here, as different from the code below here, as unsure in between


def split(backend, renderer, question, answer, deadline_s=LIMITS["call_seconds"]) -> list[str]:
    """The candidate's statements in plain English, or an empty list."""
    fields = {"question": question[:1000], "answer": answer[:2500]}
    data = json.dumps({name: renderer._masked(value) for name, value in fields.items()}, ensure_ascii=False)
    result = backend.complete(renderer._chat(SPLIT, "<candidate-data>\n" + data + "\n</candidate-data>"), schema=FORM, max_tokens=150, deadline_s=deadline_s)
    return [result.value[name].strip() for name in NAMES if result.value[name].strip()] if result.value else []


def check(backend, renderer, question, code, statement, deadline_s=LIMITS["call_seconds"]) -> float | None:
    """How likely the code confirms the statement, from 0 to 1, or None when it does not settle it."""
    text = data_prompt(renderer, CHECK, {"question": question[:1000], "statement": statement}, code, VERDICT_PREFIX)
    found = backend.choice_probs(text, VERDICT_PREFIX, VERDICT_CHOICES, deadline_s=deadline_s)
    return None if found["cannot_tell"] >= SETTLED else found["yes"] / (found["yes"] + found["no"])


def share(checked) -> float | None:
    """The score of an answer: the mean over the statements that the code settles."""
    settled = [value for _, value in checked if value is not None]
    return sum(settled) / len(settled) if settled else None


def explained(checked) -> list[str]:
    """One line for each statement, for the interviewer."""
    return [("Not settled by this code" if value is None else "Fits the code" if value >= TRUE else "Differs from the code" if value < FALSE else "Unsure")
            + f': "{text}"' + ("" if value is None else f" ({round(100 * value)})") for text, value in checked]
