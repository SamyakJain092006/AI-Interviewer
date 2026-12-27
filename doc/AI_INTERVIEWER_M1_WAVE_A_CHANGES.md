# M1 wave A extension: decisions and changes (2026-12-09)

This extends the Codex M1 build (Stages 1–3, package `runs/m1-kaggle-20261209T111830837Z/`) from two models to the twelve wave A models. The Codex design is unchanged: the model proposes, `accept()` decides, inference runs in a child process, and outputs are grammar-constrained and then validated.

## Decisions (Samyak)
| Decision | Choice |
|---|---|
| Output Style C (categories plus templated wording) | Approved as a comparison arm next to Style F |
| Screen scope | Wave A first: 12 models in 4 download groups. Wave B later with the same code |
| Run order | Extend first, then run everything together (option B), rather than running the two-model package early |

## Changes and their evidence
| Change | Why | Evidence |
|---|---|---|
| Runtime wheel `v0.3.37-cu124` → `v0.3.37-cu130` | Matches Kaggle's CUDA 13.0, 0.89 GB instead of 2.06 GB. The source-build fallback is kept | GitHub release asset size and sha256 verified 2026-12-09. Kaggle reports CUDA 13.0 and driver 580 (`runs/m0-kaggle-results`) |
| 10 models added to `ai_interviewer/llm/models.json`. Every model has `group`, `candidate_key` and `role` | Benchmark the eligible models across families, not just Qwen | GGUF size and sha256 at the pinned revision confirmed through the HF API for all 12 (`runs/m1-wave-a-pins/hf-check.json`) |
| Fetch split into parts: `runtime`, `WA-1` … `WA-4` | A single artifacts Dataset of all models would not fit Kaggle's ~19.5 GB working disk | Dry run against live metadata: runtime 1.07 GB, each group 13.8 GB or less, 90 files, all with integrity metadata |
| Measurement stages several attached Datasets (`stage_artifacts`) into one verified view | One code + one runtime + one group per run | Unit tests: merge, duplicate part, missing runtime, model in two parts, tampering |
| Driver `--models`, plus per-model renderer failures recorded instead of aborting | Screen whichever group is attached; one bad template must not stop the group | Unit tests; local simulation |
| **Chat-template date pinned** (`runtime.template_date = 2026-01-01`) | SmolLM3's template printed *today's date* into every prompt, so identical inputs would render differently on another day. Ministral's templates also read the date (default system prompt only) | Local render check before the fix: `Today Date: 09 December 2026`; after: `01 January 2026` |
| `fix_mistral_regex=True` for both Ministral tokenizers | transformers warned that the Ministral tokenizer regex tokenizes incorrectly. That only affects our token counting for budgets, since llama.cpp tokenizes from the GGUF | transformers 5.20.2 warning during the local render check |

## Local verification
- **Prompt rendering:** all 12 models render a real case in both styles under Python 3.13 with transformers 5.20.2, using the pinned tokenizer files. Rendering is byte-identical when repeated. Thinking-capable templates emit an empty `<think></think>`, which is the thinking-off form. Report: `runs/m1-wave-a-pins/render-check/report.json`.
- **Tests:** 114 unit tests pass (Codex's tests plus `tests/test_m1_wave_a.py`). One Codex test was updated to expect the pinned template date.
- **M0 unchanged:** a fresh M0 run gives byte-identical reports for all 24 interviews, and the same ranking (`runs/m1-wave-a-m0check`).
- **Notebook simulation** with FakeBackend and two attached parts: smoke, full and repro pass, and tampering is rejected (`runs/m1-waveA-simulation-20261209T125101Z/verification.json`).
- **Not yet verified:** the CUDA 13 wheel on Kaggle, any real generation, VRAM, latency and reproducibility on the T4. That is what the Kaggle runs measure.

## Incident
While starting this work, the main Claude session overwrote three Codex files (`ai_interviewer/llm/__init__.py`, `schemas.py` and `models.json`). All three were restored exactly: compiled-code match for the Python files, and all 129 files match the Codex package manifest. Copies are in `runs/recovery-20261209/`.

## First Kaggle smoke run (2026-12-09, `runs/m1-results/smoke-20261209T144232Z`)
- **Environment confirmed:** Python 3.13.16, Tesla T4 on driver 580.178.04 with CUDA 13.0, torch 2.11.0+cu130, 32 GB RAM, 20 GB free in `/kaggle/working`. The code Dataset staged and verified. No blocked network events.
- **Failure:** setup stopped after 392 s with `missing or unsafe input file: source/llama_cpp_python-0.3.37.tar.gz`. No model was loaded.
- **Probable cause:** Kaggle unpacks archive files (`.tar.gz`, `.zip`) when it builds a Dataset. The `.whl` files, which are also zips by format, were verified, so Kaggle seems to go by file extension. The run did not record a listing of the mounted files, so this is inferred rather than confirmed.
- **Fix:**
  - The source distribution is now stored as `…tar.gz.pinned`. The fetch step refuses any artifact name Kaggle would unpack, and the fallback build copies the file back to its real name and re-checks its sha256 first.
  - Failed setups now save `input-listing.txt` of the mounted inputs.
  - Regression test added.
  - New package: `runs/m1-kaggle-waveA-20261209T145131Z/`. Only the **runtime** part and the **code** Dataset need recreating. The four model-group Datasets are unaffected.
