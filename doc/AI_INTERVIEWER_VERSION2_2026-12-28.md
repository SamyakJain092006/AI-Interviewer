# Version 2 of the judge: experiments and rules

Branch `improve-v2`. The submitted system (branch `main`, adapter manifest `7047cae4…`) stays frozen until the last rule below is met.
Samyak asked on 28 December for further improvement without disturbing the finished notebooks, and for the GPU runs to use the second account.

## Why
The sealed set of 28 December is opened: 131 of 204 right answers accepted (64%), 8 of 214 wrong ones (4%). It is now development data, like the tuning set.
Codex and Claude Code read all 174 wrong decisions of that run separately. Main cause by Codex's count: 80 misreadings of the code, mostly on "what happens when" questions; 24 completeness or true-fragment errors; 21 pulled down by the second view; 19 unclear questions; 14 diffs; 9 missing second notes; 6 missing evidence; 1 disputed label.

## Changed without an experiment
- A second view whose notes could not be written counted as a yes of 0. It now says nothing. On the stored scores this accepts 7 more of 390 right answers and no other answer. Found on these data, so exploratory.
- The report quotes words aimed at the grader. The brief has one line on commit dates that do not fit together. Neither changes a level, verdict or rank (`tests/test_neutral_notes.py`).

## Rules, written 2026-12-28 12:25 IST before any result
Development data: questions the system asks, both opened banks, labels agree: 390 right, 427 partly right, 421 wrong answers. Baseline with the fix above: 286, 8 and 14 accepted.

| Candidate | What changes | Adopt if |
|---|---|---|
| T1 | The first notes for "how" and "case" questions follow the code line by line | on those questions at least 5 points more right answers, and no more wrong plus partly right ones than now |
| T2 | Second view of "next" questions keeps the scenario; commits shown as old and new version | at least 2 more right answers and no more wrong or partly right ones, each judged alone |
| T3 | Other wording of the completeness check | at least 2 more right answers, and at most as many wrong plus partly right ones |
| T4 | For a complete answer that is not accepted, the model works out the case with the answer in view | mark chosen from 0.5, 0.7, 0.9, 0.95, 0.99 on all candidates but one and scored on that one: at least 5 points more right answers, at most 2 more wrong and 2 more partly right ones |
| Q | Qwen 3.5 9B in place of GLM, same design | marks chosen in the same way: at least 5 points more right answers with no more wrong ones, and RAM, VRAM and time inside the gates |

Time: `asked` and `record` p95 at most 10 s, always under 20 s.

