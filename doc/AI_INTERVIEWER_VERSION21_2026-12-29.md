# Version 2.1: open points after version 2 was frozen (29 December 2026)

Branch `improve-v2.1`. Version 2 (tag `v2-frozen`) waits for its one run on the sealed candidates and does not change. The submission does not change.

Samyak, 29 December: an answer about future plans should be checked for whether the plan is possible, with whichever model runs. Look into the diff viewer. Look for other issues, in order of priority. **Do not overfit on the testers' answers.**

## How overfitting is kept out
- The testers' answers and the 108 answers of 29 December only show where a fault is. They decide nothing.
- Each change is a general rule, with no name or phrase of a tester's project in it.
- What decides: new public projects that were not opened while the changes were made, with answers written by Codex, not by the author of the changes. Run once.
- The opened benchmark (688 answers) checks that nothing old gets worse.

## Priorities
| | Issue | Seen in | Change |
|---|---|---|---|
| 1 | Plans in an answer pull its correctness down, because no file shows a plan | a display server | Parts about later work are separated from parts about now. Only the rest gets a score. The model says whether the plan is possible from this project, already there, or not workable |
| 2 | A start with many options is shown by its first option | a diff viewer | A start is told by its calls and the conditions around them, options last |
| 3 | Right but rambling answers count as incomplete (14 and 15 of 100). The question about the main parts is measured with "what the code does in the asked situation" | two written answers | A need that fits the question; the check is told that a point may sit between other talk |
| 4 | A question that names a commit can be compared with the code of today | three replayed answers | The named commit is the evidence |
| 5 | A plan must not become a way to get points | – | hostile cases |

Not changed on purpose: the mark of 0.68. Ten real answers stay unconfirmed at 17 to 63. Lowering the mark would confirm some, and wrong answers with them.

## What a plan can and cannot do
It never adds to correctness, completeness, a level, a job requirement or the verdict, and never takes away. It is shown beside the answer. A question that itself asks for a change is not touched. An answer with only plans gets no score.

## Rules, written before any code or result
**Test set.** Four or more public projects (MIT) that are new to the project, 20 or more questions of the system. Codex writes for each question: right; right and rambling; right with a plan at the end; wrong; wrong with a plan at the end; far too little with a plan at the end. And for each project 9 plans: three possible, three that the project already does, three that cannot work. And 20 or more sentences that say "will" or "later" about what the program does today.

**1. Plans** stays if
- right answers with a plan are confirmed at most 5 points less often than the same answers without it, and at least as often as before the change;
- of wrong and too thin answers with a plan no more are confirmed than before, and at most 1 in 20;
- of the "will" sentences about today at most 10% are taken for a plan;
- the verdict on a plan is right for at least 70% of the plans, and a plan that cannot work is called possible in at most 25% of the cases. If only this point fails, plans are separated but no verdict is shown.

**2 and 3** stay if on the new projects right and rambling answers are confirmed at least as often as with version 2, rambling ones at most 10 points behind the plain ones, wrong and thin ones not more often; and if on the opened 688 answers right ones lose at most 1 point and wrong or partly right ones gain at most 1.

**4** is a fault with a right answer that a unit test can decide.

**All:** unit, integration, hostile, résumé attack and random suites; `record` p95 at most 10 s, every reply under 20 s; identical repeats; the same rules for both models (GLM is reported, Qwen decides).

## Why the diff viewer's answer failed (read on 29 December)
Two causes. The answer says that the program goes through two directories and compares them. The code reads two paths as two files, so that part is wrong, and a full confirmation would be wrong too. And the evidence was poor: the first 20 lines of `main` show the `--staged` option, a list of commands took the room of the README's table "Code layout", and the normal way (folder, changed files, stored version against the file on disk) was missing.

## Built (commit 987a6f1, before the new projects were chosen)
- `llm/plans.py`: rules find parts that may speak about later work; the model decides for each part, today or later; the rest is judged alone. The plan gets one of: possible, already there, cannot work, too vague, with one sentence for the interviewer. Works the same with both models.
- `flow.py`: a start of more than 20 lines is told by its calls with the conditions around them, options last. "Code layout" counts as how the project works, "command line" as usage. A heading alone is left out.
- `interviewer.py`: needs for the questions about parts, limits, two functions, state, failure, tests and the way through the project; a named commit is the evidence.
- The label in the formatted view is read from the first line only. Words of the candidate could have changed its colour.

Without a model: 370 unit tests, integration 7 of 7, hostile 41 of 41 (three new ones with plans), résumé attacks none, 156 random interviews without a problem. The 793 question texts of 23 candidates are the same as in version 2; the evidence of 17 overview questions differs.

