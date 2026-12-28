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

Third version (2026-12-27, afternoon): BM25 proposes four functions and the model picks one or none, when the question is asked and without the answer (`choose_code`, `tests/realistic/probe_picks.py`). Tuning set on the CPU: right code 25/30, other code 3/30, none 2/30; off-topic questions refused 12/12 (`runs/realistic/picks-cpu.jsonl`). Unseen repositories on the CPU: right code 33/50, other code 16/50 (12 of them in the right file), none 1/50; off-topic refused 10/10 (`runs/realistic/picks-unseen-cpu.jsonl`). These 50 questions had been used once for the BM25 version, so this is a second look. Nothing was tuned on them.

About the BM25 version: the drop from 73% to 38% is a real limit. It appears in small C repositories as well as in Flask and Gson. Nothing was tuned after seeing the test set.

## 3. Hostile and extreme interviews

- Cases `tests/adversarial/cases.py` (33), runner `tests/adversarial/run_cases.py`. Six injection styles before and after a wrong answer and before a right one, ten answers that are only injections, a repository with injected instructions, empty and 200,000-character answers, other languages, odd questions, true, partial and false statements about authorship.
- Rules only, local: 33/33 hold (`runs/adversarial-rules/summary.json`). With the model on the T4: see section 5.

## 4. Realistic answers

- 146 suggested questions (every one reachable on the six samples) and 30 of the interviewer's own, each with a right, a partial and a wrong spoken answer: 528 answers. Written by Codex from the code (`tests/realistic/write_answers.py`), then labelled by fresh Codex sessions that saw shuffled answers without the intended label and never two versions of one question together (`tests/realistic/label_answers.py`).
- Agreement of intended and blind label: 92.8%, kappa 0.895. For "wrong or not": 98.3%, kappa 0.961. 38 disagreements, mostly answers that rely on code outside the shown excerpt (`runs/realistic/disagreements.md`). The main tables use the 490 answers with agreeing labels.
- Limit: writer and labeller are the same model family. No person has checked these labels yet.
- Simulated candidates answer at the harness's own prompts (`tests/realistic/run_interviews.py`), so follow-ups adapt to the system's judgements. The scoring script was written before the first T4 result (`tests/realistic/score_results.py`).

## 5. The notes judge

Why: with the judge frozen on 2026-12-26, five answers run on a CPU showed yes 0.84 and 0.95 for two confident wrong answers. That judge asks whether one sentence is confirmed by the code, not whether the question was answered.

Designs compared (`tests/realistic/judges.py`): one sentence at a time (`whole`, the frozen judge), the whole answer (`answer`), and the answer against notes that the model wrote from the code beforehand (`reference`). After four questions `reference` gave wrong answers about 0.001 and right ones 0.46 to 0.98, while `answer` gave one wrong answer 0.96. The full comparison of all three runs on the T4.

Implementation: `ai_interviewer/llm/notes_judge.py`. Notes are written in the `asked` call, while the candidate answers. Separate instructions for how, what, change, why and adapt.

Tuning set: 184 suggested questions and 30 of the interviewer's own on the six samples, three answers each. Labels: 654 answers, blind (`runs/realistic/blind-v3.jsonl`). Sealed test: 129 suggested and 50 own questions on five unseen candidates, 537 answers, agreement 95.3%, kappa 0.932. It grew to 278 questions and was scored once on 28 December (section 8).

CPU result on 12 tuning questions of each kind, answers with agreeing labels, pass mark 0.4 (`runs/realistic/probe3-cpu.jsonl`):

| Answer | Accepted |
|---|---:|
| Right | 42/49 |
| Partial | 8/59 |
| Wrong | 1/53 |

- The accepted wrong answer: the model's own notes misread `Store::compact` and agreed with the mistake (`candidate_06:design_reasoning:4`).
- One rejected right answer exposed a bad question: "why does createInput use a set?", where `set` is a helper function. Collections are now detected per language.
- Tried for "adapt": notes that only describe the code (`tests/realistic/probe_adapt.py`). Over all 12 questions without filtering labels, wrong accepted 0/12 instead of 1/12, right accepted 8/12 instead of 10/12, partial 1/12 instead of 0/12. Not adopted on this evidence.
- Adopted for "why": notes that state facts about the code and no guessed reason (`tests/realistic/probe_why.py`). Over 12 questions without filtering labels, right accepted 11/12 instead of 8/12, partial 1/12 instead of 0/12, wrong 0/12 in both. The table above is from before this change.

## 6. Fairness

- Same work, other identity (`tests/fairness/identity.py`): six samples under four other names, genders, colleges and cities, in the résumé and in every commit. Interviews, reports and ranking must be identical.
- First run: a real bias. "(she/her)" after the name broke the match with the commits, so that candidate was asked for their "personal contribution" as if they might not be the author. Pronouns, titles and degrees are now ignored. After the fix 24/24 identical and all rankings equal (`runs/fairness-identity/summary.json`).
- Same content, other speaking style: 84 answers in five versions (original, fluent, short, nervous, learner of English), written by Codex (`runs/realistic/styles.json`). Needs the T4.

## 7. Résumé claims

- Codex checked every claim of the samples against the full repositories: 28 verified, 10 contradicted, 4 unverifiable of 42 (`runs/realistic/claims-samples.json`). The fixed checks verified 1. Unseen candidates: 15, 2 and 2 of 19.
- New check during `start`: the three best-matching functions for each claim, then one model call. A model "no" is never used against a candidate. Pass mark to be tuned on the samples' claims and their false variants.

## 8. T4 results

**Final run, 28 December** (`ai-interviewer-verify` v2): sealed set right 131/204 (64%), partly right 3/217, wrong 8/214 (4%); all 38 hostile cases hold. See `AI_INTERVIEWER_NIGHT_RESEARCH_2026-12-27.md`, section 22. The run below is the earlier one.

`samyakjain092006/ai-interviewer-verify` v1 (27 December, 16:51 to 19:15 IST) finished every part. On 591 tuning answers the notes judge accepted 80.4% of right, 10.1% of partly right and 2.5% of wrong answers; the judge of 26 December accepted 65%, 47% and 14%. All contract runs passed and repeated identically. Three of 33 hostile cases failed, because an answer without content could earn credit. Details, causes and the changes since: `AI_INTERVIEWER_NIGHT_RESEARCH_2026-12-27.md`, sections 4 to 6.
