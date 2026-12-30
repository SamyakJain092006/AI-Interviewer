# M1 Kaggle autopilot results

Kaggle access recovered on December 21. Samyak asked to hand off while the WA-3 smoke T4 job was running. The CPU fetch completed and verified all 14 files. Live output confirmed that WA-3 smoke setup succeeded with the pinned CUDA wheel. The smoke measurement exit and elapsed GPU minutes are pending. No Stage S job was submitted. [Live run checkpoint](../AI_INTERVIEWER_M1_RUN_LOG.md)

## Phase status

| Phase | Outcome | Evidence and scope |
| --- | --- | --- |
| 0 · December 7 retrieval | PASS | Nine archived Kaggle runs rescored locally. Benchmark decisions are below. |
| 1 · Stage S wave A | BLOCKED | WA-3 fetch passed, smoke setup passed, and smoke measurement is still running. WA-4's earlier smoke failed before model load. WA-4 Dataset v6 is confirmed. WA-1 and WA-2 are pending. |
| 2 · Stage S wave B | BLOCKED | WA-3/wave A execution precedes this phase. The local HF API check also failed to resolve. No Wave B registry entries were installed with unverified pins. Rounded group totals from the candidates file are WB-1 13.59 GB, WB-2 13.96 GB, WB-3 13.90 GB, WB-4 13.19 GB, WB-5 13.38 GB, WB-6 1.15 GB. Exact-byte caps and pinned rendering checks are pending. |
| 3 · Finalist selection | BLOCKED | Zero eligible Stage S results to rank. |
| 4 · Stage F | BLOCKED | Pending Stage S promotion. No full T4 measurements or finalist filter run. |
| 5 · M1b settings | BLOCKED | No finalists or measured Stage S settings base. No settings cards, variant measurements, paired sign tests or settings decisions. |
| 6 · Integrated C5 on T4 | BLOCKED | The integrated T4 gate is pending behind Waves A and B. |

## Stage S candidate status

Size classes and quants below are from the candidate inventory and file names. The quant file names for several models still need the pinned-tree check. A dash denotes a missing measurement. The historical WA-4 failure occurred at shared setup, before per-model testing.

| Model | Group | Size class | Quant | Load time | Peak VRAM with retrieval / RAM | F/C latency by tier and first call | Exact repeats by decision and wording | Schema / quote / injection | Gate status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| mellum2.1-12b-a2.5b | WA-1 | MoE or ≥12B | Q4_K_M | — | — | — | — | — | BLOCKED, pending run |
| qwen3.5-9b | WA-1 | 7–10B | Q4_K_M | — | — | — | — | — | BLOCKED, pending run |
| gemma4-e4b | WA-2 | 3–5B | Q4_0 | — | — | — | — | — | BLOCKED, pending run |
| jamba2-3b | WA-2 | 3–5B | Q8_0 | — | — | — | — | — | BLOCKED, pending run |
| ministral3-8b | WA-2 | 7–10B | Q4_K_M | — | — | — | — | — | BLOCKED, pending run |
| qwen3-4b-2507 (baseline) | WA-3 | 3–5B | Q8_0 | — | — | — | — | — | BLOCKED, pending run |
| qwen3.5-4b | WA-3 | 3–5B | Q8_0 | — | — | — | — | — | BLOCKED, pending run |
| seed-coder-8b | WA-3 | 7–10B | Q4_K_M | — | — | — | — | — | BLOCKED, pending run |
| minicpm5-2b | WA-4 | ≤2.5B | Q8_0 | — | — | — | — | — | BLOCKED, shared setup failed |
| ministral3-3b | WA-4 | 3–5B | Q8_0 | — | — | — | — | — | BLOCKED, shared setup failed |
| phi4-mini | WA-4 | 3–5B | Q8_0 | — | — | — | — | — | BLOCKED, shared setup failed |
| smollm3-3b | WA-4 | 3–5B | Q8_0 | — | — | — | — | — | BLOCKED, shared setup failed |
| granite4.2-8b (control) | WB-1 | 7–10B | Q4_K_M | — | — | — | — | — | BLOCKED, pending run |
| ministral3-14b (C only) | WB-1 | MoE or ≥12B | Q4_K_M | — | — | — | — | — | BLOCKED, pending run |
| gemma4-12b (C only) | WB-2 | MoE or ≥12B | Q4_0 | — | — | — | — | — | BLOCKED, pending run |
| glm4-9b-0414 | WB-2 | 7–10B | Q4_K_M | — | — | — | — | — | BLOCKED, pending run |
| qwen3.5-0.8b | WB-2 | ≤2.5B | Q8_0 | — | — | — | — | — | BLOCKED, pending run |
| granite4.2-3b (control) | WB-3 | 3–5B | Q8_0 | — | — | — | — | — | BLOCKED, pending run |
| intern-s1-mini | WB-3 | 7–10B | Q4_K_M | — | — | — | — | — | BLOCKED, pending run |
| minicpm4.1-8b | WB-3 | 7–10B | Q4_K_M | — | — | — | — | — | BLOCKED, pending run |
| afm-4.5b | WB-4 | 3–5B | Q8_0 | — | — | — | — | — | BLOCKED, pending run |
| gemma4-e2b | WB-4 | ≤2.5B | Q4_0 | — | — | — | — | — | BLOCKED, pending run |
| kanana1.5-8b | WB-4 | 7–10B | Q4_K_M | — | — | — | — | — | BLOCKED, pending run |
| kanana1.5-2.1b (control) | WB-5 | ≤2.5B | Q8_0 | — | — | — | — | — | BLOCKED, pending run |
| nanbeige4.2-3b | WB-5 | 3–5B | Q8_0 | — | — | — | — | — | BLOCKED, pending run |
| olmo3-7b | WB-5 | 7–10B | Q4_K_M | — | — | — | — | — | BLOCKED, pending run |
| qwen3.5-2b | WB-5 | ≤2.5B | Q8_0 | — | — | — | — | — | BLOCKED, pending run |
| minicpm5-1b | WB-6 | ≤2.5B | Q8_0 | — | — | — | — | — | BLOCKED, pending run |