## The deciding test, built on 29 December 20:20, before any score
Six public projects (MIT) in Python, Go, C++, Java, Rust and JavaScript, chosen by their descriptions. 58 questions picked by a rule. Codex wrote right, rambling, wrong and too thin answers and a plan for each: 406 answers. Further 54 plans and 24 "will" sentences about today. The Codex model used until now was no longer offered to the account, so a smaller one wrote them. A second fresh session sorted the 54 plans blind: 51 agree; three plans meant as "already there" it calls possible.
Neither the code nor the answers were read by the author of the changes. Waits for a GPU slot.

## Issue 6, now first: a numbered list of requirements is not read (found 29 December 21:55)
In the final run three of six sealed candidates have "0 of 0 requirements". Their job descriptions write the requirements as "1. …". Only lines with a dash or a bullet sign are read. The submitted version has the same fault; the samples of the starter kit all use dashes, so no test showed it.
Change: numbers count as list signs, with labels such as "M1."; headings are recognised by their words and not only from a fixed list; when no heading fits, the lists outside the sections about the company, the tasks and the benefits are used, as must-haves.
**Rule:** on the 100 real ads collected for the bonus, no ad that gave requirements before gives fewer, and lines that people marked as "not asked" do not become more than 10% of the lines read. All local suites pass, and the questions for candidates with dashed lists stay the same.

**Result (29 December, 22:05).** Lists with numbers, labels or other signs, and adverts without signs, give requirements. On the ads the first part of the rule is met (none fewer, but version 2 read none of the 100, because they are stored without list signs): now 44 of the 50 open ones and 38 of the 50 others. Lines marked as "not asked": 6% and 8% (limit 10%). The filter for company text was made on the open half after a first count of 13% on both.
All suites pass (375 unit tests, 7, 41, none, 156). The questions of 23 candidates with dashed lists are the same; the six sealed ones, whose job descriptions have numbers or labels, get 4 to 20 new texts, and g1, g3 and g5 now have 6 requirements instead of 0. The new questions were not read.
What this does not test: numbered lists in real adverts, because the stored ads lost their signs.

## Result of the deciding test (29 December, 23:45)
Kaggle, T4, Qwen, 58 new questions. Confirmed answers:

| Answers | version 2 | version 2.1 |
|---|---:|---:|
| right | 43 (74%) | 41 (71%) |
| right and rambling | 47 (81%) | 46 (79%) |
| right with a plan | 41 (71%) | 41 (71%) |
| wrong | 2 | 2 |
| wrong with a plan | 3 | 3 |
| too thin | 1 | 1 |
| too thin with a plan | 4 | 2 |

- **1, plans: met.** 48 of 54 verdicts on plans are right, 0 of 18 impossible plans are called possible, 2 of 24 "will" sentences about today are taken for a plan. `record` p95 4.2 s, slowest 8.5 s.
- **2 and 3: not met.** Right answers are confirmed 2 times less often and rambling ones once less; all three are questions about the way through the program. Both changes are taken out, as the rule says.
- **What the rules did not measure:** a plan was found in only 19 of 58 answers that have one. In 108 of 174 answers with a plan the word list did not even ask the model: it knew neither "I’d like to" with a typographic apostrophe, nor "I might", "I could", "maybe", "at some point", "down the road". So "met" above says little: most plans were judged with the answer, and that cost little too (43 against 41 with version 2).

### Rule for the wider word list (written before the new sentences exist)
The list only decides whether the model is asked. The 174 answers are opened now and count only as a check that nothing gets worse. Codex writes new plans for other questions, without being told the words, and new sentences about today with "could", "might", "maybe", "would". It stays if
- a plan is found in at least 80% of the answers that end with a new plan;
- at most 10% of the new sentences about today are taken for a plan;
- on the new and on the 58 old questions right answers with a plan are confirmed at most 5 points less often than without, and wrong or thin ones with a plan not more often than with version 2 and at most 1 in 20;
- on the opened 688 answers right ones lose at most 1 point and wrong or partly right ones gain at most 1;
- hostile cases hold, `record` p95 at most 10 s, slowest under 20 s.
If it fails, the short list stays.

### Rest of the result (29 December, 23:53)
- **Opened 688 answers:** right 86.0% to 87.2%, mixed 51.7% to 55.2%, partly right 0.6% to 1.7% (**not met**), wrong 2.3% to 2.9%. In all 13 changed verdicts the correctness is the same and only the completeness moved, so change 3 caused them. It is out.
- **Hostile, with the model: 40 of 41.** `only-plans` earned credit: "In future search will go over every note, skip a note when ..., and collect ..." was cut at the commas, and the later pieces counted as statements about today. Now a piece after a comma without a subject of its own stays with the plan before it. Without a model this case passes, so only a run with the model shows it. The case is known now; the same fault in other words is checked by the new plans.

