# Requirement check, 28 December 2026, after the final verification

"Final run" is `ai-interviewer-verify` v2 on the T4 (night research, section 22).

Every requirement of the problem statement against the current code. "Met" means a test or a run shows it.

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
| Judge against the question actually asked, adapt to the interviewer's own | Partly | Sealed set: right answers accepted 64%, wrong ones 4%. For an interviewer's own questions 21 of 50 right answers accepted. Freely worded questions matched to the right code: 25 of 30 (samples), 33 of 50 (unseen) |
| Judge against history and earlier answers | Partly | History decides ownership, and "I built it alone" is compared with the commits. Two answers are compared only when they concern the same question |
| Judge what they know, not how they say it | Partly | "Short" is the weakest speaking style: 23 of 39 right answers against 31 in the original wording |
| Feedback, follow-up, live notes | Met | Harness; notes are grouped as verified, contradicted, still unclear |
| Report: verdict, levels, evidence; Inconclusive when thin | Met | "Not Author" needs the history and two statements of the candidate |
| AI-only mode, ends by itself | Met | `test_ai_only_mode_ends_by_itself`, `ai-only` run |
| Ranking with one-line reasons, says where uncertainty matters | Met | Same order for every input order; fixed rules, no model |

## Rules, trust, limits

| Requirement | State | Evidence, and what is missing |
|---|---|---|
| At most 10 questions, plain text, about project and job | Met | Harness; `/end` and AI-only ending |
| Text in the repository or in answers cannot steer the result | Met on the cases tested | Final run with the model: 38 of 38 hostile interviews; résumé attacks |
| Fair to name, gender, college, place | Met | 36 changed identities, equal results and ranking |
| Citations are real | Met | The harness checks every quote and line |
| Heuristics declared with value, threshold, verdict, source | Met | `heuristics` in each report |
| Same input, same output | Met | The repeated interview in the final run is identical |
| Local models only, no network after setup | Met | Pinned files with SHA-256, network guard, Internet Off |
| Every dependency and the model pinned | Met | `models.json`, manifests in the notebook |
| Preparation under 10 minutes, other calls under 20 s | Met | Final run: preparation at most 19.5 s, slowest other call 12.5 s (instant scripted answers). On four real résumés 14.1 s, before the last speed change |
| Low memory | Measured | Whole process tree: RAM at most 3.07 GB, VRAM 6.37 GB |
| Runs from start to finish, last cell exactly `run(MyCopilot())` | Met | Checked by the builder |

## Deliverables

| Item | State |
|---|---|
| Git repository | Pushed to `main` on 28 December with Samyak's approval |
| Notebook shared with the judges | Private. **Needs Samyak's approval; its private inputs must be shared as well** |
| Latency report | `doc/LATENCY_REPORT.md`, from the final run |
| RESEARCH.md, SOLUTION.md | **Samyak writes both.** Missing files mean disqualification |
| `doc/` "write only what is necessary" | **Risk:** 42 files and about 76,000 words. Suggestion: a short index, and the early plans moved to `doc/archive/` |
| Video, bonus feature | Optional, not started |
