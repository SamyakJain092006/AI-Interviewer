"""Judge designs compared on the realistic answers. Each returns raw probabilities, never a verdict.

whole      the judge frozen on 2026-12-26: "does the shown code confirm this sentence?", per sentence
answer     the same question about the whole answer at once
covers     question and answer only: does the answer cover what was asked?
reference  ai_interviewer/llm/notes_judge.py: the model first writes notes from the code, and the
           answer is compared with them, with a separate check for each kind of question
"""

from ai_interviewer.llm.claim import VERDICT_CHOICES, VERDICT_PREFIX, chosen_spans
from ai_interviewer.llm.notes_judge import CONFIRM, check_answer, covers_question, data_prompt, write_notes

ANSWER = CONFIRM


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
    if "covers" in designs:
        probs = covers_question(backend, renderer, purpose, question, answer)
        found["covers"] = [round(probs[name], 4) for name in VERDICT_CHOICES]
    return found