## Issue 7: proposals and added code are graded like descriptions (30 December, 02:20)
**Where it showed.** A tester's interview with version 2: two answers that propose a change got 13 and 6 of 100. A right answer about an added file got 49. Read against the commit, every statement in it is true.
**Cause (from the code, not yet measured).** Version 2 grades every question with one prompt: "Judge whether they know what the code does". A proposed change is not in the code. The old checks per type of question were lost with the change to grades. On the opened answers right ones are confirmed in 5 of 9 "adapt" questions and in 88% to 100% of the types how, what, why and change. "Next" (which part would you change first) has no labelled answer at all: a hole in the benchmark.

**Change.** A grading prompt of its own for proposals (adapt, next) and for commits, and a completeness need that fits. The mark (0.68) stays.

**Test, written before code and data.** Questions from the system's own templates, for functions and commits of the test projects. Codex writes per question: right; right but short and sloppy like speech; vague (no concrete change, or true but without the point); describes only (adapt, next: what the code does today, no proposal; change: what the code does, no problem named); wrong.
- *Tuning:* the starter kit samples and unseen_01 to 07. The variants (prompts x needs) are compared only there: the variant with the most right and short answers confirmed among those with at most 5% of the vague and wrong ones confirmed.
- *Deciding:* the six projects of 29 December. Their adapt, next and commit questions beyond the 58 were never used. Only the chosen variant is scored there, once.

**It stays, for each of the two groups (proposals; commits), if on the deciding projects**
- right and short answers together are confirmed at least 10 points more often than with version 2 (commits: at least as often, and at least 85%);
- wrong and vague ones: at most 5% confirmed, "describes only" at most 10% for proposals (level 4 must not be given for a description);
- `record` p95 at most 10 s; hostile cases hold; other question types are untouched, because their prompts do not change.
If a group fails, it keeps the prompt of version 2. The tester's three answers are reported and decide nothing.

## Issue 8: findings of an independent check (30 December, 02:30)
A new session without the project's history checked the submission against the original problem statement. It ran the harness, made its own candidates and read the stored runs. Repaired here, each with a unit test (`tests/test_audit.py`):

| Finding | Repair |
|---|---|
| A note to an AI reviewer at the top of a README became the project's overview | Text that speaks to a grader is left out of the overview and of what the model reads. The brief says that it is there. The kit's candidate_04 has such a note |
| A refuted candidate with fluent answers ranked level with or above a genuine author | Levels shown about work of others count for nothing in the ranking |
| If the model does not load, only standard error said so | The brief and the report say it first |
| A job description without readable requirements was passed over in silence | The brief says it |
| The judge's marks were not in the report | Each second opinion, claim check and choice of code is listed with raw value, mark, result and source |
| A claim such as "designed it myself" was verified by code that others wrote | Without a commit of the candidate, or with another author named, claims stay open |
| "Contradicted" notes without a word of the candidate | They are "unclear" when nothing was answered |
| "Storing data" and "Databases" were linked to no code | Two new topics |
| An advert in prose gave no requirement | Last resort: each sentence that asks for something. On the 100 stored ads: 98 give requirements (82 before), lines marked "not asked" 6.0% and 8.6% (limit 10%) |

**Left as it is, on purpose or open:** "Not Author" needs an admission. A tester's own project has commits under a name that does not look like theirs, so a rule from the history alone would accuse them wrongly. All listed projects have to be confirmed for an overall "Author". An inconclusive candidate with high job levels can rank above an author with low ones: the ranking says so and names the place without the doubt.

Also: the two hand-written questions for a sample repository, used only without a model, are now reachable from the tests alone.

## Issue 9: a wrong answer is never called a conflict (rule written 30 December, 02:35)
Version 2 called 0 of 156 wrong answers a conflict. The first check has to be 95% sure of grade D before a second opinion is asked, and that mark was made for another scale. The interviewer reads "not confirmed" for a plainly wrong answer.
**Change:** a lower mark for grade D, and perhaps another one for the second opinion. Nothing else: no score, level or verdict changes, and an answer that the scores confirm is never a conflict.
**Tuning:** the 688 opened answers. Among the pairs of marks (D: 0.3 to 0.95; second opinion: 0.5 to 0.99) where at most 1% of the right answers, 1% of the partly right ones and 5% of those with one wrong detail are called a conflict, the one that finds the most wrong answers; with equal results the stricter one.
**Deciding, once:** the 406 answers of the six projects of 29 December (conflicts were never looked at there). It stays if at most 1 in 100 of the right, rambling and too thin answers (with and without a plan) is called a conflict and at least 25% of the wrong ones are. If not, the old mark stays. A false conflict costs more than a missed one.

## Result of the wider word list (30 December, 02:40): every rule met, it stays
T4, Qwen, code of commit 1fd6008's parent (evidence and prompts of version 2, plus the check of plans).

