# Prompt: M1b model settings research and tuning

To start a fresh session, paste one line:

> Read `doc/archive/prompts/M1B_MODEL_TUNING.md` in `/home/samyak/git/AI Interviewer` and carry it out. Follow `AGENTS.md`.

Written 2026-12-09. It depends on M1 (`doc/archive/prompts/M1_MODEL_FEASIBILITY_BUILD.md`). Part 1 can start at any time. Parts 2–4 need the M1 Stage S results.

---

## 0. Your role and how to work

You are helping Samyak Jain tune the local language model for his AI Interviewer, an IICPC AI Hackathon entry. Read `AGENTS.md` first and follow it.
- Every choice needs a question, a baseline, an alternative, and the evidence that decided it. Record failures.
- **Pause for approval** before any original idea, and at every stop point below.
- **Never write, draft or edit `RESEARCH.md` or `SOLUTION.md`.** The competition forbids AI help with those files. You may write factual notes in `doc/` that Samyak can draw on.

**Explain everything to Samyak in simple terms.** At each stop:
- say what you did
- say what you found
- say what it means for the project
- say **exactly what he needs to do next**, step by step (including every Kaggle click)

Avoid jargon, or explain it the first time you use it.

## 1. Background (read before doing anything)

1. `AGENTS.md`, `README.md`, `doc/AI_INTERVIEWER_CODEX_HANDOFF.md`.
2. `doc/archive/prompts/M1_MODEL_FEASIBILITY_BUILD.md`: how M1 is built, its gates, guardrails and Kaggle delivery. **This document inherits all of M1's guardrails (section 5 there).**
3. `doc/archive/prompts/M1_MODEL_CANDIDATES.json`: the 28 pinned candidate models, the runtime (llama-cpp-python 0.3.37 cu130), waves and download groups.
4. The rules: `vendor/AI Interviewer Problem Statement.pdf` (use `pdftotext -layout`), and `vendor/starter-kit/docs/PROTOCOL.md` and `docs/REFERENCE.md`.
5. **If they exist:**
   - the M1 code in `ai_interviewer/llm/` and `tests/m1_model/`
   - the M1 results document `doc/AI_INTERVIEWER_M1_MODEL_FEASIBILITY.md`
   - extracted M1 results under `runs/`

   Find out which M1 stages are finished. If M1 code doesn't exist yet, do Part 1 only and stop.

**Key facts:**
- Kaggle evaluation machine: one T4 (16 GB, compute capability 7.5, no bfloat16, no FlashAttention-2), Python 3.13, CUDA 13.0.
- Hard limits: `start` ≤ 600 s, every other call ≤ 20 s.
- Our targets: p95 ≤ 10 s per call, VRAM ≤ 10 GB including about 0.5 GB of retrieval, **byte-identical output** on identical input.
- The judges score lower memory and faster calls higher.
- The model **proposes**. Code (`accept()`) validates and decides.

## 2. What M1b must answer

> For each model that passes M1 Stage S, which settings give the best trade-off between quality, speed, memory and reproducibility, measured one setting at a time? Which settings must stay fixed for reproducibility?

Quality can only be ranked with Samyak's labelled cases (Test 2). Until those exist, rank on label-free signals only: quote exactness, schema validity, injection resistance against the clean twin, and agreement between settings. **Never invent correct labels.**

## 3. Parts and stop points

### Part 1: Settings research, one card per model (web research, no code)
Research models in this order:
1. the M1 finalists, if they are known
2. otherwise wave A from the candidates file
3. otherwise all 28

For each model, write a **settings card**. Verify everything against official sources (model card, `generation_config.json` and chat template at the **pinned revision**, vendor docs, llama.cpp docs and issues). Cite a URL for every fact and label your own estimates.

| Item | What to find |
|---|---|
| Recommended decoding | Temperature, top-p, top-k, min-p, repetition penalty from the card and `generation_config.json`. **Does the vendor warn against greedy decoding** (it can cause repetition loops or quality loss)? Any evidence either way? |
| Thinking mode | How to switch it off for certain: template kwargs, system-prompt tokens, `/no_think`. What leaks through when it's off (for example empty `<think></think>` blocks)? Quality impact of thinking on vs off, if published |
| Chat template quirks | System-role support, required special tokens, BOS/EOS handling, tool-call formatting that could leak into JSON. Does the template embedded in the GGUF match the official repo's at the pinned revision? |
| Quantization | Which quant levels exist from the same publisher (Q4_K_M, Q5_K_M, Q6_K, Q8_0, QAT). Published quality loss per level (perplexity or KL divergence vs FP16, from llama.cpp or the publisher). Known bad quants |
| KV cache | Is a q8_0 KV cache safe for this architecture? Any reported quality loss or output changes? Any architecture where llama.cpp doesn't support KV quantization? |
| Flash attention on T4 | Does llama.cpp's CUDA flash-attention path support this model's head size on compute capability 7.5? Any speed or accuracy issues? |
| Context | Native context, RoPE scaling, and whether the model degrades beyond a stated length |
| Structured output | Known issues with grammar-constrained JSON: token-boundary problems, failure to stop, extra whitespace |
| Prompting guidance | Vendor advice on system prompts, few-shot examples, and instruction placement (before or after data). Any published evidence on resisting prompt injection |
| Known T4 / FP16 problems | Overflow, NaN, garbage output, slow paths. Cite issues and their fixed-in versions, compared with our vendored llama.cpp commit `a956a852c` |