**Final rule.** Six new candidates (five genuine authors, one with a classmate's project) are written by Codex and stay unread until version 2 is frozen. Both versions are then scored once on them. Version 2 replaces the submitted one only if it accepts at least 4 points more right answers, at most 1 point more wrong ones and at most 1 point more partly right ones, and passes every local suite and the contract runs. Otherwise the submitted version stays.

## First feedback from a person (28 December, about 12:40)
The first tester tried the submitted version. Samyak passed on: feedback too thin, too many "not confirmed" and nothing confirmed, show scores and not only a label, perhaps lower the marks. The session file was not available, so the single answers were not checked.

**Stage 1, no new model call** (branch `improve-v2`):
- Two visible scores for each judged answer, correctness and completeness, with their marks. In the feedback, the report and its list of heuristics.
- The feedback now has the result, the scores, the model's own reading of the code with the lines to compare it with, what the answer shows on the skill scale, and where the interview stands. In AI-only mode the reading of the code is left out, because the next question can be about the same code.
- Right but incomplete answers earn level 1 of understanding instead of nothing. They count nowhere else: not for job fit, the verdict or the ranking.
- The mark for correctness goes from 0.50 to 0.40. Chosen on the opened data as the lowest mark with at most 5% of wrong answers accepted, after seeing the table, so exploratory:

| Mark | Right confirmed (390) | Partly right confirmed (427) | Wrong confirmed (421) |
|---:|---:|---:|---:|
| 0.50 (with the missing-notes fix) | 286 (73.3%) | 8 (1.9%) | 14 (3.3%) |
| **0.40** | **299 (76.7%)** | **13 (3.0%)** | **20 (4.8%)** |
| 0.35 | 307 (78.7%) | 13 (3.0%) | 25 (5.9%) |
| 0.25 | 316 (81.0%) | 16 (3.7%) | 32 (7.6%) |

  Another 36 partly right answers, 2 right and 3 wrong ones get level 1. The figures come from the stored scores of the T4 run of 28 December; the calls to the model are the same.
- One question for each function when a file exists in several copies (seen in a real repository).

**Stage 2, needs the T4** (`tests/realistic/probe_compare.py`): the model writes one sentence on what fits and one on what is missing, then chooses yes, partly, no or cannot tell. Adopted only if, on the same answers, it confirms at least 5 points more right ones with no more wrong ones than stage 1, or the same with clearly better explanations when 40 of them are read by hand, and `record` stays inside the time gate. A first look on the CPU showed the danger: with wrong notes the sentence about the gap was wrong too.

## The session itself (28 December, 13:15)
Two sessions of the submitted version, 12 answers that were judged and one "I dont know". Read against the code by Claude Code: in the first session about 2 right, 6 partly right with a wrong detail or a missing point, 1 vague; in the second 1 right and 2 partly right. **The system confirmed none and called 7 of the 12 a conflict with the code, 4 of them as settled.** The transcripts stay on Samyak's computer.

What this says about the benchmark: its answers are cleanly right, partly right (true but incomplete) or wrong. Real answers mix a right main point with a wrong detail, spelling mistakes and names that are nearly right. The benchmark figure of 1% right answers called wrong does not carry over.

Changed at once: a single model check no longer says "conflicts with the code". It says that the answer may differ, counts nothing against the candidate, and shows as unclear. Only a second conflicting answer about the same part makes it a conflict (`tests/test_scores.py`, `ConflictTests`).

## Stage 3: checking each statement (rule written 28 December, 13:34, before the T4 result)
`tests/realistic/probe_statements.py`: the model writes the answer as one to four short statements in plain English, then each one is checked against the code alone. Score: the mean of yes / (yes + no) over the statements that the code can settle.

First look on the CPU, eight real answers read by hand before: a mostly right one 56 of 100 instead of "conflicts", two partly right ones 44 and 71, two vague or wrong ones 2 and 20. Two misses: "returns nothing" was right and got 6, and the purpose of the project got 15. So the model still misreads some code.

**Rule.** 1,130 answers from the opened data. Two candidates: the statement score alone, and its mean with the first view. For each, the mark is the lowest one with at most 5% of wrong answers confirmed. Adopted if either
- it confirms at least 5 points more right answers than stage 1 (76.7% at 4.8% wrong), or
- it is within 2 points of stage 1 on right answers with no more wrong ones, because it also shows which part is right and which is not.

The weaker speaking styles may not lose more than 10 points against the original wording. `record` must stay at p95 10 s or less and always under 20 s. If neither candidate passes, the statements are not used for the score.

## Results of the first two runs (28 December, 16:35)
`ai-interviewer-v2-trace` and `ai-interviewer-v2-compare-a`, T4, second account. Scripts `runs/exp/score_trace.py` and `score_compare.py`. Every candidate fails its rule:

| Candidate | Right confirmed | Partly right | Wrong | Decision |
|---|---|---|---|---|
| T1: notes that follow the code line by line ("how" and "case", 279 / 301 / 303) | 221 → 221; mean with the first view 223 | 3 → 3 | 12 → 19; mean 11 | Rejected: 5 points more were asked for |
| T2: second view of "next" questions keeps the scenario (18 / 21 / 21) | 4 → 10 | 0 → 0 | 0 → 3 | Rejected: no more wrong ones allowed. Worth another look with more questions |
| T2: commits as old and new version (33 / 37 / 37) | 27 → 29 | 10 → 11 | 6 → 8 | Rejected |
| T3: other wording of completeness (all) | 299 → 248 | 13 → 4 | 20 → 15 | Rejected |
| T4: work the case out with the answer in view | 20 more at 0.9 | 5 more | 25 more | Rejected |
| Stage 2: sentence on what fits and what is missing, then a graded verdict (opened set) | 68.6% → 65.7% at 5% wrong | 2.0% → 2.6% | 4.7% → 4.7% | Rejected |

Reading the sentences of stage 2 matters more than the numbers: for right answers the model often writes a gap that is false ("the code does not return false when map2 is null", which it does). Such sentences would mislead an interviewer, so generated explanations of the difference are not shown.

The Qwen run stopped at the start: the test script always loaded GLM. It has not been repeated.

## New questions (28 December, 14:10)
Samyak asked why the questions sound alike. They are fixed sentences filled in by rules, and most asked about one function. The kit's own example asks about the whole project. Changed on this branch:
- Each project opens with the way through it (`ai_interviewer/flow.py`). The judge reads the starting function with the project's own functions that it calls. One function is the follow-up of a vague answer.
- The design question takes a technique that the résumé names and the code uses (`ai_interviewer/choices.py`): "Your résumé mentions "Histogram" for a diff viewer. Why did you choose it, what was the alternative, and what does the choice cost you?"
- A change whose commit message mentions a fix is asked about as a problem that was solved. The message itself is not shown.
- Job questions prefer the function where the topic fills most lines. Three wordings for each kind.

**Not measured yet:** how well the judge scores answers to these questions. They need new answers and labels.

## A second person (28 December, 16:40)
The second tester stopped the interview. Reported through Samyak: the questions repeat, they are about single lines and not the overview, and correctness always showed 0 however good the answer was. No transcript.

The scores of the first session show the same: the first yes or no gave a mostly right answer 0.001. On the written benchmark only 5% of right answers are that low. **The benchmark answers are too exact to show this.** One function in The second tester's project has 48 lines of administration script, which no author remembers in detail.

**Stage 4, rule written before the result** (`tests/realistic/probe_gist.py`, account of Samyak): one short call that chooses a grade for the gist instead of yes or no: A right, B right with a wrong side detail, C a small part, D wrong, E nothing to check. Three inputs: code, code and notes, notes only. Values A 1, B 0.75, C 0.35, D 0, E 0. It is compared with the statement score and with the mean of both.

The answers of real style decide first: 12 judged ones of the first session, read against the code by Claude Code, and 11 written by Claude Code in the same careless style for questions of the second one (3 right, 3 mixed, 2 partly right, 3 wrong). A candidate is considered only if
- every right and mixed answer of these 11 scores higher than every wrong one, except for at most two pairs, and
- on the 1,130 benchmark answers it confirms at least as many right ones as stage 1 (76.7%) at a mark with at most 6% of wrong ones.

Among the candidates that pass, the one with the most right answers wins; with a difference under 2 points the faster one.

## Result of stage 3 (28 December, 17:26): rejected
`ai-interviewer-v2-statements`, T4, 1,130 answers. At most 5% of wrong answers confirmed:

| Score | Right | Partly right | Wrong |
|---|---:|---:|---:|
| Stage 1 (now) | 76.7% | 3.0% | 4.8% |
| Statements, checked with the question | 47.2% | 25.6% | 4.8% |
| Statements, checked without the question | 17.2% | 19.1% | 4.8% |
| Mean of the first view and the statements | 69.7 to 72.3% | 3.0 to 5.0% | 4.8% |

Wrong answers are mostly made of true statements around one false one (mean score 39 to 44 of 100), so the share of true statements says little about the main point. It also takes 12.6 s at p95. The look at one person's answers was too small to show this. The code stays switched off.

## Rule of stage 4, changed on 28 December at 17:35, before any of its results
91 questions of the new kind (whole project, techniques of the résumé, fixes, some functions) now have four answers by Codex: right, partly right, wrong, and **mixed**: typed in a hurry, the main point right and one detail wrong. This set is closer to the two people than the old benchmark, so it decides:
- a mark must exist at which at most 6% of the wrong answers are confirmed and at least 70% of the right and mixed ones together,
- the order of the 11 hand-written answers stays as written above,
- on the old benchmark at least 70% of right answers at that same mark, with at most 8% of wrong ones.

If nothing passes, the mark and the wording stay as in stage 1 and the interviewer sees the score as uncertain.

## Results of stage 4, first part (28 December, 19:50): the old benchmark and the answers in a real style
`ai-interviewer-v2-gist`, T4, 1,154 answers. The score of the current version put 3 of 18 pairs of the hand-written answers in the wrong order, each of the three graded inputs 0 of 18, so all three pass that point. On the old benchmark (at least 70% of right answers, at most 8% of wrong ones):

| Input of the grade | Best mark within the limit | Right | Partly right | Wrong | Passes |
|---|---:|---:|---:|---:|---|
| Code and notes | 0.95 | 71.8% | 6.5% | 7.4% | yes, only near this mark |
| Notes only | 0.93 | 69.7% | 0.5% | 6.7% | just below |
| Code only | 0.97 | 72.1% | 1.5% | 9.3% | no |

A mark between two rows of a table like this is read from the same file, not chosen after the deciding set. The 91 new questions decide next (`runs/exp/score_new.py`, written before their results; all answers count, the table for answers with an agreeing blind label is shown for information only).

**Two more candidates, added on 28 December at 19:55 while the deciding run was still going:** the mean of the yes or no score of now and the grade, with (code and notes) or (notes only). On the old benchmark at mark 0.60 they confirm 78.7% and 79.0% of right answers, 5.5% and 2.0% of partly right and 7.6% and 7.1% of wrong ones; the 11 hand-written answers are in the right order. They have to pass the same rule. They cost one more short call.

## Result of stage 4 with GLM (28 December, 20:00): nothing passes
`ai-interviewer-v2-newq`, T4, 364 answers to the 91 new questions, all of them counted. The lowest mark with at most 6% of wrong answers confirmed:

| Score | Mark | Right and mixed together | Right | Mixed | Partly right | Wrong |
|---|---:|---:|---:|---:|---:|---:|
| Now (first view only) at its mark | 0.40 | 64% | 85% | 43% | 4% | 4% |
| Now, lowest allowed mark | 0.30 | 68% | 88% | 47% | 4% | 5% |
| Grade from code | 0.99 | 46% | 74% | 18% | 2% | 1% |
| Grade from code and notes | 0.95 | 65% | 86% | 44% | 4% | 4% |
| Grade from notes | 0.94 | 55% | 81% | 30% | 2% | 5% |
| Mean of now and grade (code and notes) | 0.63 | 67% | 88% | 46% | 4% | 5% |
| Mean of now and grade (notes) | 0.61 | 68% | 89% | 47% | 3% | 5% |

The rule asks for 70%, so no graded score is adopted and the scoring stays as in stage 1. Only among the answers whose blind label agrees would the two means reach it (76% and 74%); the rule counts all answers, so this changes nothing. The grade gives half marks to mostly right answers, but also to wrong ones (mean 54 to 64 of 100), which is why it does not separate them better. On the new questions the present score already confirms 85% of right answers, so most of the gain comes from the questions. The same answers with Qwen 3.5 9B are still running and are judged by the same rule.

## Stage 4 with Qwen 3.5 9B (28 December, 20:20): the first part passes
`ai-interviewer-v2-newq-qwen`, T4, the same 364 answers, prompts and rule. Lowest mark with at most 6% of wrong answers confirmed:

| Score | Mark | Right and mixed together | Right | Mixed | Partly right | Wrong |
|---|---:|---:|---:|---:|---:|---:|
| Yes or no | 0.08 | 81% | 95% | 67% | 4% | 5% |
| Grade from code | 0.77 | 65% | 87% | 43% | 1% | 5% |
| Grade from code and notes | 0.62 | 83% | 92% | 74% | 2% | 5% |
| Grade from notes | 0.68 | 80% | 89% | 70% | 1% | 5% |
| Mean of yes or no and grade (code and notes) | 0.31 | 88% | 95% | 81% | 3% | 5% |
| Mean of yes or no and grade (notes) | 0.42 | 82% | 93% | 70% | 3% | 5% |

**How the rest is decided, written before the old benchmark ran with Qwen:** all three points of the rule of 17:35 stay. "First yes" and completeness now also come from Qwen for the old benchmark. For every score the marks 0.05 to 0.99 are tried in steps of 0.01, and a score passes when at least five marks in a row satisfy both the new and the old limits, so that no single lucky mark wins. Its mark is the middle of the longest such row. Among passing scores the one with the most right and mixed answers on the new questions wins at its own mark, with a difference under 2 points the one with fewer calls. The winner then has to stay inside the time and memory limits, give identical repeats, hold all hostile cases, and pass the final rule on the six sealed candidates. In the first round Qwen 3.5 9B missed the limits because the model had to write ten questions in one call; this system does not ask it to.


## The third session (28 December, evening): three right answers scored 0 to 5
Samyak tried the new questions with GLM. Six of nine judged answers were confirmed (78 to 97 of 100). The other three were right as well, and the fault was in what they were compared with:
- A question about a whole project was judged with only the function where one program starts. In one project that was a side experiment, in the other a small self-check, while the answer followed the README's own description.
- A commit that only edited comments and moved a function was asked about as a change of a function whose code was the same. The answer said so and got 0.

Changes: the judge of a whole-project question reads the start, what the README says about how the project works, one line per main file, and the called functions as far as they fit. The README is cited as evidence, and a confirmed answer notes that the README tells much of this too. Edited comments and code that only moved within a file are no longer changes, and a question names a function only when code inside it changed. This changed 6 of 91 opened questions (left out from now on) and 4 of 134 sealed ones (left out for both versions, by the program, without reading them); 7 opened questions keep their text and get the wider comparison.

**Rule, written before the result:** the wider comparison stays if, on those 7 questions (28 answers), it confirms at least as many right and mixed answers as before and at most one of 7 wrong ones, and if it confirms both answers of the session and none of the four wrong ones written for the same questions.

**Added at 21:55, still before any result.** A fourth case from the first tester, in AI-only mode: an account of a whole project got 0 for correctness. It was compared with the two lines of `main` and, through a wrong lookup, with a function of the same name in a folder of old experiments. Read against the code, everything in the answer that can be checked is right (the program runs nested in another compositor with its own socket; the first version used rectangles with focus and stacking), while the steps from a client to the screen are missing, and the plans at the end cannot be checked. A fair result is "right, but incomplete". A call now means the module it names, then the caller's file, then the closest folder; a project starts in its own folders before experiments, benchmarks and older versions. For the rule above the case counts as passed when its correctness reaches the mark, whatever the completeness, and none of the two wrong answers written for it is confirmed.

## More kinds of questions and the right files everywhere (28 December, 22:10)
The full record of the first tester's AI-only session (nine judged answers): average correctness 19 of 100. Read against the code, six answers are right, one is right but incomplete, one is mostly right about its reasons, and one mixes right and wrong parts. Causes: three times the wrong files (a folder of old experiments, once under a shortened path that fits two files), once a reason that no code shows, and otherwise a model that is too strict with informal wording.

Changes:
- Side folders (old, legacy, experiments, red team, benchmarks and similar) come after the program's own folders for every kind of question. They still count when there is nothing else.
- A short file name that fits two files is written in full.
- A design question about a technique is also compared with what the README says about it. `shm`, `mmap`, `bisect` and similar short names count as the technique the résumé writes out.
- Only the first project is told from start to end. The others get another kind: main parts, limits, what can go wrong, how two functions divide the work, what a type holds, what the tests check. No kind comes twice in one interview. Commit, job and test questions have more wordings.
- No third question in a row about the same function.

340 unit tests became 346, integration 7 of 7, hostile answers 38 of 38, résumé attacks none.

**Rule for the new kinds, written before their result** (`ai-interviewer-v3-questions`, 87 questions, 348 answers by Codex, both models): with the scoring that is adopted, at its mark, a kind of question stays judged when it confirms at least 60% of its right answers and at most one wrong answer in eight, over at least four questions. A kind that fails is still asked, but its answer is recorded and not scored, until its evidence is better. All kinds together have to stay at or under 6% of wrong answers.

## The submitted version on the 91 new questions (28 December, 23:00)
`ai-interviewer-v2-final-old`, T4, the frozen submission (manifest 7047cae4): right 78%, mixed 37%, partly right 2%, wrong 3% confirmed; 11 of 91 mixed answers were called a conflict. The run also scored the sealed answers. They stay unread until version 2 is frozen; only the number of rows (536) was looked at.

## Fourth session (28 December, 23:15): right files, strict model
A second tester (AI-only, GLM, corrected files): six judged answers, average correctness 3 of 100. Read against the code four are right (13, 4, 2 and 1 of 100) and two give no reason (0 and 0). Nothing was wrong with the evidence, so this is the model alone. Three questions about commits got no answer.

Changes from the tester's remarks:
- A question about a commit quotes the lines that changed, and the notebook shows the diff without the commit message. The price: what the old code did is no longer a test of memory, so only the reason still tells the author apart. Only the first project's commit comes early, the others last, and after a commit question without an answer no other commit is protected.
- "Why did you choose a lexer?" has no real alternative. Lexers, parsers, pipes and ordinary words with a hyphen are no longer asked about as choices.

Half of the old benchmark (468 answers) with Qwen: the grade from code and notes passes at marks 0.62 to 0.71: 86% of right, 1% of partly right and 4.6% of wrong answers; on the new questions 91% of right, 66% of mixed, 1% of partly right and 5.5% of wrong ones at 0.67. The other half is queued. **Before the rule is complete, this scoring runs as a marked trial in two practice notebooks. The submission is unchanged.**


## Stage 4 with Qwen, complete (29 December, 09:00)
Old benchmark, both halves (1,010 answers), and the 364 new answers. Rule of 28 December: at least five marks in a row that meet all limits.

| Score | Marks that pass | New: right + mixed | New: wrong | Old: right | Old: wrong |
|---|---|---|---|---|---|
| **grade from code and notes** | 0.64 to 0.71 → **0.68** | **75.8%** | 5.5% | 86.9% | 5.7% |
| mean of first yes and grade from notes | 0.47 to 0.54 → 0.51 | 72.0% | 2.2% | 87.7% | 5.7% |
| mean of first yes and grade from both | 0.41 to 0.47 → 0.44 | 71.4% | 5.5% | 87.9% | 6.7% |
| grade from notes | 0.74 to 0.79 → 0.77 | 71.4% | 5.5% | 74.6% | 7.4% |
| first yes | 3 marks only | | | | |
| grade from code | none | | | | |

The first wins by more than 2 points. The mark moves from the provisional 0.67 to 0.68. The 11 hand-written answers: 0 of 18 pairs in the wrong order. A second run on another machine gave the same marks.

**New kinds of questions** (87 questions, 348 answers) at 0.68: 79% of right, 39% of mixed, no partly right and no wrong answer confirmed. All nine kinds pass their rule (failure 8 of 9 right, how two functions divide the work 9 of 10, changes 11 of 12, limits 8 of 10, parts 7 of 8, how 5 of 6, one concrete input 7 of 10, tests 9 of 13, state 5 of 8). With GLM five of the nine fail.

**The wider comparison of whole-project questions fails its rule.** The seven questions pass (right 7 of 7, mixed 6 of 7, wrong 0 of 7; before 6, 4 and 0). None of the written wrong answers is confirmed. But one of the two real answers of the session stays at 51 and the answer of the first tester at 21, and the rule asked for both. What follows is open.

**Real spoken answers are harder than written ones.** Three sessions hold 18 answers that are right by the code and that both models scored: Qwen at 0.68 confirms 10, GLM 9 (87% and more on the benchmark). The ones Qwen misses score from 21 to 56.

## Time: the first replay fails the limit (29 December, 08:55)
A tester's session, replayed on a T4 with Qwen: average correctness 51 instead of 3, one of four right answers confirmed. `asked` took up to 12.8 s and passed 10 s on 4 of 10 questions; the limit is p95 10 s. Two GPU runs with two models on one machine also lost 2 of 68 and 26 of 74 answers to the 19 s limit while the notes were written.

Cause: the Python binding puts the grammar before the greedy sampler, so each token of the notes tests the whole vocabulary. `ai_interviewer/llm/greedy.py` takes the best token first and tests only that one, as llama.cpp's own tools do, and tests the whole vocabulary only when the grammar refuses it. At temperature 0 both ways give the same token. Measured on a laptop with the binding's small Qwen vocabulary file (151,936 tokens): 17.6 ms to 0.27 ms per token, the same token in all 1,044 steps.

Confirmed on the T4 with the same session: `asked` now takes 3.3 s on average and 5.4 s at most (before 8.0 and 12.8), `record` 0.7 s and 2.5 s. All 42 replies are the same except for the mark. Peak VRAM 5.8 GB.

## Limits check on the T4, without sealed candidates (29 December, 09:05 to 10:06)
17 interviews and one ranking through the notebook's own last cell, all exit 0 and valid, repeat identical. `asked` p95 5.6 s, max 6.9 s; `record` p95 1.9 s, max 2.3 s; start 36 s cold and about 12 s after that; peak VRAM 5.8 GB, RAM 3.1 GB. All inside the limits.

The run also showed two faults in the test scripts, not in the interviewer. The shared server loaded GLM whatever model was set, so none of the 38 hostile cases ran. The script that scores stored answers used Qwen without the scoring adopted for it, so its 688 results say nothing about version 2 and are not used. Both are fixed and are being repeated. The sealed candidates had not been touched; the final run would have hit both faults.

## Limits check, second run (29 December, 10:08 to 11:06): an answer that says nothing earned level 1
With the right model the hostile cases ran for the first time: **33 of 38 hold.** In the other five an answer without content got credit. "yes", "...", "4", "My answer is the same as the notes" and similar reached 72 to 97 for correctness with 0 to 4 for completeness. "Right but incomplete" gives level 1 of understanding, and it had no lower limit. No case earned a confirmed answer, a job requirement or a verdict. The cause is the new grade of version 2.

The 688 opened answers, scored with the adopted settings: 148 of 172 right, 89 mixed, 1 partly right and 4 wrong answers confirmed (86%, 52%, 0.6%, 2.3%).

| Partial credit | Completeness |
|---|---|
| answers without content in the hostile cases (12) | 0 to 0.04 |
| written answers (19) | one at 0.002, one at 0.094, the others 0.22 or more |

Change: partial credit needs a completeness of at least 0.10. Below that the answer has no score, and the reply says that it does not say what was asked. An answer without a letter or a digit counts as no answer. The limit was chosen on these same opened answers and costs 2 of 19 partial credits. The judge itself is unchanged, so its measured rates stay.

Three faults in the test scripts, not in the interviewer: the shortened run kept the demo script of an earlier cell, so its 28 interviews were all answered with "Placeholder answer" and say nothing about scoring; the list of simulated candidates was read before the cell set it, so the final run would have left out the "mixed" one; and the opened bank lacked the newest answers. The runner now stops when the simulated candidate is never asked.

After the change, without a model: 353 unit tests, integration 7 of 7, hostile answers 38 of 38, résumé attacks none, 156 random interviews without a problem. The run on the T4 is being repeated.

## Limits check, third run (29 December, 12:03 to 12:33): all parts pass
Adapter 0e407df8, T4. Hostile cases: **38 of 38 hold** with the model. 35 interviews, seven opened candidates with five kinds of simulated answers, all exit 0 without a problem, slowest reply 6.4 s:

| Simulated answers | Confirmed, of the turns with a written answer | Understanding level | Requirements shown |
|---|---|---|---|
| right | 15 of 17 | 2 or 3 in all 7 interviews | 1 to 3 |
| mostly right with one wrong detail | 12 of 18 | 2 or 3 in all 7 | 1 to 3 |
| true but incomplete | 0 of 16 | none | 0 |
| wrong | 0 of 16 | none | 0 |
| vague | 0 of 16 | none | 0 |

Limits of this check: 171 of 334 turns had no written answer and got the vague one, and these candidates were used to develop the system. Ownership and the verdict stay open in all 35, because no answer settled who wrote the code. The sealed candidates are untouched.

## Answers as a student types them, and overview questions (29 December, rule written 16:40, before any score)
Samyak asked for sessions like those of the testers on other repositories, with noise and broken English, and said that an answer about a whole project has to be understood and not compared with two lines of `main.cpp`.

Five public projects (MIT): an order book engine and an interpreter in C++, a chatbot and a task queue in Python, a chat in TypeScript. 18 questions of the system, 7 of them about a whole project. Claude Code read the code and wrote six answers for each: right in clean, messy and rambling form, mostly right with one wrong detail, true but far too little, and wrong. 108 answers.

**Found before any score, by reading the evidence:** "Walk me through TinyLang" was compared with the branch of `main` for the `--lint` option. Four causes: a `main` of more than 80 lines is cut into branches and the one that calls most won; tables in a README were skipped; the description of a file was its line of "====="; a question that names a start function showed neither the README nor the other files. All four are changed (`flow.py`). No question changed (653 texts of 19 candidates compared), so the sealed answers still fit.

**Rule.** The same 108 answers are scored with the old and with the new evidence.
- The change stays if, on the 7 overview questions, it confirms more of the 21 right answers than before and none of the 14 incomplete and wrong ones.
- The system does what Samyak asked if it confirms at least 80% of the 54 right answers, with messy and rambling ones at most 10 points behind the clean ones, and at most 1 of the 36 incomplete and wrong ones.
- Answers with one wrong detail are reported and decide nothing.

### Result (T4, 29 December, 16:44 to 16:57)
Confirmed answers of 18 questions, correctness and completeness as in an interview:

| Answers | Old evidence | New evidence |
|---|---|---|
| Right, clean | 17 of 18 | **18 of 18** |
| Right, typos and broken grammar | 18 of 18 | **18 of 18** |
| Right, rambling | 15 of 18 | **16 of 18** |
| One wrong detail | 4 of 18 | 3 of 18 |
| True but far too little | 0 of 18 | 0 of 18 |
| Wrong | 0 of 18 | 0 of 18 |

On the 7 overview questions 17 of 21 right answers before and 19 of 21 now, none of the 14 incomplete and wrong ones: **the change stays.** The clean TinyLang answer goes from 55 to 95 for correctness.
Second rule: 52 of 54 right answers (96%, asked for 80%) and 0 of 36 incomplete or wrong ones (at most 1): met. Broken grammar is level with clean answers. Rambling ones are 11 points behind and the limit was 10, so **this point is missed by one answer**. Both misses have 91 and 95 for correctness and 15 and 14 for completeness: the completeness check loses the thread in a long story. Open.

Two whole interviews with mixed answers (`p1`, `p2`): exit 0, no problem, slowest reply 5.4 s, average correctness 93 and 74, understanding level 3 in both, "Inconclusive" because the licences name the real authors.

**What this does not show:** Claude Code wrote the answers after reading the code. Testers know less by heart. Their own answers are being scored with the same evidence.

### A second change to the evidence (17:05, before its result)
The two real answers that failed the rule of 28 December were read again next to their evidence. Kestrel starts in `legacy_book/src/main.cpp`, a self-test of an older program. In the display server and the diff viewer the README's installation text took the room of "How a frame reaches the screen". Now the README's description comes first for a question about the whole project, sections about download, build, keys and similar count as setup, and a start in an old folder is not shown.
**Rule:** the second change stays if it confirms at least as many of the right answers of the 108 as the first and none of the incomplete and wrong ones. The two real answers are reported against the rule of 28 December: Kestrel confirmed, The display server's correctness at the mark of 68.

### Result of the second change, and the testers' own answers (T4, 29 December, 18:25 to 18:32)
Scored with the evidence of commit 19b2670. The change touches 6 of the 18 questions; the other 72 answers have the same evidence as before.

| 6 changed overview questions | First change | Second change |
|---|---|---|
| Right answers confirmed | 17 of 18 | 17 of 18 |
| One wrong detail | 1 of 6 | 1 of 6 |
| Incomplete or wrong | 0 of 12 | 0 of 12 |

**The rule is met, the change stays.** It wins nothing on the invented candidates' projects. The reason to keep it is Kestrel.

Testers' real answers to a question about the whole project, correctness and completeness:

| Project | Old evidence | First change | Second change |
|---|---|---|---|
| Kestrel | 51 / 100 | 51 / 100 | **98 / 100, confirmed** |
| The training environment | 81 / 89, confirmed | 81 / 89, confirmed | 86 / 89, confirmed |
| The diff viewer | 17 / 86 | 16 / 86 | 35 / 86 |
| The display server | 21 / 39 | 15 / 39 | **10 / 39** |

Against the rule of 28 December: Kestrel is met, **the display server is not** (10, asked for 68). The display server's evidence now holds the README's description, its four steps of a frame, the file map and the real start. The answer has one loose sentence about what the program does now; the rest is a plan (more apps, a standalone compositor, daily use) that no file shows. So the low correctness is no longer a fault of the evidence. Whether a person would call the answer wrong or only vague is open: "correctness" here means "shown by the repository", and a plan cannot be shown. Not tuned for this one answer.
These four answers also led to the change, so they are no independent test of it.

After the change, without a model: 357 unit tests, integration 7 of 7, hostile answers 38 of 38, résumé attacks none, 156 random interviews without a problem, 653 question texts of 19 candidates unchanged.

## Version 2 is frozen; how the final result is read (29 December, 18:45, before any sealed score is read)
Frozen code: commit 19b2670, adapter manifest 5b9893bc, Qwen 3.5 9B, mark 0.68, completeness 0.50, partial credit from 0.10. Nothing in `ai_interviewer/` changes before the result.

**Sealed answers:** 156 questions of six candidates, 624 answers (right, mixed, partly right, wrong). 107 questions were already scored once by the submitted version; the other 49 (196 answers) are newer and it scores them now, also once. The evidence of 10 questions was refreshed by program after today's change; questions and answers are the same. Each version is judged with the evidence it had when it was run: for the 107 questions the submitted version read the older evidence, for the 49 newer ones it gets version 2's, which can only help it.

**Rule (28 December, unchanged):** at least 4 points more right answers confirmed, at most 1 point more wrong and at most 1 point more partly right ones. The rule did not say how to treat answers on which the writer and the blind reader disagree. It now has to hold in **both** readings: all answers with the intended label, and only those where both labels agree. Mixed answers are reported and decide nothing.

**Also required:** every contract run exits 0 and is valid, repeat identical; hostile cases 38 of 38; no problem in the interviews with the sealed candidates; p95 of a reply at most 10 s and every reply under 20 s; VRAM at most 10 GB and RAM at most 12 GB.

If one point fails, the submitted version stays. If all hold, Samyak decides. The script (`score_sealed.py`) was written before the result and prints counts only.