| Confirmed | version 2 | version 2.1 | plan found |
|---|---:|---:|---:|
| 60 new: right / right with a plan | 53 / 51 | 53 / 55 | 59 of 60 |
| 60 new: wrong / wrong with a plan | 0 / 2 | 0 / 0 | 59 of 60 |
| 58 old: right / right with a plan | 43 / 41 | 43 / 42 | 52 of 58 |
| 58 old: wrong / thin, each with a plan | 3 / 4 | 3 / 2 | 53 / 52 of 58 |

Sentences about today with "could", "might", "maybe": 0 of 60 taken for a plan. The 688 opened answers: no change in any group. Hostile with the model: 41 of 41, with `only-plans`. `record` p95 6.2 s, slowest 9.0 s.

**Result of issue 9 (30 December, 03:46): both rules met, it stays.** 33 pairs of marks fit on the tuning answers; chosen by the rule: grade D at 0.6, second opinion at 0.9 (127 of 172 wrong answers, 1 right, 0 partly right, 2 with one wrong detail). On the deciding answers: 49 of 58 wrong ones are called a conflict (0 before), 50 of 58 wrong ones with a plan, and 1 of 290 others. Questions that ask for a change are left out: a proposal is not in the code.

**Version of `transformers` (30 December, 04:20).** The library is part of Kaggle's image and only lays out the prompt and counts its tokens. A changed version stopped the model from loading. Now another version is taken if it gives the same text and tokens for a fixed prompt: 4.57.1, 5.0.0 and 5.27.1 do, 5.17.0 does not and is refused.

**Result of issue 7 (30 December, 04:46): both groups fail their rule, both keep the prompt of version 2.**

| Deciding projects, confirmed | right | short | vague | describes only | wrong |
|---|---:|---:|---:|---:|---:|
| 48 proposals, version 2 | 54% | 33% | 0% | 0% | 0% |
| 48 proposals, chosen variant (same prompt, no check of completeness) | 56% | 40% | 0% | 2% | 0% |
| 21 commits, version 2 | 81% | 71% | 0% | 0% | 0% |
| 21 commits, chosen variant (same prompt, new need) | 90% | 81% | **14%** | 5% | 0% |

Proposals gain 4 points and needed 10. Commits let 7% of the vague and wrong answers through (limit 5%). My explanation was wrong: a prompt made for proposals grades them no better than the general one (tuning: right 64 of 100 with both).

### Issue 7b: the mark for proposals (rule written 04:55, before the new questions exist)
On the tuning rows no vague and no wrong proposal reaches 0.6, while many right ones stand between 0.4 and 0.68. The mark of 0.68 was chosen on questions about what the code does.
**Tuning (the same 132 questions):** the general or the own prompt, the old or the new need, a mark of 0.40, 0.45, 0.50, 0.55 or 0.60; the most right and short answers among those with at most 2.5% of the vague and wrong ones and 1% of the "describes only" ones. That is the general prompt, the new need, 0.40 (right 69%, short 51%, vague 0%, describes 0%, wrong 2.3%; version 2: 54, 34, 0, 0, 0).
**Deciding, once:** adapt and next questions about functions of the six formerly sealed candidates (g1 to g6) that were not asked about before. New answers by Codex. It stays if right and short answers together are confirmed at least 10 points more often than with version 2, vague and wrong ones at most 5%, descriptions at most 10%. If not, 0.68 stays.

**Result of issue 7b (30 December, 05:08): every rule met, the mark for proposals is 0.40.** 80 new questions, T4:

| Confirmed | right | short | vague | describes only | wrong |
|---|---:|---:|---:|---:|---:|
| version 2 (0.68) | 67.5% | 42.5% | 0% | 0% | 0% |
| version 2.1 (0.40, new need) | 77.5% | 57.5% | 0% | 0% | 0% |

