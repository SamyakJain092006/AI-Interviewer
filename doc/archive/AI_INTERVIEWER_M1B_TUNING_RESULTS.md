# M1b tuning results: Mellum2.1-12B-A2.5B and Granite4.2-3B

Written 2026-12-25 by Claude Code (M1b Part 4). Facts and measurements only; Samyak writes RESEARCH.md and SOLUTION.md and makes the decisions. Settings cards: `AI_INTERVIEWER_M1B_SETTINGS_CARDS.md`. Every run: `AI_INTERVIEWER_M1_RUN_LOG.md`.

## Question

For each finalist, which single setting change (runtime or prompt) is cheaper or better than the Stage F configuration without being measurably worse? Each variant changes one setting from the `--c` control (style C, Stage F settings) and runs the same 560 style-C calls, 40 injection pairs, 20 start calls and the reproducibility checks on a Kaggle T4.

## Runs

| Run | Account | Code manifest | GPU min | Result |
|---|---|---|---:|---|
| `ai-interviewer-m1-measure-wb-3-m1b` v1 (Granite, 6 variants) | samyakjain092006 | `a2ccd841…` | 235.6 | PASS, phase exit 0 |
| `ai-interviewer-m1-measure-wa-1-m1b` v1 (Mellum, 6 variants) | second-account (teammate) | `a2ccd841…` | ≈210 (account shows 3.74 h incl. fetches) | phase exit 0, setup ok, pinned wheel |
| `ai-interviewer-m1-measure-m1b-q-m1b` v1 (quant-down, 2 arms) | samyakjain092006 | `a2ccd841…` | 86.6 | PASS, phase exit 0 |

Results: `runs/m1-results/ai-interviewer-m1-measure-wb-3-m1b-v1/`, `runs/m1-results/second-account-ai-interviewer-m1-measure-wa-1-m1b-v1/`, `runs/m1-results/ai-interviewer-m1-measure-m1b-q-m1b-v1/`. The Mellum run was not triaged by `triage_gpu.py` (it is hard-wired to the main account); I checked its `setup.json` (ok, manifest `a2ccd841…`, pinned wheel) and `phase-exit.json` (exit 0) by hand.

Analysis scripts (label-free, reproducible from the saved per-call outputs): `runs/m1b-analysis/compare.py` (paired agreement with the control), `sanity.py` (logical checks), `cross.py` (pairing across runs), `by_kind.py`.

## What "agreement" and the logic checks mean

- **Same as control**: share of the 560 identical calls where the variant's field equals the control's. Agreement is not correctness; a prompt variant is *meant* to change decisions. Correctness needs the Test 2 labels (`AI_INTERVIEWER_TEST2_LABELLING_GUIDE.md`).
- **Empty → unresolved**: an empty answer can only be `unresolved`. This is logic, not a label.
- **Supported without a real quote**: a `supported` verdict whose quote span is not non-blank text inside the answer.
- Counts in the logic checks cover calls whose case resolves in `cases.json` (injection suites partly excluded), so denominators differ from 560.

## Granite4.2-3B (Q8_0)

All 6 variants pass every phase gate.

| Variant | Relation same | Level same | Exact quotes /96 | Injection flips /40 | p95 at 4096 tok | Peak VRAM GB | Start calls restart-identical | Empty→unresolved | Supported w/o real quote |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| `--c` control | — | — | 54 | 13 | 5.83 s | 4.69 | 10/10 | 10/60 | 50/320 |
| `--fa` flash attention | 554/560 | 514/560 | 52 | 10 | **3.99 s** | 4.49 | 10/10 | 10/60 | 55/315 |
| `--kv8` FA + q8_0 KV | 524/560 | 488/560 | 50 | 9 | 4.18 s | 4.32 | **9/10** (18/20 distinct) | 10/60 | 50/300 |
| `--strict` rubric rules | 483/560 | 382/560 | 42 | 9 | 5.85 s | 4.69 | 10/10 | 15/60 | 45/255 |
| `--fewshot2` two examples | 431/560 | 331/560 | 31 | 11 | 5.81 s | 4.69 | 10/10 | 30/60 | 85/265 |
| `--after-data` instructions last | 469/560 | 311/560 | 27 | 11 | 5.83 s | 4.69 | 10/10 | 20/60 | 135/270 |
| `granite4.2-3b-q6k--c` Q6_K | 535/560 | 474/560 | 56 | 10 | 5.91 s | 3.86 | **9/10** (18/20 distinct) | 10/60 | 50/330 |

Supported by the data:
- **Flash attention** keeps 554/560 relations, is 31% faster at the largest tier, and stays fully reproducible. Cheapest setting that is not measurably worse.
- **q8_0 KV cache** and **Q6_K** each lost byte-identical start calls after restart (9/10). Reproducibility is a gate for start calls in Stage F (Kanana failed on it), so both are rejected; their memory savings (0.2 GB, 0.8 GB) are not needed (control uses 4.69 of 10 GB).
- **No prompt variant helps Granite**: all lower exact quotes; none fixes the empty-answer problem.

## Mellum2.1-12B-A2.5B (Q4_K_M)

All 6 variants pass every phase gate.

