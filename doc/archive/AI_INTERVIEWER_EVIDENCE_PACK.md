# Evidence pack index (for Samyak's RESEARCH.md and SOLUTION.md)

Started 2026-12-26 by Claude Code. Facts and file pointers only; no prose for the submission documents. Every number below is copied from the linked record; check the record before quoting it.

## 0. Submitted system (30 December 2026, version 2.1)

- Judge: Qwen 3.5 9B (Q4_K_M, llama-cpp-python 0.3.37), `ai_interviewer/llm/notes_judge.py` and `gist.py`. A grade for the main idea, from the code and the model's notes: 68 of 100 confirms an answer, 40 a proposal; completeness at least 50. Verdicts, levels and ranking follow fixed rules.
- Notebook: `ai-interviewer-final` (private, Internet Off, adapter manifest `ccd12466...`).
- Final test of version 2 on six sealed candidates, scored once: right answers confirmed 121 of 156 (78%), one wrong detail 60 (38%), partly right 6 (4%), wrong 2 (1%). The first submission on the same answers: 84, 32, 5, 1. Record: `AI_INTERVIEWER_VERSION2_2026-12-28.md`.
- Version 2.1 adds the check of plans, a mark for proposals, conflicts, job adverts in other forms, and the repairs after an independent check. Record: `AI_INTERVIEWER_VERSION21_2026-12-29.md`. The sealed answers were used up by version 2; each addition was decided on other new questions.
- End to end on the T4, 30 December: 24 of 24 harness runs valid, the repeated interview identical, 41 of 41 hostile cases.
- Time and memory: `LATENCY_REPORT.md`. All comparisons: `AI_INTERVIEWER_RESEARCH_INVENTORY.md`, part C8. Requirements: `AI_INTERVIEWER_REQUIREMENT_CHECK.md`.

## 0b. First submitted system (28 December 2026, replaced)


- Judge: GLM-4-9B-0414 (Q4_K_M, llama-cpp-python 0.3.37), `ai_interviewer/llm/notes_judge.py`. Two sets of notes from the code, mean yes at least 0.50, completeness check 0.50. Verdicts, levels and ranking follow fixed rules.
- Notebook: `ai-interviewer-final` v4 (private, Internet Off, adapter manifest `7047cae4…`), run on the T4 on 28 December: exit 0, no problems. The same code as in the final verification.
- Final test (sealed set, scored once): right answers accepted 131/204 (64%), partly right 3/217 (1%), wrong 8/214 (4%, upper limit 6.6%). Record: `AI_INTERVIEWER_NIGHT_RESEARCH_2026-12-27.md`, section 22.
- Time and memory: `LATENCY_REPORT.md`. All comparisons: `AI_INTERVIEWER_RESEARCH_INVENTORY.md`, part C7. Requirements: `AI_INTERVIEWER_REQUIREMENT_CHECK.md`.

> **Sections 1 to 3 are history.** They describe the judge and notebook of 26 December. That notebook (`ai-interviewer-final` v1 and v2) broke the submission rule for the last cell and must not be submitted. The measurements below stay valid for the version they name.

## 1. System state on 2026-12-26 (replaced)

- Runtime: rules decide first (`RuleWorker`); otherwise the sentence-level claim check (`ai_interviewer/llm/claim.py`, `ClaimWorker`) via `HybridWorker` (`ai_interviewer/llm/adapter.py`). A model "supported" stays unconfirmed until a linked follow-up agrees (`Finding.confirmed`, `interviewer.py`).
- Frozen judge: `CLAIM_CONFIG` in `ai_interviewer/llm/claim.py` = GLM4-9B-0414, `whole` prompt, no examples, at most 3 sentences, `any_yes`, yes ≥ 0.8, no ≥ 0.9, margin off. Backup of the pre-freeze file: `runs/acc2/claim.py.pre-freeze`.
- Interview content per candidate: 5 understanding, 2 ownership, 2 design, 1 job-fit question (`doc/archive/AI_INTERVIEWER_INTERVIEW_COVERAGE.md`, `doc/archive/AI_INTERVIEWER_PHASE3A_GENERAL_QUESTIONS.md`).
- Final notebook: `runs/final-notebook/` → `samyakjain092006/ai-interviewer-final` (private, Internet Off). Adapter manifest 45928e7d…, the same code as the verified T4 run below. Verified on the T4 (section 2). Not yet approved by Samyak as the submission.

## 2. T4 gate evidence

| Run | Record | Result |
|---|---|---|
| Phase 2 draft (`ai-interviewer-evaluator-draft` v2) | `doc/archive/AI_INTERVIEWER_PHASE2_2026-12-25.md` | candidates 02, 03: 4/4 turns, max 0.81 s, VRAM 4.36 GB, RSS 5.29 GB |
| All 6 candidates, Granite judge (`ai-interviewer-harness-all` v3) | run log 2026-12-26 | 6/6 no problems, max 0.87 s, VRAM 4.37 GB, RSS 5.29 GB |
| All 6 × 2 fresh processes, frozen GLM judge (`ai-interviewer-harness-glm` v2) | run log 2026-12-26 16:40; `runs/harness-glm/out/` | 12/12 no problems, 4/4 turns, max 0.93 s, VRAM 6.33 GB, RSS 7.77 GB; replies identical across repeats (only paths, timings and copied `.git/index` differ) |
| Final notebook (`ai-interviewer-final` v1) | run log 2026-12-27; `runs/final-notebook/out/` | 12/12 no problems, 4/4 turns, all gates true, max 0.87 s, VRAM 6.33 GB, RSS 7.77 GB, setup 99 s; judge called on 3 turns per pass; replies identical across repeats |
| Final notebook (`ai-interviewer-final` v2, candidate for submission) | run log 2026-12-27; `runs/final-notebook/out-v2/` | 12/12 no problems, 4/4 turns, all gates true, max 0.92 s, VRAM 6.33 GB, RSS 7.78 GB, setup 97 s; log prints "repeat identical (timings and paths ignored)" for all 6 |