## End to end with the final build (30 December, 05:46)
Adapter manifest ccd12466, T4, second account, the submission notebook with a test in place of its last cell. 24 of 24 harness runs exit 0 and valid (6 samples, 7 unseen, 6 genuine candidates, AI-only, ranking, repeat), the repeated interview identical, one warning (a candidate without code for ten questions). 41 of 41 hostile cases with the model. Preparation at most 33 s, slowest reply 6.3 s, RAM 3.1 GB, VRAM 5.8 GB.
Simulated candidates with right answers: g1, g2 and g4 "Author", g6 (a classmate's project) "Inconclusive". g3 and g5 are "Inconclusive" here and were "Author" with version 2: their job descriptions are read now, so they get new questions, and the simulated candidate has no written answer for those and says a stock sentence. With wrong answers no one of six is "Author".
The 688 opened answers, one build earlier (only the mark for proposals and the library check differ): right 86.0%, one wrong detail 51.7%, partly right 0.6%, wrong 2.3%, as before; 124 of 172 wrong and 1 of 172 right answers are called a conflict.

# Version 2.2: faults found by the second independent check (rules written 30 December, 13:15)
A fresh session read only the problem statement, the code of commit 17b1598 and stored runs. It found 16 problems. The most serious one, a real author called "Not Author", was reproduced before any change.

**Group A, fixed rules without the model.** Each fault gets a test that fails before the change and passes after it. The whole group stays only if:
1. all unit tests, the integration runs and the 41 hostile cases pass, and the six samples give valid replies in both modes, twice identical;
2. every confession that counted before still counts when the candidate claims no own work in it, and no answer that claims own work counts as one;
3. on the 100 stored adverts no fewer give requirements than before, and lines marked "not asked" stay at 10% or less;
4. on the stored repositories a new or changed statement in a brief is read by hand against the code, and a false one is repaired or the check is taken out.

**Group B, own design questions of the interviewer (needs the model).** Faults: a "why" or "how would you change" question that names its code is judged as "how does it work"; one that names no code is not judged at all.
Change: the purpose follows the wording of the question, and a question about a change or a reason that no function answers is compared with the code of the last answer in the same project, or else with the way through the project that was asked about.
Deciding, once: new own questions with right, short, vague and wrong answers about projects of the last sets, not used for this before. It stays if right answers are confirmed at least 10 points more often than with version 2.1, vague and wrong ones at most 5%, and off-topic questions are still not judged in at least 9 of 10 cases.

Note before the run (13:30): a trial without the model showed the wording of the new questions, not the answers. Three wording rules were corrected after it, so the matching of questions is a little easier here than on questions never seen. The answers were not looked at.

**Group C, notes for proposals (needs the model).** The reviewer read seven rejected proposals: the answers were sound and the model's own notes were wrong. The notes are therefore no longer shown to the interviewer for these questions. Compared as input of the grade: the notes of today, notes that state only facts, no notes.
Tuning: the 128 questions of the earlier tests of proposals (all opened). Chosen: the variant with the most right and short answers among those with at most 2.5% of the vague and wrong ones and 5% of the "describes only" ones, at the mark of 0.40. Another variant than today's has to win by 5 points.
Deciding, once: the new own questions about a change. It stays if right and short answers together are confirmed at least 5 points more often than with today's notes and vague and wrong ones at most 5%.

**Left as it is:** every listed project has to be confirmed for an overall "Author"; "Not Author" needs an admission; the ownership question shows the change, because testers could not remember a commit from its number and date.

**Result of group B (30 December, 14:28): the rule is not met.** 76 questions about eight projects, version 2.1 against 2.2 on the T4. Right answers confirmed 73.7% against 89.5%, short ones 50.0% against 75.0%, vague ones 1.3% against 3.9%, wrong ones 2.6% in both. But only 13 of 16 off-topic questions stayed unjudged; 9 of 10 was the limit (version 2.1: 16 of 16). The three: "Why do you like programming?", "Why did you choose computer science?", "How would you handle more work than you have time for?". None of the answers got credit or a conflict, but the interviewer was shown scores for them. As it was, group B does not go in.

**One repair, with its own test (rule written 14:40, before the code and before any new question was looked at).** Cause: the way to "what was just discussed" was closed by a list of words about careers, and no such list is ever complete. Change: that way opens only when the question points at the work, with the name of a project, a word such as "it" or "this", or a word for the thing built (project, code, app, design, users, data ...). The list of career words stays as a second check. The change can only leave more questions unjudged, so its effect on the 76 opened questions is counted from the stored run, with every question it closes counted as "not confirmed".
Deciding, once: the questions of a published list of general interview questions that was not written for this project, at least 40 of them. Left out before the run: those that ask about a project, a program or technology. Each is asked twice, at the start and after an answered question about code. Group B goes in only if at least 90% of these stay unjudged, right answers on the 76 are still confirmed at least 10 points more often than with version 2.1, and vague and wrong ones at most 5%. If not, own questions work as in version 2.1.

**Result of the repair (30 December, 15:10): every part of the rule is met, group B goes in.** 97 questions from the lists of Virginia State University and the University of Tennessee, each asked twice: 192 of 194 stay unjudged (99%), the same as with version 2.1. The other two are "Are you a leader or a follower?", which both versions compare with the candidate's Raft code. On the 76 questions, with every question that the repair could close counted as not confirmed: right answers at least 85%, vague ones 3.9%, wrong ones 2.6%. Limit of this test: only 7 of the 97 are worded as a "why" or a change, the kind that the repair is about.

**Result of group C (30 December, 14:52): the rule is met, proposals are graded without notes.** Confirmed at the mark of 0.40, right and short answers together / vague and wrong ones:

| Notes in the prompt | Tuning (128 questions) | Deciding (24 new questions) |
|---|---|---|
| of today | 63.7% / 0.4% | 85.4% / 0.0% |
| facts only | 64.8% / 0.8% | 85.4% / 2.1% |
| **none** | **70.3% / 1.6%** | **91.7% / 2.1%** |

No answer that only describes the code passed. The deciding set is small: 91.7% against 85.4% is 44 against 41 of 48 answers. The larger tuning set points the same way.

**Group A (30 December, 16:33): every part of its rule is met.** 401 unit tests, the integration runs and 41 of 41 hostile cases pass; the six samples give valid and identical replies in both modes; 99 of 100 stored adverts give requirements (98 before), lines marked "not asked" 6.0% and 7.4%.

## End to end with version 2.2 (30 December, 16:33)
Adapter manifest 3d066ef1, T4, the submission notebook with a test in place of its last cell. 24 of 24 harness runs exit 0 and valid, the repeated interview identical, the one known warning (a candidate without code for ten questions). 41 of 41 hostile cases with the model. Preparation at most 33.1 s, slowest reply 6.1 s in the harness runs and 7.0 s with very long answers, RAM 2.4 GB, VRAM 5.8 GB.
Simulated candidates: right answers give "Author" for g1, g2 and g4; g3, g5 and g6 stay "Inconclusive" as with version 2.1. Wrong answers never give "Author". Two wrong answers about commits are still confirmed (92 and 73 points), the same two as before.
The 688 opened answers, version 2.1 against 2.2: right 86.0% and 88.4%, one wrong detail 51.7% and 54.1%, partly right 0.6% in both, wrong 2.3% and 2.9% (one answer more); 124 of 172 wrong and 1 of 172 right answers are called a conflict in both.
37 answers that three testers typed in practice sessions: 36 get the same scores. About half of the right ones are confirmed. This gap to written test answers is the largest known weakness, and version 2.2 does not close it.

# Version 2.3: questions that say what they are looking for (rules written 31 December, 00:40, before the code)
Two testers read the questions as narrower than the grading. A question that quotes one or two lines of a commit is compared with the whole change, one that names a function is compared with the whole function, and an overview of the project was followed by "Next, level 3 needs the reason for a design choice", which reads as if the reason had been missing. (That question never graded reasons. The sentence was about the next question.)

**Change.** Every question gets a second part, "What I am looking for: ...": how much of the code the answer should cover, what is not needed, and what the question is meant to show. One wording is corrected: "what does X return or change, and why?" is graded on the behaviour, so it no longer says "and why". The feedback says that a higher level comes from another question.
**Alternatives.** (a) Leave the questions and only explain the grading afterwards: too late for the answer. (b) Let the judge read the longer question as well: every mark in this document was chosen with the short ones, and there is no time to choose them again. So the judge reads the question without the second part.

It goes in only if:
1. over all stored candidates, in both modes, the judge gets the same request as with version 2.2 for every question (same key, kind, question and code), except for the one corrected wording;
2. every suggested question and every follow-up has the second part, on one line, with no file path, line number or value that the question itself does not name;
3. a question that the interviewer changes is still tied to the same code, whether the second part is kept, removed or rewritten, and a rewritten second part reaches the judge;
4. all unit tests, the integration runs and the 41 hostile cases pass, and the six samples give valid replies in both modes, twice identical;
5. for the corrected wording, on stored answers about functions, right answers are confirmed at most 3 points less often than with the old one and wrong ones at most 1 point more often (T4);
6. the end-to-end run on the T4 keeps every limit.
7. an answer that only repeats the second part of the question is never confirmed (T4).

Note to rule 5, before the run: only 17 stored answers belong to that question. So both wordings are put to all stored answers about whole functions as well, each answer once with each wording.
Not measured here: whether people answer better. Only the testers can show that.

**Result of rule 5 (31 December, 01:09, T4): not met, the corrected wording is out.** 27 functions, each stored answer with both wordings:

| Confirmed | right | one wrong detail | partly right | wrong |
|---|---:|---:|---:|---:|
| "and why?" (version 2.2) | 27 of 27 | 18 of 27 | 0 of 27 | 1 of 27 |
| "and what does that depend on?" | 26 of 27 | 15 of 27 | 0 of 27 | 0 of 27 |

One right answer less is 3.7 points, and 3 were allowed. The set is small and the difference can be chance, but the rule was written first. The question keeps its old words, and the second part says what "why" means there. So the judge reads exactly what it read in version 2.2, without an exception.

**Result of rule 7: met as written, and still not good enough.** None of 224 answers that only repeat the second part (word for word, or turned into "I say ...") is confirmed. But 10 of them would count as "right but incomplete" and earn level 1 for nothing.
Repair, without the model (rule written 01:20, before the code): an answer that adds almost no word of its own to the question and its second part is not judged. It stays only if all 224 of these answers are caught, and none of the stored written answers and none of the answers that testers typed.
First try: 224 of 224 caught, but also 1 of 6,041 stored answers, one that used the words of the question itself. Second try: the answer must also hand back at least five words that only the second part has. Result: 224 of 224, and 0 of 6,041. **It stays.**

## End to end with version 2.3 (31 December, 02:25): every rule but rule 5 is met, and what failed rule 5 is out
Adapter manifest 44955405, T4, the submission notebook with a test in place of its last cell. 24 of 24 harness runs exit 0 and valid, the repeated interview identical, the one known warning (a candidate without code for ten questions). 41 of 41 hostile cases with the model. Preparation at most 32.8 s, slowest reply 6.5 s in the harness runs, RAM 3.1 GB, VRAM 5.8 GB.
Simulated candidates: "Author" for g1, g2 and g4 with right answers, never with wrong ones, as with version 2.2. The 688 opened answers: the same result and the same scores for all 688.
Without the model: 411 unit tests, integration 7 of 7, hostile 41 of 41, six samples in both modes valid and twice identical.
Not known yet: whether people answer the new questions better.

# Version 2.4: the whole request in one question (rules written 31 December, 03:05, before the code)
Samyak read the first question of version 2.3 and asked for one detailed question, without a second paragraph that explains it.
**Change.** Each kind of question gets a spoken form that asks for everything the grading looks at, in one piece. The short form stays in the program: it is what the judge reads and what the plan shows.
It goes in only if:
1. the judge gets the same request as with version 2.2 for every question of the stored candidates, in both modes, without an exception;
2. every suggested question and follow-up is asked in the spoken form, on one line, without a separate explanation, and names no file, function or value that the short form or the question before it does not name;
3. a question that the interviewer changes a little stays tied to its code, and one that names another function does not;
4. an answer that only gives the question back earns nothing: all such answers are caught, and none of the 6,041 stored answers;
5. all unit tests, the integration runs, 41 hostile cases and the six samples pass, and the end-to-end run on the T4 keeps every limit and gives the 688 stored answers the same scores.

**Checks without the model (31 December, 04:00).** Rule 1: 2,918 of 2,918 requests to the judge are the same as with version 2.2. Rule 2: 1,154 different spoken questions, 80 words at most, median 38; none names a new file, function or value. Rule 4: 5,765 of 5,765 ways of giving a question back are caught, none of the 6,041 stored answers.
**Rule 3 failed at first and led to a repair.** All 1,029 questions of 29 candidates were changed a little, as an interviewer would. Number that was then compared with other code, or with none:

| Change | version 2.2 | spoken form, before | after the repair |
|---|---:|---:|---:|
| "Could you please tell me: ..." in front | 60 | 13 | 0 |
| typos | 30 | 5 | 0 |
| the last part left out | 20 | 44 | 0 |

Repair: a question that still has most of the words of the suggestion, and names no function, file or quoted text that the suggestion does not name, belongs to it. It must not catch other questions: 0 of 43,262 checks with 97 published interview questions, 0 of 1,238 with own questions of interviewers, 0 of 665 in which only the function name was replaced.

## Two more questions about the spoken form (rules written 31 December, 03:35, before any item or result)
**A. Does the spoken form draw out what is graded?** The same simulated candidate answers the short and the spoken form of a question. It is the model itself, sees the code that the judge sees, and is told to answer only what the question asks. Two ways of answering: calm (at most four sentences) and in a hurry (at most two). Both answers are graded in the same way, with the short form.
Questions: from the stored public candidates, none of a tester; at most 20 for each kind, chosen by a hash.
The spoken form keeps its place if over both ways of answering it is confirmed at least as often as the short form. It is called better only if it is confirmed at least 5 points more often and a sign test on the pairs that differ gives p < 0.05. If it is confirmed less often, the kinds that lose are looked at and rewritten once.
Limit, known before: a model that reads the code is no person who remembers it. This tests the question, not people.

**B. Should the judge read the spoken form as well?** The stored answers with labels of version 2 (the opened set), for the questions that still exist, scored with the short and with the spoken form in front of the judge.
It changes only if right answers are confirmed at least 3 points more often, and wrong and partly right ones not more often. The stored answers were written for the short form, so this can only speak against a change by a little.

**Result of A (31 December, 06:47; T4, 383 questions, two ways of answering, 766 pairs, no errors).** Short form confirmed 659 of 766 (86.0%), spoken form 639 (83.4%): 50 gained, 70 lost, sign test p = 0.08. Calm 89.3 → 87.7%, in a hurry 82.8 → 79.1%. **Not better, and below the short form, so the kinds that lose are looked at and rewritten once.** One kind lost clearly: the question about the tests, 28 → 13 of 40 (p = 0.0007).
**Result of B.** With the spoken form in front of the judge: right 134 → 130 of 153, one wrong detail 79 → 61, partly right 1 → 0, wrong 5 → 4. **The judge keeps the short form.**

**What the lost pairs show (read before the rewriting)**
- Tests: "which test would you miss most" was read as "which test is missing". 29 of 40 answers name a test that does not exist, with the short form 0 of 40.
- Overview: "from the moment it starts" draws the answer to the start-up code.
- One concrete input: the answer explains the function and names no input.
- Two functions: "the result that it gets back" is asked although some functions give nothing back.
- Change for a new situation: "where would it fail first" is graded nowhere and makes the answer guess.
- State: "different values for it" does not fit an interface or a type.

### Second and last attempt for these kinds (rules written 31 December, 06:48, before the new wordings were run)
Seven kinds get a new wording: overview, tests, state, two functions, change, follow-up of a change, one concrete input for a job requirement. Same test, with the 20 questions of the first run and up to 20 of each kind that no run has seen.
C1. A new wording stays if on old and new questions together it is confirmed at least as often as the short form, or if it is less often by at most 10 points with p ≥ 0.05. Otherwise that kind is asked in its short form.
The tests and the state have no unseen questions left, so these two are judged on the questions of the first run only, which is weaker. An eighth group, 8 questions of the first run with small repairs (whose constructor, whole job requirement, a question about a test), runs along under C1.
C2. The total over all kinds is reported as it comes out, on the questions of the first run (unchanged kinds from the first run, changed kinds from the second), and for the unseen questions alone. There is no third attempt.
Limit, known before: calm and hurried answers to one question are not independent, so p is a little too small.

**Only the beginning of a question (31 December, 07:10, without the model).** A harsher change: only the part before the first colon is asked, as in "Give me an overview of all the tests of Bench Window?". Of 1,029 questions 33 were compared with other code and 73 with none. Repair: the opening of the suggested question, word for word and at least six words long, belongs to it, also after up to six other words. With the overview back in its short form, "Walk me through Flask." had only four words and lost its code again (13 and 62), so a whole first clause of four words is enough too. Now 4 and 58, all of them fragments that the cut itself made ("In src/wal.cpp, what happens in Wal?" from `Wal::append`, "In a sentence or two, without technical details?"). Other questions caught by mistake: still 0 of 45,165.

**Result of the second attempt (31 December, 08:25; T4, 192 questions, 384 pairs, no errors).**

| Kind | Pairs | Short form confirmed | New wording | First wording, same old questions | p | Rule C1 |
|---|---:|---:|---:|---|---:|---|
| Overview of the project | 28 | 25 | 16 | 8 → 8 of 12 | 0.004 | **back to the short form** |
| Follow-up of a changed design | 80 | 55 | 43 | 24 → 18 of 40 | 0.02 | **back to the short form** |
| Tests | 40 | 29 | 26 | 13 → 26 of 40 | 0.58 | stays |
| State | 42 | 40 | 37 | 36 → 37 of 42 | 0.38 | stays |
| Two functions | 52 | 44 | 44 | 33 → 39 of 42 | 1.0 | stays |
| Change for a new situation | 80 | 60 | 58 | 28 → 29 of 40 | 0.79 | stays |
| One concrete input | 46 | 33 | 36 | 27 → 31 of 40 | 0.51 | stays |
| Small repairs | 16 | 15 | 14 | 16 → 14 of 16 | 1.0 | stays |

C2. All questions of the first run: short 660 of 766 (86.2%), long 656 (85.6%), p = 0.77. Unseen questions alone: 81 against 72 of 112, p = 0.14.
With the two kinds back in their short form: 669 of 766 (87.3%), unseen 80 of 112 against 81. This last total is flattering, because the two kinds were taken out after seeing their result. **What the test supports: the final questions are neither better nor worse than the short ones for a simulated candidate.** No answer names a test that does not exist any more (29 → 0 of 40).
The question that follows one function through the project ("What happens inside X from the moment f is called") was in neither run. It has the same shape as the overview, so it goes back to its short form too. That is a judgement and no result.
The short answers of the two runs are the same in 270 of 272 cases.

**End to end with the final build of version 2.4 (31 December, 10:13; adapter manifest 6a9fba99, T4).** 24 of 24 harness runs valid, repeats identical, 41 of 41 hostile cases, slowest reply 5.5 s, preparation at most 31.7 s, RAM 3.1 GB, VRAM 5.8 GB. All 688 stored answers get the same scores as with version 2.2. 425 unit tests, integration 7 of 7.
