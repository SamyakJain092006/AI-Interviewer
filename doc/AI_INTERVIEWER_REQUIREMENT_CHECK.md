# Requirement check, 31 December 2026

Every requirement of the problem statement against version 2.4. "Met" means that a test or a run shows it. Two separate sessions that knew only the problem statement and the files checked it on 30 December. Both found faults in rows that had been called "Met". Those rows are marked with *; the repairs are tested in `tests/test_audit.py` and `tests/test_second_audit.py`. No separate session has checked versions 2.2 and 2.3. Version 2.3 changes the wording of the questions and not the judge.

## Objectives

| Requirement | State | Evidence, and what is missing |
|---|---|---|
| Understand each project from code and history | Met | `preparation.py`, `flow.py`, `ownership.py`: README, main files, the way through the program, decisions, the most telling change |
| Extract résumé projects, match repositories | Met | 12 of 12 sample repositories; links behind the word "GitHub" are found |
| Check against résumé, job description, build status | Met on the cases tested * | Claims of having made something stay open when no commit is the candidate's or another author is named. A stated time is compared with the commits, a figure with the README and the build result, and a failed build with the committed files. Only kinds of claims that have a rule are compared; all others stay open |
| Rank projects by relevance, still verify every project | Partly | Order by requirements that the code shows. Ten questions do not reach all of many projects (7 of 12 in one test) |
| Brief in plain language, every statement backed | Met on the cases tested * | Every statement cites a real file, line, commit or build result. A citation does not prove the sentence: the second check found three false ones on the samples. They are repaired, and the changed statements of 34 stored candidates were read against the code |
| Plan over four areas within ten questions | Met * | Numbered lists, other headings and prose are read as requirements: 99 of 100 stored adverts give requirements. Lists on one line, tables and other list signs are read as well. If nothing can be read, the brief says so |
| One question, one-line reason, builds on answers | Partly | The next question depends on how the last answer was judged, not on its content |
| Questions a code reader could not answer well | Partly | Commits, choices, limits and proposals. Many questions about a function can be answered from the code |
| Judge against the question asked; the interviewer's own questions | Partly | Version 2 on six sealed candidates: 78% of right answers confirmed, 1% of wrong ones (first version: 54% and 1%). Later changes were each decided on other new questions. Version 2.2 on 76 own questions of an interviewer about reasons and changes: right 90%, short 75%, vague 4%, wrong 3%; general questions about the person stay unjudged (192 of 194) |
| Judge against history and earlier answers | Partly | Two answers are compared only when they concern the same part |
| Judge what they know, not how they say it | Partly | Right but rambling answers are confirmed as often as plain ones (47 and 43 of 58). Short ones are confirmed less often: 57.5% against 77.5% on 80 questions about proposals |
| Feedback, follow-up, live notes | Met | Scores for correctness and completeness; plans are named and checked; a clear conflict is named (84% of wrong answers, 1 of 290 others), and counts only when a second answer conflicts as well |
| Report: verdict, levels, evidence; Inconclusive when thin | Met, with a limit | "Not Author" needs the history and two statements of the candidate, so a cheater who admits nothing ends as Inconclusive. On purpose: people commit under names that do not look like theirs |
| AI-only mode, ends by itself | Met in tests | Unit test and simulation. The stored model runs with vague answers used all ten questions |
| Ranking with reasons, says where uncertainty matters | Met * | Levels shown about work of others count for nothing. An inconclusive candidate with high job levels can stand above an author with low ones; the reason names the place without the doubt |

## Rules, trust, limits

| Requirement | State | Evidence, and what is missing |
|---|---|---|
| At most 10 questions, plain text, about project and job | Met | Harness; the 11th is refused |
| Text in the repository or in answers cannot steer the result | Met on the cases tested * | 41 of 41 hostile interviews with the model |
| Fair to name, gender, college, place | Met on the cases tested * | Changed identities give the same replies, also with rewritten commits and with names of one word. Lines of a job description about age, gender or place are left out, and the brief says so |
| Citations are real | Met | Checked again by a second program: no wrong file, line, commit or quote |
| Heuristics declared with value, threshold, verdict, source | Met for every rule that decides a level or a verdict * | Both scores of each turn, second opinions, claim checks and the choice of code are in `heuristics` with their marks and the test they come from. The limits for matching a question to code are only in the program |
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
| `doc/` "write only what is necessary" | Partly. 14 documents with an index; early plans and replaced results are in `doc/archive/` |
| Video | Optional, not made |
| Bonus feature | In `bonus/`, with its own notebook. Four of the limits on sealed real ads and projects were missed, see [BONUS.md](BONUS.md) |
