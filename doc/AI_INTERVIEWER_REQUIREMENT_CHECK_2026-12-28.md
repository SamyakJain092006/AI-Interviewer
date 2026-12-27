# Requirement check, 28 December 2026, 03:45

Every requirement of the problem statement against the current code. "Met" means a test or a run shows it. "T4 pending" means the current code still has to be measured on the evaluation GPU.

## Objectives

| Requirement | State | Evidence, and what is missing |
|---|---|---|
| Understand each project from code and history | Met | `preparation.py`, `ownership.py`; README, main files, decisions and the most telling change are in the brief |
| Extract résumé projects, match repositories | Met | 6 of 6 sample and 7 of 7 unseen candidates; 10 of 10 repositories of four real résumés since tonight (0 before) |
| Check against résumé, job description, build status | Met | Claim checks (technology, language, figures, tests, authorship, missing files), requirement links, build result |
| Rank projects by relevance, still verify every project | Met, with a limit | Order by requirements shown. Each project with a repository gets an ownership question; with many projects ten questions may not reach all |
| Brief in plain language, every statement backed | Met | No evidence warning in the harness on the 17 candidates; formatted view in the notebook |
| Plan over four areas within ten questions | Met | Harness runs of all candidates |
| One question at a time, one-line reason, builds on answers | Met | `_next_question`, `_reason` |
| Deeper when vague, move on when clear | Met | `tests/test_interview_flow.py` |
| Questions a code reader could not answer well | Partly | Questions about what the code did before a commit and why it changed. Most understanding questions can be answered from the code |
| Judge against the question actually asked, adapt to the interviewer's own | Met | 17 of 17 questions that name file and function; 21 of 30 freely worded ones without the model |
| Judge against history and earlier answers | Partly | History decides ownership, and "I built it alone" is compared with the commits. Two answers are compared only when they concern the same question |
| Judge what they know, not how they say it | Partly | Speaking styles: "short" lost 15 points in the lab run, above our limit of 10 |
| Feedback, follow-up, live notes | Met | Harness; notes are grouped as verified, contradicted, still unclear |
| Report: verdict, levels, evidence; Inconclusive when thin | Met | "Not Author" needs the history and two statements of the candidate |
| AI-only mode, ends by itself | Met | `test_ai_only_mode_ends_by_itself`, `ai-only` run |
| Ranking with one-line reasons, says where uncertainty matters | Met | Same order for every input order; fixed rules, no model |

## Rules, trust, limits

| Requirement | State | Evidence, and what is missing |
|---|---|---|
| At most 10 questions, plain text, about project and job | Met | Harness; `/end` and AI-only ending |
| Text in the repository or in answers cannot steer the result | Met without the model, T4 pending | 38 of 38 hostile interviews, résumé attacks. On the T4 of 27 December 3 of 33 failed; the filter and the completeness check were added since |
| Fair to name, gender, college, place | Met | 36 changed identities, equal results and ranking |
| Citations are real | Met | The harness checks every quote and line |
| Heuristics declared with value, threshold, verdict, source | Met | `heuristics` in each report |
| Same input, same output | Met without the model, T4 pending | Equal repeats on the T4 on 27 December |
| Local models only, no network after setup | Met | Pinned files with SHA-256, network guard, Internet Off |
| Every dependency and the model pinned | Met | `models.json`, manifests in the notebook |
| Preparation under 10 minutes, other calls under 20 s | Met on 27 December, T4 pending | 54 s at most; slowest other call 8.5 s. The notes are now written while the candidate types, so `record` can take longer when the answer comes at once |
| Low memory | Judge measured | Peak RAM of the judge 1.97 GB (7.35 before), VRAM 6.4 GB. The sum with notebook and harness is pending |
| Runs from start to finish, last cell exactly `run(MyCopilot())` | Met | Checked by the builder |

## Deliverables

| Item | State |
|---|---|
| Git repository | Local branch `submission-prep`. **Not pushed: needs Samyak's approval** |
| Notebook shared with the judges | Private. **Needs Samyak's approval; its private inputs must be shared as well** |
| Latency report | Written from the final T4 run (`submission/latency_report.py`) |
| RESEARCH.md, SOLUTION.md | **Samyak writes both.** Missing files mean disqualification |
| `doc/` "write only what is necessary" | **Risk:** 42 files and about 76,000 words. Suggestion: a short index, and the early plans moved to `doc/archive/` |
| Video, bonus feature | Optional, not started |