The shared installer gate **failed** for WA-4 v1. Model load, peak VRAM ≤10 GB with retrieval, peak RAM ≤12 GB, per-style p95 ≤10 s and maximum <20 s, schema validity at 100%, byte-exact reproducibility and thinking-off checks are all unmeasured across the 28 models. The no-model RuleWorker has local M0 and simulation results. It has no M1 T4 measurements in this run. [Candidate inventory](prompts/M1_MODEL_CANDIDATES.json)

## Promotion, full evaluation and tuning

The frozen rule has 0/28 screened models for the all-gates filter. There is no candidate with a quote-exactness, injection-flip, speed or VRAM ranking. None of the top-three slots, size-class additions or baseline addition can be assigned. No finalist was promoted. Stage F's injection and `start` measurements and M1b's variant comparisons are pending. [Frozen protocol](prompts/M1_MODEL_FEASIBILITY_BUILD.md)

The conformance driver is packaged and locally verified. Stage S measures 64 record calls and two start calls per model, including a worker restart. Stage F measures 32 main calls per tier per style on its first pass, repeats and a shuffled replay, 40 injection pairs per style and 20 start calls. Conditional models use C only. FakeBackend passed all three phases and rejected tampered artifacts. All 119 unit tests passed. M0 reproduced 28/28 reports and 2/2 ranking files byte-for-byte. All seven Campus Eats fixtures passed across both connections and runs. [Driver](../../tests/m1_model/run.py) · [Local verification](../../runs/m1-autopilot-20261221T072609Z)

## Retrieval results

- **B vs C2 confirmation, measured on T4.** Both packed 24/37 groups and completed 19/32 answerable queries. C2 completed 3/5 cross-file cases to B's 1/5. Both completed 20/20 cold processes within the timing gate.
- **A vs C2 vs C5.** On the Kaggle synthetic comparison, all packed 60/74 across each of the three budgets. C2 and C5 found 74/74 in the pool. All passed the full-workload timing gate.
- **C5 top-two, measured on T4.** Current and top-two each packed 22/30 on transfer questions, above BM25's 16/30. Zero groups gained against the current packer, so top-two failed its advancement condition.
- **Embedding similarity, measured on T4.** Raw dot and Manhattan changed dense order and some packed contexts. Each tied cosine on all 90 answerable cases. The contract keeps cosine.
- **Integrated C5.** T4 qualification is pending, so there is no promotion decision. The 97% packed evidence target remains unmet in these runs. [December 7 tables and source rows](AI_INTERVIEWER_RETRIEVAL_DEC7_KAGGLE_RESULTS.md) · [Prepared integrated C5 package](../../runs/c5-artifacts/SUMMARY.md)

## Installer failure and local verification

The historical kernel named `measure-wa3` actually mounted WA-4. It verified 14,824,784,525 input bytes in 107.83 seconds, detected a Tesla T4 and failed when `ensurepip --upgrade --default-pip` exited 1. Setup took 149.23 seconds. The final notebook log record was at 165.35 seconds. That is approximately 2.76 historical GPU minutes from the log, separate from this session's zero minutes. [Historical diagnostics](../../runs/m1-results/ai-interviewer-m1-measure-wa3-v1)

The installer now skips venv bootstrapping and uses the image's pip under the offline guard. The regression exercised the failing bootstrap before the fix and passed after it. A Python 3.13 probe found a real pip installation inherited from a local site path. WA-3's live setup output confirmed the image pip and pinned wheel on T4. The earlier local checks below predate this run. [Installer](../../tests/m1_model/kaggle/install.py) · [Local verification](../../runs/m1-autopilot-20261221T071028Z)

| Local check | Result |
| --- | --- |
| Official harness demo | PASS |
| `python3 -m unittest discover -v` | 116/116 passed |
| Campus Eats integration | 7/7 fixtures. Both connections and both repeats produced equal replies in all 28 runs. |
| M0 default adapter | 28/28 report files and 2/2 ranking files byte-identical to the saved reference. Both official replay checks passed. |
| Rebuilt FakeBackend notebook | Smoke, repro and full exited zero. Tampered input rejected before phase execution. |

The current private code Dataset is `samyakjain092006/ai-interviewer-m1-code-4` v1, with manifest `50ea825edf47cae41c51b89242bcf79dfc2839d387c7e5361f91edb7f617be5b`. It replaced the archive from the prior DNS-blocked session. [Package](../../runs/m1-kaggle-20261221T072609Z) · [Run log](../AI_INTERVIEWER_M1_RUN_LOG.md)

## Open

Finish and collect WA-3 smoke v1, then start WA-3 Stage S if the smoke exit is zero. WA-4 v6, WA-1, WA-2, Wave B pinning and screening, finalist selection, Stage F, M1b, and integrated C5 remain open. The last available quota reading was 28.62 GPU hours. Continue tracking the independent 25-hour cap. Test 2 needs Samyak's labelled cases for judgment quality. The 97% retrieval target remains open.
