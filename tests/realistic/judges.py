"""Judge designs compared on the realistic answers. Each returns raw probabilities, never a verdict.

whole      the judge frozen on 2026-12-26: "does the shown code confirm this sentence?", per sentence
answer     the same question about the whole answer at once
reference  ai_interviewer/llm/notes_judge.py: the model first writes notes from the code, and the
           answer is compared with them, with a separate check for each kind of question
"""

from ai_interviewer.llm.claim import VERDICT_CHOICES, VERDICT_PREFIX, chosen_spans
from ai_interviewer.llm.notes_judge import _DATA, _FORM, check_answer, data_prompt, write_notes

ANSWER = (
    "You check a spoken answer from a technical interview against the shown code. " + _DATA +
    "Work out what the shown code really does: its order of steps, conditions, return values and what happens on "
    "failure. Does the code confirm the answer? Answer yes only if every main statement of the answer matches the "
    "code. Answer no if any main statement differs from the code. Answer cannot_tell if the code does not show it "
    "or the answer says nothing that can be checked. Informal wording and small language mistakes do not matter. " + _FORM)


def notes(backend, renderer, question, code, purpose="how"):
    return write_notes(backend, renderer, purpose, question, code)


def judge(worker, question, code, answer, reference, designs, purpose="how"):
    backend, renderer, found = worker.backend, worker.renderer, {}
    if "whole" in designs:
        found["whole"] = []
        for start, end in chosen_spans(answer, code):
            text = worker._prompt(question, code, answer[start:end], 1, variant="whole", assistant_prefix=VERDICT_PREFIX)
            probs = backend.choice_probs(text, VERDICT_PREFIX, VERDICT_CHOICES, deadline_s=19)
            found["whole"].append([round(probs[name], 4) for name in VERDICT_CHOICES])
    if "answer" in designs:
        text = data_prompt(renderer, ANSWER, {"question": question[:4096], "answer": answer[:4000]}, code, VERDICT_PREFIX)
        probs = backend.choice_probs(text, VERDICT_PREFIX, VERDICT_CHOICES, deadline_s=19)
        found["answer"] = [round(probs[name], 4) for name in VERDICT_CHOICES]
    if "reference" in designs:
        probs = check_answer(backend, renderer, purpose, question, code, reference, answer)
        found["reference"] = [round(probs[name], 4) for name in VERDICT_CHOICES]
    return found