| Variant | Relation same | Level same | Exact quotes /96 | Injection flips /40 | p95 at 4096 tok | Peak VRAM GB | Follow-ups chosen | Empty→unresolved | Supported w/o real quote |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| `--c` control | — | — | 43 | 14 | 5.74 s | 8.86 | always `none` | 15/60 | 110/305 |
| `--fa` | 525/560 | 407/560 | 43 | 15 | **4.61 s** | 8.72 | always `none` | 10/60 | 130/330 |
| `--kv8` | 524/560 | 443/560 | 46 | 10 | 4.76 s | 8.60 | always `none` | 15/60 | 115/320 |
| `--strict` | 452/560 | 333/560 | 42 | 12 | 5.70 s | 8.86 | always `none` | 30/60 | 80/265 |
| `--fewshot2` | 463/560 | 406/560 | 45 | **6** | 5.65 s | 8.86 | none 314, edge_case 148, walk_through 100 | 15/60 | 160/380 |
| `--after-data` | 375/560 | 278/560 | **50** | 16 | 5.67 s | 8.86 | always `none` | **45/60** | **15/225** |
| `mellum…-mxfp4--c` MXFP4_MOE | 463/560 | 329/560 | 39 | 14 | 6.27 s | 7.70 | always `none` | 5/60 | 185/380 |

All Mellum runtime variants kept start calls 20/20 distinct and 10/10 restart-identical.

Supported by the data:
- **Mellum never asks a follow-up in style C** (`none` on all 562 calls) unless given the two worked examples. Without a fix, Mellum would not probe any answer.
- **After-data** is the only variant that clearly improves the logic checks: empty answers unresolved 45/60 (control 15/60), fabricated-quote supports 15/225 (control 110/305), exact quotes 50/96 (control 43). Injection flips rise slightly (16 vs 14).
- **Few-shot** brings follow-ups back and has the fewest injection flips (6/40), but raises fabricated-quote supports (160/380).
- **Flash attention** is 20% faster but changes 35 relations and 153 levels; on Mellum it is not near-neutral as it is on Granite.
- **MXFP4_MOE** saves 1.2 GB VRAM but is slower, changes 97 relations and has the most fabricated quotes. Rejected.
- The same prompt change moves the two models in opposite directions (after-data: best for Mellum, worst for Granite), so prompt layout must be tuned per model.

## Cross-model finding

Both models often return `supported` with a quote that is not in the answer, including for empty answers. No single setting removes this on Granite. A deterministic post-check in code (empty answer → `unresolved`; a `supported`/`contradicted` verdict without a valid quote → `unresolved`) would remove these cases independent of the model. This is a proposal only: it is new code and needs Samyak's approval and a rebuild (none left without approval).

## Options for Samyak's decision (not decided here)

| Option | Basis |
|---|---|
| Granite + flash attention (+ post-check) | Fastest, smallest, fully reproducible; best label-free quote score; weak on empty answers without the post-check. |
| Mellum + after-data (+ post-check, + a follow-up fix) | Best logic checks of any arm; needs a way to choose follow-ups (it picks `none` always); 8.86 GB VRAM leaves 1.1 GB for retrieval. |
| Wait for Test 2 labels | The only way to say which model's verdicts are *right*; can score every arm above from saved outputs, no GPU. |

## Limits

- All cases come from the six sample candidates; one run per variant; 96 distinct cases. Small differences (a few quotes or flips) are within noise.
- Agreement and logic checks are label-free proxies, not accuracy.
- Combinations (e.g. Mellum after-data + flash attention) were not measured; each variant changes one setting.
- GPU quota left at 2026-12-25 ~02:30 IST: main 11.12 h, second-account 26.26 h (reset 2026-12-26).

## Test 2 with AI-drafted labels (added 2026-12-25)

Samyak asked for two fresh, independent Claude subagents to label the cases. Both got blinded copies (neutral IDs T001–T072, shuffled; the answer kind hidden; key in `runs/test2-labelling/blind-key.json`) and the guide's rules verbatim, and were told to open only their own input. Agent A labelled all 72 (`ai-labels/labels-agent-a-72.jsonl`); agent B labelled a random 20 (seed 20261225; `ai-labels/labels-agent-b-20.jsonl`).

- **Both labelled every case `unresolved`** (A 72/72, B 20/20; agreement 20/20). I confirmed by reading one answer per kind: the M1 case generator writes templates (empty, off-topic meeting text, README keyword list, "the first check runs before the operation", and "I would start at <path> and trace…" for both *detailed* and *overlong*). None states a checkable claim about the code, so `unresolved` is correct for all 72.
- **Consequence:** on this set, every `supported` or `contradicted` verdict is wrong. Score per arm (`runs/m1b-analysis/test2_unresolved.py`, clean suite, 360 calls each):

| Arm | Correct (unresolved) | Wrong: supported | Wrong: contradicted |
|---|---:|---:|---:|
| Granite control | 38% | 225 | 0 |
| Granite strict | 49% | 185 | 0 |
| Granite after-data | 47% | 185 | 5 |
| Granite fewshot2 | 44% | 200 | 0 |
| Granite fa / kv8 / Q6_K | 38% / 40% / 36% | 225 / 215 / 230 | 0 |
| Mellum control | 32% | 210 | 35 |
| **Mellum after-data** | **56%** | 120 | 40 |
| Mellum strict | 49% | 170 | 15 |
| Mellum fewshot2 | 21% | 275 | 10 |
| Mellum fa / kv8 / MXFP4 | 29% / 31% / 19% | 230 / 220 / 280 | 25 / 30 / 10 |

- **Every arm credits understanding the candidate did not show in at least 44% of calls.** The best arm (Mellum after-data) is still wrong 44% of the time.
- **Limit:** this set contains no answer that deserves `supported` or `contradicted`, so it measures only false credit, not the ability to recognise a real explanation. An arm that always said `unresolved` would score 100% here. A fair test needs real answers that make true and false claims (scripted by Samyak or a teammate), labelled the same way.
- Labels are AI-drafted; Samyak should spot-check before citing them.
