# Verdict fixes 1 and 2 (code)

Written 2026-12-25 by Claude Code after Samyak approved the ranked fix list ("Do it according to your recommendations"). Facts only; Samyak writes RESEARCH.md and SOLUTION.md.

## Why
Test 2 (`AI_INTERVIEWER_M1B_TUNING_RESULTS.md`) and Test 2b (`AI_INTERVIEWER_TEST2B_RESULTS.md`): both finalists return `supported` for most answers, including empty, off-topic and wrong ones. 153 of 171 non-unresolved quote spans on Test 2b (89%) start and end on multiples of 5, so the models guess character offsets rather than locate evidence.

## Fix 1: a verdict's quote must name something in the shown code
- `ai_interviewer/llm/schemas.py`: `code_terms()` and `quote_grounded(quote, evidence)`. A quote is grounded when it shares at least one identifier-like term (≥ 3 characters, not a common word) with the excerpt.
- `ai_interviewer/llm/worker.py`: after the existing checks, a `supported`/`contradicted` verdict whose quote is not grounded becomes `unresolved`.
- Already in place before this change: empty answers never reach the worker (`Interviewer.record`), and `accept()` rejects spans outside the answer or blank.

Offline effect on saved outputs (`runs/fixes-eval/offline_checks.py`, no GPU):

| Arm | Test 2 false credit raw → shipped checks | Test 2b right answers accepted (of 8) | Test 2b wrong answers credited (of 23) |
|---|---|---|---|
| Granite control | 62% → 26% | 8 → 8 | 18 → 14 |
| Mellum after-data | 33% → 24% | 7 → 6 | 14 → 5 |
| Mellum control | 58% → 21% | 6 → 1 | 16 → 4 |

Test 2 counts are false "supported" among 360 calls per arm, with the empty-answer and span rules applied as the adapter does. Note: the Test 2 template answers quote real excerpt lines ("The excerpt begins with this code: …"), so term overlap passes many of them; the stricter variant that also excludes terms from the question cut Test 2 false credit to 10–22% but rejected 5–7 of 8 right answers on Test 2b, so it was not shipped. Because offsets are guessed, the shipped check removes some false credit by chance as well as by design; it is a safety net, not a discriminator.

## Fix 2: a model-only "supported" is not a pass
- `ai_interviewer/interviewer.py`: `Finding.confirmed` (default `True`). With any worker other than `RuleWorker`, a `supported` finding is recorded unconfirmed: its assessment starts "Unconfirmed model verdict:", the linked follow-up question is still asked, `notes()` lists it under `unclear`, and `report()` gives it no credit. If the linked follow-up answer is also `supported`, both turns become confirmed. The rule worker is unchanged.
- Tests: `tests/test_model_verdicts.py` (4 tests) and 2 new tests in `tests/test_llm_layer.py`; `test_valid_model_span_uses_original_answer` now quotes "Guard" instead of "Guar" (a partial word no longer counts as naming the code).

## Verification
- `python3 -m unittest discover`: 135 tests OK (129 before).
- `python3 -m tests.run_cases vendor/starter-kit tests/campus_eats/oracle.py runs/campus-eats-fixes-*`: every case PASS on both connections, equal replies.
- Pre-change copies: `runs/fixes-eval/*.orig`.
- These files are in the code manifest, so the next Kaggle package will have a new manifest hash.

## Limits
- Fix 2 cannot be measured on Test 2/2b (single-turn cases); its effect follows from the rule: one model "supported" alone never gives credit.
- Fixes 5 (skeptic prompt) and 3 (narrow claim check) are being measured separately; results will be in `AI_INTERVIEWER_PROMPT_FIXES_RESULTS.md`.