Gates: p95 ≤ 10 s, max < 20 s, VRAM ≤ 10 GB, RAM ≤ 12 GB, schema-valid, byte-identical repeats, no thinking output.

## 3. Judge accuracy: the decision history

| Step | Record | Key numbers |
|---|---|---|
| Baseline single-call verdicts and code-grounding check | `doc/archive/AI_INTERVIEWER_VERDICT_FIXES.md` | |
| Skeptic prompt vs claim check (Test 2b, 8 right / 23 wrong) | `doc/AI_INTERVIEWER_PROMPT_FIXES_RESULTS.md` | Granite control credited 18/23 wrong; claim check 3/23 wrong, 6/8 right. Skeptic prompt: no reliable gain |
| ClaimWorker wired in, 2,048-token cap | `doc/AI_INTERVIEWER_CLAIM_WORKER_RESULTS.md` | p95 13.5 s → 5.7 s (Granite) |
| Held-out SWE-QA, greedy judge | `doc/archive/AI_INTERVIEWER_HELDOUT_RESULTS.md` | right accepted 49%, wrong credited 32%; fair scoring: only 30/150 right answers provable from shown code (kappa 0.84) |
| Focused-claim variants | `doc/archive/AI_INTERVIEWER_PHASE3B_FOCUSED_CLAIMS.md` | whole 49/32, focus 39/23, focus_strict 52/27 |
| Iteration 1: probabilities, thresholds, 8 models | `doc/archive/AI_INTERVIEWER_ACCURACY_ITER1.md` | Mellum infeasible; screening table |
| Iteration 2: joint SWE-QA + CoSQA tune, freeze, single final test | `doc/AI_INTERVIEWER_ACCURACY_ITER2.md`; `runs/acc2/final-eval.md` | practice gap GLM +35.7, Qwen +33.3, Granite +31.2 |

Final test, run once (`runs/acc2/final-eval.md`):

| | Old default (Granite, greedy) | Frozen GLM judge |
|---|---:|---:|
| SWE-QA held-out wrong credited | 95/300 (32%) | 24/300 (8% [5–12]) |
| SWE-QA held-out provable right accepted | 27/30 (90%) | 16/30 (53% [36–70]) |
| SWE-QA held-out all right accepted | 74/150 | 31/150 (21%) |
| CoSQA test true accepted / false credited | — | 105/313 (34%) / 42/291 (14%) |

Known limits to state: provable right acceptance fell from 75% on practice to 53% on test (30 cases, wide interval). GLM beat Qwen by about one provable answer while Qwen credited half as many SWE-QA wrong answers; the pre-set rule picked GLM. CoSQA labels judge search relevance, which is looser than claim truth. The final scores replay saved probabilities rather than live runtime calls.

## 4. Datasets and labels

- SWE-QA: `lailaelkoussy/swe-qa`, Apache-2.0, revision 579a8e12…; held-out `runs/heldout/cases.jsonl` (final test), practice `runs/dev/cases.jsonl` (450).
- Provable labels: blinded double AI labelling: `runs/heldout/provable.jsonl` (kappa 0.84), `runs/dev/provable.jsonl` (kappa 0.88, 38 provable).
- CoSQA: code MIT, data C-UDA, ≥ 3 human annotators per pair, from github.com/Jun-jie-Huang/CoCLR `data/qa`; converted by `tests/cosqa/make_cases.py` → `runs/cosqa/test.jsonl` (604; 313 true, final test) and `runs/cosqa/practice.jsonl` (600, balanced, code-disjoint).
- Human spot-check still to do by Samyak: `runs/spot-check/spot-check.md` (30 cases), scorer `runs/spot-check/score.py`.

## 5. Things that failed or were dropped (for the "what failed" section)

- Skeptic prompts: no gain beyond noise (`PROMPT_FIXES_RESULTS`).
- Uncapped claim check: p95 over the 10 s gate on long template answers; fixed with a deterministic token cap.
- Mellum 2.1: infeasible in iteration 1.
- First Phase 2 T4 run interviewed nobody (no scripts); first harness-all run flagged a too-strict coverage rule.
- `ai-interviewer-harness-glm` v1: pushed with a syntax error, failed after setup; v2 fixed.
- Evaluation-only `tests/test2b/claim_check.py` still has the no-op escape map fixed in runtime `claim.py`.

## 6. Open items for Samyak

1. Spot-check the 30 labels in `runs/spot-check/spot-check.md`.
2. Approve sharing `ai-interviewer-final` v4 and its private inputs with the judges.
3. Rotate all three Kaggle keys after the hackathon.
