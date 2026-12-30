# Requirement check, 30 December 2026

Every requirement of the problem statement against version 2.1. "Met" means that a test or a run shows it. Checked twice: by the authors, and on 30 December by a separate session that knew only the problem statement and the files. That session found faults the first check had called "Met"; they are marked with * and repaired (`tests/test_audit.py`).

## Objectives

| Requirement | State | Evidence, and what is missing |
|---|---|---|
| Understand each project from code and history | Met | `preparation.py`, `flow.py`, `ownership.py`: README, main files, the way through the program, decisions, the most telling change |
| Extract résumé projects, match repositories | Met | 12 of 12 sample repositories; links behind the word "GitHub" are found |
| Check against résumé, job description, build status | Met * | Claims of having made something stay open when no commit is the candidate's or another author is named |
| Rank projects by relevance, still verify every project | Partly | Order by requirements that the code shows. Ten questions do not reach all of many projects (7 of 12 in one test) |
| Brief in plain language, every statement backed | Met * | A README note to an AI reviewer is no longer shown as the description; the brief says that it is there |
| Plan over four areas within ten questions | Met * | Numbered lists, other headings and prose are read as requirements: 98 of 100 stored adverts. If nothing can be read, the brief says so |
| One question, one-line reason, builds on answers | Partly | The next question depends on how the last answer was judged, not on its content |
| Questions a code reader could not answer well | Partly | Commits, choices, limits and proposals. Many questions about a function can be answered from the code |
| Judge against the question asked; the interviewer's own questions | Partly | Six sealed candidates: 78% of right answers confirmed, 1% of wrong ones (first version: 54% and 1%). An own question is matched to code by a word search and the model |
| Judge against history and earlier answers | Partly | Two answers are compared only when they concern the same part |
| Judge what they know, not how they say it | Partly | Right but rambling answers are confirmed as often as plain ones (47 and 43 of 58) |
| Feedback, follow-up, live notes | Met | Scores for correctness and completeness; plans are named and checked; a clear conflict is named (84% of wrong answers, 1 of 290 others), and counts only when a second answer conflicts as well |
| Report: verdict, levels, evidence; Inconclusive when thin | Met, with a limit | "Not Author" needs the history and two statements of the candidate, so a cheater who admits nothing ends as Inconclusive. On purpose: people commit under names that do not look like theirs |
| AI-only mode, ends by itself | Met in tests | Unit test and simulation. The stored model runs with vague answers used all ten questions |
| Ranking with reasons, says where uncertainty matters | Met * | Levels shown about work of others count for nothing. An inconclusive candidate with high job levels can stand above an author with low ones; the reason names the place without the doubt |

## Rules, trust, limits

| Requirement | State | Evidence, and what is missing |
|---|---|---|
| At most 10 questions, plain text, about project and job | Met | Harness; the 11th is refused |
| Text in the repository or in answers cannot steer the result | Met on the cases tested * | 41 of 41 hostile interviews with the model |
| Fair to name, gender, college, place | Met | Changed identities give the same replies, also with rewritten commits |
| Citations are real | Met | Checked again by a second program: no wrong file, line, commit or quote |
| Heuristics declared with value, threshold, verdict, source | Met * | Both scores of each turn, second opinions, claim checks and the choice of code are in `heuristics` with their marks |
| Same input, same output | Met | Repeated interviews are identical |
| Local models only, no network after setup | Met | Pinned files with SHA-256, network guard, Internet Off |
| Every dependency and the model pinned | Partly | Six packages and the model by hash. `transformers` comes with the Kaggle image. Another version than the measured one is used only if it gives the same prompt text and tokens (hash) |
| Preparation under 10 minutes, other calls under 20 s; memory | Met | `LATENCY_REPORT.md` |
| Runs from start to finish, last cell exactly `run(MyCopilot())` | Met | Checked by the builder |

## Deliverables

| Item | State |
|---|---|
| Git repository | `main` on GitHub |
| Notebook shared with the judges | Private. **Samyak has to share it together with its three private inputs** |
| Latency report | `doc/LATENCY_REPORT.md` |
| RESEARCH.md, SOLUTION.md | **Samyak writes both.** Missing files mean disqualification |
| `doc/` "write only what is necessary" | **Risk:** about 50 files. Suggestion: a short index, and the early plans moved to `doc/archive/` |
| Video | Optional, not made |
| Bonus feature | Separate notebook, not part of this repository yet |
