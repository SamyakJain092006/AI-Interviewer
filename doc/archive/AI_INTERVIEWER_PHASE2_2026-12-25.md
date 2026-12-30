# Phase 2 scripted T4 evaluator, 2026-12-25

## Attempt 1

The model loaded in 43.5 seconds with `model_error=None`. The notebook sampled 4,115 MiB peak device VRAM and 5,168,140 KiB peak process-tree RSS. The harness exited 0 and found no reply problems. With `HARNESS_SCRIPT` unset, the default candidate 01 produced no opening question, so no answers were recorded and turn latency was unmeasured. [Attempt 1 log](../../runs/phase2-t4-v1/ai-interviewer-evaluator-draft.log)

## Decisions for the next attempt

- **Which interview exercises the model?** The baseline inherited the harness defaults. A scripted AI-only interview on either sample that produces questions would use only generated suggestions, but a complete opening answer can end that route after one turn. The notebook now uses two Copilot scripts with the same four answer cases. Each accepts the opening suggestion, then names the remaining questions explicitly so all four records run regardless of the earlier assessment. The no-artifact run reproduced the baseline's zero-turn behavior and showed four valid records per sample with the scripts. A missing opening suggestion or fewer than four records on the pinned inputs would invalidate the scripted run. [Campus Eats script](../../runs/phase2-20261225-OVEgRy/scripts/candidate_02.json) · [Parcel Tracker script](../../runs/phase2-20261225-OVEgRy/scripts/candidate_03.json)
- **How do we tell whether the model was exercised?** The baseline logged model initialization. The hybrid worker's model-verdict flag is an alternative, but it can be set when the rules defer on a rules-only run. The notebook counts completion calls to the model worker per record and uses the harness's record timings. Both scripts showed zero calls without artifacts and exactly one call, on turn two, through the real ClaimWorker with a fake backend. A successful T4 load with zero completion calls invalidates scripted coverage.
- **How should memory be attributed?** The baseline sampled the notebook's process-tree RSS and device 0 VRAM across one subprocess invocation. Reusing a single loaded model would reduce setup time but would make the second interview a warm-session measurement. The notebook keeps the same sampling method and starts one fresh process per interview so each peak includes its own model load. Fresh-load latency is reported separately from record latency. The summary uses nearest-rank p95, which equals max at four turns, and converts KiB and MiB to decimal GB. Sampling may miss brief peaks.

## Local verification

| Check | Result |
| --- | --- |
| Full generated notebook without artifacts | Both samples completed four turns with zero model calls and harness exit 0. All eight record timings were present. Peak VRAM was unavailable on the local CPU. |
| Generated notebook driver with real ClaimWorker and fake backend | Both samples completed four turns and made one completion call each, on the paraphrase. Both harness runs exited 0. |
| `python3 -m unittest discover` | 155 passed. |
| `python3 -m tests.run_cases vendor/starter-kit tests/campus_eats/oracle.py <fresh-dir>` | Seven cases passed across 28 class and JSON Lines runs. |
| Packaging | The notebook's first cell installs the offline guard. Private GPU and Internet Off metadata and all 17 adapter overlay hashes matched the previous build. |

Actual T4 turn latency, peak memory with inference, and repeated model replies remain to be measured. The generated notebook writes each interview's measurements and harness result to `results/phase2-metrics.json` inside the timestamped work directory. [Notebook](../../runs/phase2-20261225-OVEgRy/notebook.ipynb)

## T4 verification, attempt 2 (added by Claude Code, 2026-12-25)
`samyakjain092006/ai-interviewer-evaluator-draft` v2 (private, Internet Off, pinned inputs; overlay hashes matched the working tree before push). Outputs: `runs/phase2-t4-v2/`. Attempt 1 (v1, `runs/phase2-t4-v1/`) loaded the model (43.5 s, no error, 4.0 GB VRAM) but ran no turns: no script, and candidate_01 has no question source.

| Run | Model load | Turns | Model-called turns | p95 / max turn | Peak VRAM | Peak RSS (process tree) | Harness |
|---|---|---|---|---|---|---|---|
| candidate_02 (Campus Eats) | 45.2 s, no error | 4 | 1 | 0.81 s / 0.81 s | 4.36 GB | 5.29 GB | no problems |
| candidate_03 (Parcel Tracker) | 22.2 s, no error | 4 | 1 | 0.72 s / 0.72 s | 4.36 GB | 5.29 GB | no problems |

All gates pass: p95 ≤ 10 s, max < 20 s, VRAM ≤ 10 GB, RAM ≤ 12 GB, valid harness replies. Candidate_02 assessments matched the design. Turn 1: correct answer, decided by the rules, confirmed. Turn 2: paraphrase, the claim check said supported, shown as "Unconfirmed model verdict". Turn 3: wrong answer, contradicted by the rules. Turn 4: empty answer, unresolved.

Limit: only 1 model call per interview; this verifies the integrated path and memory, not model accuracy (see `AI_INTERVIEWER_CLAIM_WORKER_RESULTS.md`). Not yet approved as the submission.
