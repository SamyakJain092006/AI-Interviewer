# Prompt fixes 5 (skeptic) and 3 (claim check): results

Written 2026-12-25. Implementation by a Claude subagent; runs scored and written up by Claude Code. Facts only, no decision; Samyak decides and writes RESEARCH.md and SOLUTION.md.

## What was tested
- **Fix 5, skeptic prompt** (`prompts.py` modes `skeptic`, `after_data_skeptic`; variants `granite4.2-3b--skeptic`, `mellum2.1-12b-a2.5b--skeptic`, `mellum2.1-12b-a2.5b--after-data-skeptic`). Same output schema; the instructions tell the model to look for disagreement first and give `supported` only when a specific excerpt line confirms the claim.
- **Fix 3, claim check** (`tests/test2b/claim_check.py`, evaluation only). One call per answer sentence: "Does the shown code confirm this sentence?", constrained to `yes`/`no`/`cannot_tell`. The answer is `supported` if at least one sentence gets `yes` and none gets `no`, `contradicted` if any gets `no`, and `unresolved` otherwise.
- Cases: the 60 Test 2b cases (scored on the 31 clean ones: 8 right answers, 23 wrong) and the 72 Test 2 template cases (all correctly `unresolved`). One private Kaggle T4 run per model: `samyakjain092006/ai-interviewer-fixes-granite` v1 and `second-account/ai-interviewer-fixes-mellum` v1. Controls were re-run in the same notebooks.
- "checked" = after the new code check (`quote_grounded`, `AI_INTERVIEWER_VERDICT_FIXES.md`) as the shipped worker applies it. The claim check has no quote, so its "checked" row only adds the empty-answer and span rules.
- Scorer: `tests/test2b/score_fixes.py` → `runs/prompt-fixes/scores.json`. Outputs: `runs/prompt-fixes/kaggle/res-granite/fixes/`, `res-mellum/fixes/`.

## Results

| Arm | Right accepted (of 8) | Wrong credited (of 23) | Test 2 false credit (of 72) | p95 per answer, realistic (Test 2b) | Calls per answer |
|---|---:|---:|---:|---:|---:|
| Granite control, raw / checked | 8 / 8 | 18 / 14 | 44 / 19 | ≈2.6 s | 1 |
| Granite skeptic, raw / checked | 8 / 5 | 17 / 7 | 46 / 19 | ≈2.6 s | 1 |
| **Granite claim check** | **6** | **3** | **18** | **1.9 s** (max 2.2) | 2.0 |
| Mellum after-data, raw / checked | 7 / 6 | 14 / 5 | 22 / 15 | ≈2.6 s | 1 |
| Mellum after-data-skeptic, raw / checked | 8 / 6 | 15 / 6 | 33 / 12 | ≈2.7 s | 1 |
| Mellum skeptic, raw / checked | 6 / 2 | 17 / 4 | 38 / 16 | ≈2.7 s | 1 |
| **Mellum claim check** | **7** | **6** | **7** | **2.4 s** (max 2.8) | 2.0 |

The fresh controls reproduce the earlier runs (Granite control 8/18/45 → 8/18/44; Mellum after-data 7/14/24 → 7/14/22), so the notebooks match.

Supported by the data:
- **The skeptic prompt does not help.** Raw, it credits as many wrong answers as the control (17 vs 18 of 23). Combined with the code check it credits fewer wrong answers but also rejects more right ones (Granite 5/8, Mellum 2/8). Paired differences against the controls are within noise (sign tests p ≥ 0.06).
- **The claim check is the first change that separates right from wrong answers.** Granite accepts 6/8 right answers and credits 3/23 wrong ones (control: 8/8 and 18/23). Mellum accepts 7/8 and credits 6/23 (after-data: 7/8 and 14/23). On Test 2 it gives the lowest false credit of any arm (Mellum 7/72).
- **Latency:** on realistic answers each claim-check turn took at most 2.2 s (Granite) and 2.8 s (Mellum). On the Test 2 template cases, which run up to 55,000 characters and 4,096 prompt tokens, a turn had up to 8 sentence calls and the p95 reached 18.8 s and 23.2 s, over the 10 s limit. A cap on the sentences checked (for example the 3 that name the most code terms) would bound a turn at roughly 3 × 4.7 s worst-case per call; this is not yet measured.

## Limits
- 8 right-answer cases only; the "right accepted" column is weak evidence (one case = 12.5 points).
- AI-drafted labels, not yet spot-checked by a person.
- The claim check exists only as evaluation code; it is not wired into `LLMWorker`. It also yields no quote span, so the interviewer's evidence pointer would have to be the checked sentence.
- One run per arm; no reproducibility pass for the new arms.

GPU: about 30 + 35 minutes. Quota left at 07:35 UTC: main 10.52 h, second-account 25.45 h (reset 2026-12-26).
