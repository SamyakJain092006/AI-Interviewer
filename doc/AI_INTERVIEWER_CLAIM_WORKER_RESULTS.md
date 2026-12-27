# ClaimWorker (sentence-level claim check) in the runtime: results

Written 2026-12-25 by Claude Code after Samyak approved "whatever your recommendations are". Facts only; Samyak decides and writes RESEARCH.md and SOLUTION.md.

## What changed
- New `ai_interviewer/llm/claim.py`: `ClaimWorker`, opt-in (the default interviewer still uses `RuleWorker`). Per answer it picks up to 3 sentences that share the most code terms with the evidence (sentences sharing none are never sent), asks the model for each "Does the shown code confirm this sentence?" (grammar enum yes / no / cannot_tell, 16 tokens), and stops at the first `no`. The result is `contradicted` (quote = that sentence) if any `no`, `supported` (quote = first `yes` sentence) if any `yes`, else `unresolved`. Failed calls count as cannot_tell. Each claim prompt is capped at 2,048 tokens (`CLAIM_PROMPT_TOKENS`), which keeps turns deterministic and inside the 10 s gate.
- The verdict rules already shipped apply: a model-only `supported` is unconfirmed until a linked follow-up agrees (`AI_INTERVIEWER_VERDICT_FIXES.md`).
- Tests: `tests/test_claim_worker.py` (8 tests). Measurement: `tests/claimworker/` (runner, notebook builder, scorer).

## Measurement
Private Kaggle T4 runs: `samyakjain092006/ai-interviewer-claimworker-granite` and `second-account/ai-interviewer-claimworker-mellum`, v1 (uncapped prompts) and v2 (2,048-token cap). Cases: 60 Test 2b (31 clean: 8 right answers, 23 wrong) + 72 Test 2 templates (all correctly `unresolved`). Each model ran every case three times: passes A and B in one process, pass C after a restart. Outputs: `runs/claimworker/kaggle/out-*-v1/`, `out-granite/`, `out-mellum/`.

| | Granite v1 | Granite v2 | Mellum v1 | Mellum v2 |
|---|---:|---:|---:|---:|
| Right answers accepted (of 8) | 6 | 6 | 7 | 7 |
| Wrong answers credited (of 23) | 2 | 2 | 6 | 6 |
| Test 2b exact relation (of 31) | 21 | 21 | 19 | 19 |
| Test 2 false credit (of 72) | 16 | 14 | 12 | 9 |
| Identical in process / after restart (of 132) | 132 / 132 | 132 / 132 | 132 / 132 | 132 / 132 |
| p95 turn, all cases | 13.50 s | **5.68 s** | 13.15 s | **6.45 s** |
| Max turn, all cases | 13.78 s | **5.83 s** | 13.50 s | **6.74 s** |
| Max turn, realistic (Test 2b) | 2.15 s | 2.23 s | 2.07 s | 2.18 s |

Before any fix, the same 23 wrong answers were credited 18 times (Granite control) and 14 times (Mellum after-data); right answers accepted were 8 and 7.

Supported by the data:
- The ClaimWorker cuts false credit on wrong answers from 18 → 2 of 23 (Granite) and 14 → 6 (Mellum), at a cost of 2 and 0 right answers respectively.
- v2 meets the latency gates (p95 ≤ 10 s, max < 20 s) with no change on Test 2b and slightly less false credit on Test 2.
- Fully repeatable across passes and a worker restart.
- Mellum labels many Test 2 template answers `contradicted` (27/72); the correct label is `unresolved`. That is no false credit, but it is a wrong verdict an interviewer would see.

## Limits
- 8 right-answer cases only; AI-drafted labels, not yet spot-checked by a person.
- Memory was not re-measured in these notebooks; the model and context are unchanged from M1b, so peak VRAM should match (Granite 4.69 GB, Mellum 8.86 GB), but this is an estimate.
- The interviewer still needs a wiring point that constructs `ClaimWorker` with the real backend for an interview run; nothing selects it by default.

GPU: about 4 × 15–20 min.

## Wiring into the adapter (added 2026-12-25)
Samyak approved making it usable ("Do it").
- `ai_interviewer/llm/adapter.py`: `HybridWorker` (the reviewed `RuleWorker` decides first; the `ClaimWorker` is asked only when the rules return nothing), `claim_worker_from_artifacts()` (the real pinned load path: tokenizer hashes, offline worker process), and `ModelInterviewer` (default model `granite4.2-3b--c`; if loading fails, it runs on rules alone and records `model_error`).
- `ai_interviewer/interviewer.py`: a finding counts as a model verdict when the worker says so (`model_verdict`), so rule decisions inside the hybrid stay confirmed. `main()` uses `ModelInterviewer` when `AI_INTERVIEWER_ARTIFACTS` is set; otherwise it behaves as before.
- Tests: `tests/test_model_adapter.py` (4). The suite passes 155 tests; the integration runner passes every case on both connections.
- **End-to-end T4 check** (`samyakjain092006/ai-interviewer-adapter-granite` v1, `tests/claimworker/run_adapter.py`): the model loaded through `ModelInterviewer` in 32.7 s with no error. Over the 60 Test 2b answers through propose → `accept()`: 6/8 right answers accepted and 2/23 wrong answers credited (the same as the ClaimWorker run); max turn 2.07 s. **Peak GPU memory 4.09 GB, child RAM 0.88 GB**, well inside the 10 GB and 12 GB gates (measured). One harmless audit-hook message appeared at notebook shutdown, after the results were written.
- Not yet done: a Kaggle submission notebook that sets `AI_INTERVIEWER_ARTIFACTS`; the current interview slice's sources (`Source`) carry no code text, so there the rules still decide everything and the claim check returns `unresolved`.
- **Code text for the refund questions (added 2026-12-25).** `Source` now carries the committed lines `first..last` in `text` (excluded from equality and repr, so citations and `accept()` behave as before). With the model adapter on, a refund answer the rules cannot decide is now checked against those committed lines instead of returning `unresolved`. The status questions already used `SourceExcerpt` with text. Test: `test_citations_are_derived_from_committed_code` now checks the text holds the committed method, not the working tree. 155 tests pass; two integration runs pass every case.
