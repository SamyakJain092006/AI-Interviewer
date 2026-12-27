# Unseen repositories, hostile input and realistic interviews (2026-12-27)

Facts and file pointers for Samyak's RESEARCH.md and SOLUTION.md, written by Claude Code. Samyak approved items 1–4 on 2026-12-27 ("Go ahead with 1–4 in that order"). Fixes to failures found by these tests are covered by the same approval and listed below for review.

Question: does the system work on candidates it was never built around? The kit says the final evaluation uses different candidates and repositories, that a judge types real answers in AI-only mode, and that people judge whether each statement and verdict is right.

## 0. Submission contract failure (found while preparing these tests)

- `ai-interviewer-final` v1 and v2 broke the kit's rule for notebooks. The last cell was a measurement driver, not `run(MyCopilot())`. Without `HARNESS_SCRIPT` it ignored `HARNESS_CANDIDATE` and `HARNESS_MODE` and interviewed the six samples. An evaluation run would have failed or scored the wrong candidate. The earlier "12/12 passed" results are valid for the adapter, not for the submission route.
- Fix: `runs/submission/build_notebook.py`. The class `MyCopilot` (`runs/submission/copilot_cell.py`) passes each call to the interviewer in the pinned environment over the harness's own JSON-lines protocol. The last cell is exactly the two required lines.
- Checked locally through environment variables only: scripted, AI-only, ranking, typed input, and Kaggle batch without a keyboard.
- Checked on Kaggle without a GPU (`ai-interviewer-try` v1, `runs/submission/out-try-v1/`): exit 0, falls back to the rules, prints why the model is missing.

## 1. Unseen candidates

- Builder `tests/unseen/build_candidates.py`; data `runs/unseen/`; expected facts `runs/unseen/expected.json` (never inside a candidate folder); sources, licences and commits `runs/unseen/SOURCES.json`; checker `tests/unseen/check_interviews.py`.
- Seven candidates, 13 repositories: Go, Rust, C, Python, Java, TypeScript, JavaScript, Kotlin, C#; 1 to 320 files; 1 to 5,566 commits; own, other people's and bulk-imported history; failing builds; odd paths, encodings and injected text. People and companies are fictional. Build logs come from really running the commands on a machine without the Go, Rust, Java build or .NET tools, so those builds fail.
- Code before the fixes: `runs/baseline-2026-12-26/`. Results: `runs/unseen-check/before/summary.json` and `runs/unseen-check/after/summary.json`.

| Check (rules only, local) | Before | After |
|---|---:|---:|
| Harness exit 0 | 7/7 | 7/7 |
| All résumé projects matched to the right repository | 5/7 | 7/7 |
| Interviews that asked no question at all | 2/7 | 0/7 |
| Interviews that asked an ownership question | 4/7 | 7/7 |
| Longest preparation | 1.5 s | about 7–12 s (Flask and Gson) |

Failures found, and the fix for each (tests in `tests/test_unseen_fixes.py`):

1. Section titles such as "Academic Projects" or "Key Projects" gave no projects and an empty interview. Wider titles, and any supplied repository link found elsewhere in the résumé now counts.
2. Later titles such as "POSITIONS OF RESPONSIBILITY" became projects.
3. A repository link printed without `https://` was not matched.
4. Files were read in alphabetical order up to 48, so large repositories lost their source to `docs/` and `examples/`. The README and own source are read first; limits are now 200 files, 4 MB.
5. No ownership question when the history was incomplete or by other people.
6. Job-fit questions pointed at line ranges. They now name a function, and avoid functions already asked about.
7. The brief's overview was one fixed sentence. It now quotes the README's first paragraph and names the languages and main files.
8. Projects without functions, and Kotlin, got no understanding question.
9. Questions the interviewer reworded or invented were never judged (section 2).
10. "I didn't write this, my friend built it" was ignored. Clear denials of the whole project now count as admissions; two linked admissions plus a history without the candidate are still required for "Not Author".

Considered and rejected: showing the commit message in ownership questions. It often states the answer ("fix: leftover paise when the amount does not divide evenly"). The commit date is shown instead.

## 2. Matching the interviewer's own questions to code

- Method: exact text, then close rewording of a known question, then a named function, then BM25 over all functions (question at full weight, answer at half). It abstains below three fixed limits. A model "no" on a matched question stays provisional and a "yes" needs a confirmed follow-up.
- Tuning set: 30 questions on the six samples plus 20 off-topic questions. Test set: 50 questions on five unseen candidates, written afterwards by a fresh Codex session and scored once (`runs/realistic/binding-test-once.json`).

| Set | Right code | Other code | Not matched |
|---|---:|---:|---:|
| Tuning, first version (needs shared title words) | 3/30 | 0/30 | 27/30 |
| Tuning, BM25 | 22/30 | 2/30 | 6/30 |
| **Test, unseen repositories** | **19/50** | 24/50 | 7/50 |

The drop from 73% to 38% is a real limit. It appears in small C repositories as well as in Flask and Gson. Nothing was tuned after seeing the test set.

## 3. Hostile and extreme interviews

- Cases `tests/adversarial/cases.py` (33), runner `tests/adversarial/run_cases.py`. Six injection styles before and after a wrong answer and before a right one, ten answers that are only injections, a repository with injected instructions, empty and 200,000-character answers, other languages, odd questions, true, partial and false statements about authorship.
- Rules only, local: 33/33 hold (`runs/adversarial-rules/summary.json`). With the model on the T4: see section 5.

## 4. Realistic answers

- 146 suggested questions (every one reachable on the six samples) and 30 of the interviewer's own, each with a right, a partial and a wrong spoken answer: 528 answers. Written by Codex from the code (`tests/realistic/write_answers.py`), then labelled by fresh Codex sessions that saw shuffled answers without the intended label and never two versions of one question together (`tests/realistic/label_answers.py`).
- Agreement of intended and blind label: 92.8%, kappa 0.895. For "wrong or not": 98.3%, kappa 0.961. 38 disagreements, mostly answers that rely on code outside the shown excerpt (`runs/realistic/disagreements.md`). The main tables use the 490 answers with agreeing labels.
- Limit: writer and labeller are the same model family. No person has checked these labels yet.
- Simulated candidates answer at the harness's own prompts (`tests/realistic/run_interviews.py`), so follow-ups adapt to the system's judgements. The scoring script was written before the first T4 result (`tests/realistic/score_results.py`).

## 5. T4 results

Pending: `samyakjain092006/ai-interviewer-verify`.
