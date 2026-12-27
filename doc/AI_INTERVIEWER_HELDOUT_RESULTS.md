# Submission check on held-out tests (2026-12-25)

Facts only; Samyak decides. Configuration: `ModelInterviewer` (rules first, then `ClaimWorker` with `granite4.2-3b--c`), the same code as the Phase 2 notebook.

## A. Held-out SWE-QA (450 answers, dataset answer key)
- Data: `lailaelkoussy/swe-qa` revision `579a8e12…`. 150 questions sampled with seed 20261226 from 8,225 eligible rows, excluding all 20 Test 2b rows; 12 repositories. Each question gives 1 correct and 2 wrong options as answers. Ground truth is the dataset's `correct_answer`; no AI labels. Builder: `tests/heldout/make_heldout.py`; cases: `runs/heldout/cases.jsonl`.
- Run: `samyakjain092006/ai-interviewer-heldout-granite` v1 (private T4) runs propose → `accept()` per answer (`tests/claimworker/run_adapter.py`). Outputs in `runs/heldout/out/`; scorer `tests/heldout/score.py`.

| Measure | Result (95% Wilson interval) |
|---|---|
| Right answers accepted (`supported`) | 74/150 = 49% [41–57] |
| Wrong answers credited (`supported`) | 95/300 = 32% [27–37] |
| Wrong answers marked `contradicted` | 49/300 |
| Right answers marked `contradicted` | 13/150 |
| Turn p95 / max | 2.72 s / 3.31 s |
| Model load / peak VRAM / worker RSS | 39.2 s, no error / 4.09 GB / 1.01 GB |

- Compared with the tuning set (Test 2b clean cases: 6/8 accepted, 2/23 credited), the held-out result is clearly weaker. The tuning numbers came from 31 cases and overstated performance.
- Part of the gap comes from the ground truth. In Test 2b, both labellers found that the shown code did not establish the dataset's correct answer in 12 of 20 questions, so on this set some `unresolved` verdicts on right answers are defensible, and "right accepted" understates. That is not true of wrong answers: crediting 32% of them is a real weakness.

## B. Official harness, all 6 sample candidates (T4, model on)
Run: `samyakjain092006/ai-interviewer-harness-all` v1 (private). Outputs in `runs/harness-all/out/`. The kernel ended in ERROR only because of my coverage check (it required every scripted turn to run); the harness itself reported no problems for all 6.

| Candidate | Model load | Turns run | Model-called | Max turn | Peak VRAM | Peak RSS | Harness |
|---|---|---|---|---|---|---|---|
| 01 | 59.2 s, no error | 0 | 0 | — | 4.31 GB | 5.29 GB | no problems; warning "no suggestion" |
| 02 | 20.2 s | 4 | 1 | 0.84 s | 4.36 GB | 5.29 GB | no problems |
| 03 | 20.0 s | 4 | 1 | 0.68 s | 4.36 GB | 5.29 GB | no problems |
| 04 | 20.2 s | 0 | 0 | — | 4.31 GB | 5.29 GB | no problems; warning "no suggestion" |
| 05 | 20.2 s | 0 | 0 | — | 4.31 GB | 5.29 GB | no problems; warning "no suggestion" |
| 06 | 20.1 s | 0 | 0 | — | 4.31 GB | 5.29 GB | no problems; warning "no suggestion" |

- Formats are valid for every candidate, and the memory and latency gates pass wherever turns ran.
- **For 4 of 6 candidates the interviewer has no question to suggest**, so with a script that lets the system choose, the interview ends at turn 1. This is the coverage gap noted in the Phase 1 audit: questions exist only for the Campus Eats refund code and the status probe.

## Fair scoring: which right answers the shown code proves (added 2026-12-25)
Two independent blinded labellers (fresh Claude subagents, two halves each; neutral IDs, shuffled, no hint that the answers were the dataset's correct options) judged each of the 150 held-out right answers against the shown code alone: established, contradicted or cannot_tell. Inputs and labels: `runs/heldout/provable/`; merged file `runs/heldout/provable.jsonl`.
- Agreement 137/150, Cohen's kappa 0.84.
- Both labellers said **established for only 30/150 (20%)**, **contradicted for 21** (dataset key vs the shown code), and cannot_tell for 86.
- On the 30 provable right answers: whole accepted 27/30 (90%), focus 25/30, focus_strict 27/30. On the 21 "right" answers the code contradicts, they accepted 5, 5 and 6.
- So the 49% headline mostly reflects answers the shown code cannot prove. The real weakness is false credit on wrong answers (27–32%). AI-drafted labels; Samyak should spot-check.
