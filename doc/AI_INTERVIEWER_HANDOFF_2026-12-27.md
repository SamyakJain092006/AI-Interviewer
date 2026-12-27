# Handoff, 2026-12-27 (Claude Code, working state)

Read with `doc/AI_INTERVIEWER_UNSEEN_AND_REALISTIC.md` (results so far) and `vendor/AI Interviewer Problem Statement.pdf`.

## Approved by Samyak today
Items 1–4 (unseen repositories, realistic interviews, hostile input, ablation), then "get started on a fix for all the asks". Not approved: publishing or pushing the Git repository, the bonus feature. RESEARCH.md and SOLUTION.md are written only by Samyak.

## Gaps against the problem statement, in order
1. Skill levels: understanding stops at 2, design at 3, level 4 (adapt) never tested, level 1 never given.
   Plan: ladder per area (how, then why or adapt when credited; what when not). Adapt questions from a small table keyed on the construct in the code.
2. Questions a code reader cannot answer well. Plan: ownership questions about what the code did before a commit and why it changed (the hunk holds both versions).
3. AI-only mode must end by itself. Plan: stop when every area is settled or has two uncredited answers.
4. Go deeper on vague answers in every area.
5. Job requirements about design, version control and general programming should use the matching area's evidence (affects ranking).
6. Résumé claims are almost all "unverifiable". Plan: check them against code with the model during `start`.
7. Fairness test: same content in fluent, short, nervous and imperfect English; changed name, gender, college, place.
8. "Not Author" today needs two admissions. Any wider rule must never accuse a genuine author.
9. Latency report, Git commit, sharing of the notebook and its private inputs with the judges.

## Open question that comes first
Five answers on the CPU suggest the frozen judge credits some confident wrong answers (yes 0.84 and 0.95). `tests/realistic/judges.py` compares four designs; `probe_judges.py` records raw probabilities. Tune only on `runs/realistic/bank.json` (samples). `bank-unseen.json` is the final test for a new judge: not blind-labelled yet, never used for judging.

## Running or waiting
- CPU probe: `runs/realistic/probe-cpu.jsonl` and `.log` (resumes if restarted with the same command; 60 questions, four designs).
- Kaggle `ai-interviewer-final` v3: queued since 07:28 UTC, old adapter, new submission route. Watcher writes `runs/submission/out-final-v3.status`. The automatic push of the verify run was stopped on purpose.
- Next GPU slot: `runs/submission/verify` (rebuild with `pack_cases.py`, then `build_notebook.py`; upload a new version of the private dataset `ai-interviewer-test-cases` first). Add the judge probe to it. One GPU job at a time.
- `ai-interviewer-try` v1 is ready for hands-on testing (switch on the T4).

## Do not submit `ai-interviewer-final` yet
v3 has the right last cell but the older adapter. Push again from `runs/submission/submission` after verification.