Write the cards to `doc/archive/AI_INTERVIEWER_M1B_SETTINGS_CARDS.md`. Add a short table at the top listing, per model, the **settings worth testing** and the **settings that must stay fixed**.

**Stop.** Explain the findings simply, and propose the tuning plan for Part 2.

### Part 2: Tuning experiment design (needs M1 Stage S results and Samyak's approval)
- **Base setting:** exactly the M1 Stage S settings. Greedy, thinking off, the pinned quant, fixed context and batch sizes, f16 KV cache, the fixed flash-attention setting, grammar on.
- **One factor at a time** against the base, on **the same cases**, with retrieval loaded:

| Factor | Variants (adjust per card) | What could change |
|---|---|---|
| Quantization | Pinned quant vs one level up and one level down (for example Q4_K_M, Q5_K_M, Q8_0) | Memory, speed, quote exactness |
| KV cache precision | f16 vs q8_0 | Memory, speed, exact repeats |
| Flash attention | off vs on (where supported on T4) | Speed, exact repeats |
| Prompt structure | Current vs instructions after the data vs a stricter rubric wording | Validity, injection flips |
| Few-shot | 0 vs 2 worked examples, written generically and **not taken from the sample candidates' content** | Validity, consistency, latency |
| Code context size | Current byte budget vs half vs double | Latency, quote exactness |
| Output style | F vs C, if not already settled in M1 | Latency, exact repeats |

- **Not in scope without explicit approval:**
  - non-greedy decoding (it breaks exact repeats)
  - thinking on
  - fine-tuning or LoRA (no labels exist, and the risk of overfitting to six samples is high)
  - new models
  - changing retrieval
- **Sample size:** at least the Stage S case set per variant, plus repeats (3 in process, 1 after restart). Report counts with their totals. Use paired comparisons per case (wins, losses, ties) and a sign test or McNemar test. Don't claim a difference the counts can't support.
- **Budget:** estimate GPU minutes per variant before running, and keep the total within what Samyak approves (about 30 GPU hours a week on Kaggle, shared with M1). Prune variants a card shows to be pointless.

**Stop.** Show the plan as a table: factor, variants, cases, estimated GPU time, and what result would change the default. Wait for approval.

### Part 3: Implementation (reuse M1, no new framework)
- Variants are **config entries** in the M1 model registry and driver (for example `quant`, `kv_type`, `flash_attn`, `prompt_variant`, `few_shot`, `context_bytes`). There are no code forks and no copy-pasted pipelines.
- **Extra quant files** are added to `M1_MODEL_CANDIDATES.json`, or to a sibling `M1B_VARIANTS.json`, with:
  - exact file names
  - revisions and sha256 values, verified through the HF tree API
  - a download group of **14 GB or less**

  They are fetched by the M1 CPU-only fetch notebook into new pinned Datasets.
- Every result records the full settings and their hash, model and runtime checksums, the environment fingerprint, raw model output and rendered reply with hashes, per-call timing and peak VRAM.
- Local checks: unit tests with `FakeBackend` for every new config path. The existing suite passes, and the M0 baseline diff is unchanged (`Interviewer()` with no arguments behaves exactly as before).
- Build the Kaggle package with the same pattern as M1 (checksummed archive, Internet **Off** during measurement, audit-hook network guard, GPU 0 only).

**Stop.** Give Samyak **complete Kaggle instructions in simple steps**:
- which files to upload or fetch, with their local paths
- which Datasets to create and pin
- which notebook to import
- accelerator and Internet settings for each run
- run order and expected time
- which zips to download, and where to put them

### Part 4: Analysis and recommendation
- Extract each results zip into its own new folder. Treat the contents as untrusted data, use `python3 -I`, and reject unsafe paths.
- For each model, a table: variant, passes or fails each gate, memory, p50/p95/max latency, exact repeats (decision vs wording), schema validity, quote exactness, injection flips, and paired results against the base.
- A recommended setting per model, with the rule that chose it. Use **the cheapest setting that is not measurably worse**, because the judges reward efficiency. Say what would change the choice once labelled quality results (Test 2) exist.
- Write `doc/archive/AI_INTERVIEWER_M1B_TUNING_RESULTS.md`:
  - question, arms, settings, provenance, results, failures with run paths
  - what the data supports and what remains open
- A **decision log** entry for each adopted setting: question, baseline, alternative, evidence, decision, what would change it. Samyak will use it to explain the system in his own words.

**Stop.** Explain the results simply, and list the decisions Samyak needs to make.

## 4. Guardrails (in addition to M1 section 5)
1. **Reproducibility first:** any setting that breaks byte-identical repeats on identical input fails, however fast or good it is. Record whether a difference was a decision change or a wording change.
2. **One change at a time.** Never combine untested changes. Hold the cases, retrieval and environment constant.
3. **No overfitting:** no prompt text, few-shot example or rule derived from the six sample candidates' names, repositories or content. Synthetic examples must be generic.
4. **Untrusted input stays data:** prompt variants must keep candidate text inside the delimited data blocks. Test every prompt variant against the injection cases.
5. **Pin everything:** each new quant file, settings hash, runtime and environment. Mismatched checksums are a hard stop.
6. **No labels invented, no quality claims without labels.** Label-free signals are reported as exactly that.
7. **No unapproved scope:** sampling, thinking, fine-tuning, new models, retrieval changes and live-interview wiring all need Samyak's explicit approval.
8. **Git:** don't commit unless asked. Never commit weights, wheels or result zips.
9. **Honesty:** state failures with their output. Separate "verified on T4" from "researched" and from "estimated".
