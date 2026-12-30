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
