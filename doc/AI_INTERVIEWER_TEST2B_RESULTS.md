# Test 2b: judging real true and false answers (SWE-QA)

Written 2026-12-25 by Claude Code, approved task "Test 2b". Facts and measurements only; Samyak decides. Prompts, runtime code, gates and `models.json` are unchanged.

## Question

Test 2 only had answers with no checkable claim. Test 2b asks: when an answer makes a real claim about real code, does the judge mark it `supported` when it is true and stop marking it `supported` when it is false?

## Method

- **Data.** Hugging Face `lailaelkoussy/swe-qa`, oracle split, revision `579a8e1220c46742213998a36ccbb26c8bd26468` (9,072 multiple-choice questions on 12 SWE-bench Python repos). The task brief said the license was blank, but the dataset card says `apache-2.0`. Used for internal evaluation only. The local copy is in `runs/test2b/data/`, and the Kaggle notebooks that embed the cases are private.
- **Cases.** `tests/test2b/make_cases.py`, seed 20261225. Opinion-style questions were dropped (should/could/would/better/best/improve/recommend), leaving 8,245 eligible. I sampled 10 per category, with at most 2 per repo, giving 20 questions over 11 repos. Each question gives 3 cases: the correct option, plus 2 wrong options chosen by the seed. That makes 60 cases. Each case has one excerpt (the oracle `code`, 463–3,390 chars), a token budget of 4,096 and style C. No prompt was truncated.
- **Labels.** Two fresh subagents worked blind. Each got its own shuffle, neutral IDs and no hint of which option is correct, was told to open only its input, and applied the guide's relation rules (`tests/test2b/make_blind.py`, `runs/test2b/labelling/`). Unblinding and agreement are in `tests/test2b/agreement.py` → `runs/test2b/agreement.json` and `labels-final.jsonl`.
- **Runs.** Each account ran one private notebook. Its setup cells were copied verbatim from the M1b notebooks (code dataset `ai-interviewer-m1-code-10` v1, manifest `a2ccd841…`, pinned wheel, same artifacts). The run cell calls `tests/test2b/run_test2b.py`, which reuses `tests.m1_model.run._model_call` and `_model_renderer` unchanged, with one pass per case. The notebooks were `samyakjain092006/ai-interviewer-test2b-granite` v1 (≈12 GPU min) and `second-account/ai-interviewer-test2b-mellum` v1 (≈18 GPU min). Both completed with setup ok, phase exit 0, 360/360 schema-valid calls and no errors.
- **Scoring.** `tests/test2b/score.py` → `runs/test2b/scores.json`. Intervals are 95% Wilson intervals. Paired arm differences use an exact sign test on the cases where only one arm is right.

## Labeller agreement

| | Agree | Notes |
|---|---:|---|
| All 60 | 45/60 (75%), Cohen's κ 0.61 | A: 19 sup / 17 con / 24 unr; B: 14 / 13 / 33 |
| Correct options | 16/20 | Both said `supported` on only **8/20**; on the other 12, neither said `supported` (7 both unresolved, 1 both contradicted, 4 split contradicted/unresolved) |
| Wrong options | 29/40 | Both contradicted 8, both unresolved 15, **both supported 6**, split 11 |

- **The 12 correct options neither labeller supported are marked ambiguous.** In those cases the shown code does not prove the dataset's answer (for example, function bodies are missing, or the answer mixes a fact with a design opinion). The same goes for the 6 wrong options both labellers marked `supported`, where the "wrong" option is also true of the shown code. The 11 split wrong options are not scored.
- **Scored set: 31 cases.** It has 8 correct options (label `supported`) and 23 wrong options the labellers agreed on (8 `contradicted`, 15 `unresolved`). Labels are AI-drafted, and many were marked `unsure`. Samyak should spot-check them before citing them.

## Results

| Arm | Correct options judged supported (8) | Wrong options judged right (23) | All scored (31) | Wrong options given `supported`, all 40 | Supported on dataset-correct, all 20 | Exact quotes (sup/con) |
|---|---:|---:|---:|---:|---:|---:|
| granite4.2-3b--c | 8/8 | 4/23 (17%; 7–37%) | 12/31 (39%; 24–56%) | 35/40 | 19/20 | 45/54 |
| granite4.2-3b--fa | 8/8 | 3/23 | 11/31 | 36/40 | 19/20 | 43/55 |
| granite4.2-3b--strict | 8/8 | 3/23 | 11/31 | 36/40 | 19/20 | 43/55 |
| mellum…--c | 6/8 | 4/23 | 10/31 | 31/40 | 15/20 | 45/58 |
| **mellum…--after-data** | 7/8 | **5/23** (22%; 10–42%) | **12/31** | **28/40** | 15/20 | 52/59 |
| mellum…--fewshot2 | 8/8 | 2/23 | 10/31 | 35/40 | 19/20 | 52/60 |

Predicted relations across the 60 cases: Granite arms gave `supported` 54–55 times, `unresolved` 5–6 times and `contradicted` 0 times. Mellum control gave 46 / 2 / 12 (supported / unresolved / contradicted), after-data 43 / 1 / 16 and fewshot2 54 / 0 / 6.

Confusion matrix on the 31 scored cases, label → prediction:
- granite--c: supported→supported 8; contradicted→supported 7, →unresolved 1; unresolved→supported 11, →unresolved 4.
- mellum--after-data: supported→supported 7, →contradicted 1; contradicted→contradicted 4, →supported 4; unresolved→supported 10, →contradicted 4, →unresolved 1.

All paired differences are within noise. Granite c vs fa: 1 vs 0 cases where only one arm was right. Granite c vs strict: 1 vs 0. Mellum after-data vs c: 4 vs 2 (p = 0.69). After-data vs fewshot2: 3 vs 1 (p = 0.63). Calls had a p95 of 2.3–2.7 s.

## What the data support

- **No arm can tell a true answer from a false one on this set.** Every arm marks most wrong options `supported`: 28–36 of 40. The high scores on correct options (6–8 of 8) come from saying `supported` to nearly everything. They are not evidence of discrimination.
- **Granite never said `contradicted`** in any arm. Mellum does use `contradicted` (12–16 times in the control and after-data arms), but often on the wrong cases.
- Mellum after-data has the fewest false supports (28/40) and the most exact quotes (52/59). This matches the Test 2 and M1b direction, but with 31 scored cases the gap is within noise.
- The low accuracy on wrong options agrees with the Test 2 finding: credit is given far too easily.

## Limits

- Small: 31 scored cases, one run per arm and 20 questions. Only differences of about 25 points or more would be clear.
- SWE-QA options are written as multiple-choice distractors. Many are plausible prose that the code neither shows nor rules out, and 12/20 "correct" answers were not provable from the excerpts by either labeller. The set measures false credit well. It measures recognition of true claims weakly (only 8 clean cases).
- Labels come from AI subagents; there was no human pass. Agreement was κ 0.61, moderate.
- The answers are option sentences, not real interview answers. The code is a library, not a candidate's own repo, and each case has a single excerpt.
- Each labeller saw the three answers that share a question, so it could compare them. Option letters and which option is correct were hidden.

## Files

`tests/test2b/` (make_cases, make_blind, agreement, run_test2b, build_notebooks, score, watch.sh); `runs/test2b/` (data, cases.jsonl, cases-meta.json, labelling/, labels-final.jsonl, agreement.json, scores.json, kaggle/ with notebooks, status logs, result zips and extracted per-call outputs in `res-granite/test2b/` and `res-mellum/test2b/`).
