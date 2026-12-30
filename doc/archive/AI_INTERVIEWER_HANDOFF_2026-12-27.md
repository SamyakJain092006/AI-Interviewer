# Handoff, 2026-12-27 (Claude Code, working state)

Read with `doc/AI_INTERVIEWER_UNSEEN_AND_REALISTIC.md` (results so far) and `vendor/AI Interviewer Problem Statement.pdf`.

## State on 28 December, 10:30 IST (newest, replaces everything below)

- **The system is frozen.** The sealed set was scored once (`ai-interviewer-verify` v2; night research, section 22). Do not change `ai_interviewer/` because of that result. The code in the notebooks is the code that was tested (adapter manifest `7047cae4…`).
- Pushed to GitHub `main` with Samyak's approval.
- `ai-interviewer-final` v4 and the private practice notebooks v5 were pushed on 28 December; the run log has their results.
- Open for Samyak: `RESEARCH.md` and `SOLUTION.md` (only Samyak writes them); sharing the notebook and its private inputs with the judges; a spot-check of the labels; the size of `doc/`; rotating the Kaggle keys.

## State at 22:13 IST, 27 December (replaces "Judge tuning" and "Next steps" below)

Record of tonight: `doc/archive/AI_INTERVIEWER_NIGHT_RESEARCH_2026-12-27.md` (sections 1 to 16). Samyak asked at about 19:30 for improvements and research through the night, with one notebook kept ready for manual tests (`ai-interviewer-try`).

- Waiting in Kaggle's queue since 19:47: `ai-interviewer-lab` v1 (new judge inputs, completeness check, injections, speaking styles). When it ends, `runs/submission/chain-speed.sh` pushes `ai-interviewer-speed` (memory, speed, and all current tuning questions, bank-v7).
- Then: choose the marks by the rules in sections 6 and 14, freeze them, rerun all local suites, `python3 submission/pack_cases.py` (bank-v8), upload as a new version of `ai-interviewer-test-cases-2`, build, push `runs/submission/verify`. That run scores the sealed set (`bank-unseen-v8.json`, `blind-unseen-v8.jsonl`) once, read as section 13 says.
- Do not run `pack_cases.py` before the speed run has been pushed: the notebook pins the hash of the packed file.
- After it: `doc/LATENCY_REPORT.md` with `submission/latency_report.py`, push `runs/submission/submission` as `ai-interviewer-final`.
- Local suites: `python3 -m unittest discover` (261), `tests/run_cases.py` (7), `tests/adversarial/run_cases.py` (38), `resume_attack.py` (24), `fuzz.py` (156), `tests/fairness/identity.py` (36). Point `TMPDIR` at a disk folder, because `/tmp` fills up.
- Open for Samyak: another named author blocks "Author"; a false résumé claim is reported but does not change the verdict; pushing the repository; sharing with the judges.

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

## Done since (14:30 IST)
- Gaps 1–5: levels 1 to 4, before/after ownership questions, AI-only ending, deeper follow-ups in every area, job requirements shown by the matching area. Tests: `tests/test_interview_flow.py`.
- Gap 6: resume claims checked during `start` (`Interviewer._check_claims`), threshold not tuned.
- Gap 7: identity test 24/24 the same after fixing a name-matching bias on "(she/her)" (`tests/fairness/identity.py`). Speaking-style data ready (`runs/realistic/styles.json`), needs the model.
- The brief states whose commits the history holds. "Not Author" still needs two admissions.
- New judge `ai_interviewer/llm/notes_judge.py`: notes from the code when a question is asked, then a comparison. Thresholds are placeholders (0.5).
- The hand-written rules for two samples are off when the notes judge runs (the kit forbids depending on the samples).
- Local commit e09d0c1 on branch `submission-prep` in `.git-metadata`. Not pushed.

## Judge tuning
- Tuning: `bank-v3.json` with `blind-v3.jsonl` (654 answers). Sealed test: `bank-unseen-full.json` with `labels-unseen/blind.jsonl` (537 answers); score it once, after `THRESHOLDS` and `CLAIM_THRESHOLD` are frozen.
- CPU probe: `runs/realistic/probe3-cpu.jsonl` (12 questions of each purpose). Read it with `tests/realistic/show_probe.py`. "adapt" is the weak one.

## Next steps
1. When `ai-interviewer-final` v3 ends: `python3 submission/pack_cases.py`, upload with `kaggle datasets version`, `python3 submission/build_notebook.py`, push `runs/submission/verify`.
2. Tune thresholds on the tuning bank, freeze, score the sealed test once, record both.
3. Rebuild, run the verification again on the final code, write `doc/LATENCY_REPORT.md` with `submission/latency_report.py`, push `runs/submission/submission` as `ai-interviewer-final`.
4. Update the evidence pack, the inventory and `doc/AI_INTERVIEWER_UNSEEN_AND_REALISTIC.md`. Test results are for SOLUTION.md; RESEARCH.md is about the field.
5. Samyak: sharing the notebook and its private inputs with the judges, pushing the repository, spot-checking labels, both documents.
