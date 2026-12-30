# M1b settings cards: Mellum2.1-12B-A2.5B and Granite4.2-3B

Written 2026-12-24 by Claude Code for M1b Part 1 (`doc/archive/prompts/M1B_MODEL_TUNING.md`). Factual notes only; Samyak writes RESEARCH.md and SOLUTION.md himself.

Scope: the two models Samyak approved for tuning on 2026-12-24 after Stage F. Mellum passes every gate in both styles. Granite passes in style C only (style F p95 10.4 s). Kanana1.5-2.1B failed Stage F; OLMo3-7B passes in style C but flipped 71/80 injection pairs, so it is not carried.

Sources were read at the **pinned revisions** in `ai_interviewer/llm/models.json`. "Measured" means our own Kaggle T4 runs (`doc/AI_INTERVIEWER_M1_RUN_LOG.md`). "Estimate" marks my own reasoning. llama.cpp facts come from current upstream sources, which are newer than the vendored commit `a956a852c` inside llama-cpp-python 0.3.37; each such fact is a hypothesis that the T4 run confirms or refutes.

## Summary table

| Model | Worth testing | Must stay fixed |
|---|---|---|
| Mellum2.1-12B-A2.5B (Q4_K_M) | Quant down to MXFP4_MOE; flash attention on; q8_0 KV cache (with flash attention on); prompt structure; 0 vs 2 few-shot; code context half/double | Greedy decoding; Instruct variant (no thinking); grammar on; style C (F also passes, keep as a reference arm); n_batch/n_ubatch; seed |
| Granite4.2-3B (Q8_0) | Quant down to Q6_K; flash attention on; q8_0 KV cache (with flash attention on); prompt structure; 0 vs 2 few-shot; code context half/double | Greedy decoding; `enable_thinking=False` (generation prompt ends `<think></think>`); grammar on; style C; n_batch/n_ubatch; seed |

Not tested, with reasons:
- **Quant one level up.** Mellum Q6_K is 10.88 GB on disk, above the 10 GB VRAM gate before retrieval. Granite bf16 (7.32 GB): the T4 has no bf16 compute, so it would be slower than Q8_0 with near-zero quality gain over Q8_0 (estimate). Both are pruned, as §3 Part 2 allows when a card shows a variant is pointless.
- **Sampling.** Both vendors recommend sampling (below), but non-greedy decoding is out of scope: byte-identical output is a gate.

---

## Card 1: Mellum2.1-12B-A2.5B-Instruct

Pinned: tokenizer `JetBrains/Mellum2.1-12B-A2.5B-Instruct@f9626ec6`, GGUF `JetBrains/Mellum2.1-12B-A2.5B-Instruct-GGUF@a7b59537`, file `…-Q4_K_M.gguf` (8,071,294,048 bytes).

| Item | Finding | Source |
|---|---|---|
| Recommended decoding | Card quickstart uses temperature 0.6, top-p 0.95, top-k 20. `generation_config.json` sets no sampling values (only BOS 0, EOS 28). The card states that non-agentic benchmarks were run **with greedy decoding** (except AIME), so the vendor itself reports greedy results; no warning against greedy. | [card](https://huggingface.co/JetBrains/Mellum2.1-12B-A2.5B-Instruct/blob/f9626ec67e04619c0a7af7db7ee6c4aa576440a2/README.md), [generation_config](https://huggingface.co/JetBrains/Mellum2.1-12B-A2.5B-Instruct/blob/f9626ec67e04619c0a7af7db7ee6c4aa576440a2/generation_config.json) |
| Thinking mode | The Instruct variant "answers directly, without a chain of thought"; thinking is a separate model (Mellum2.1 Thinking). Nothing to switch off. Measured: 0/560 thinking markers per style, 0/20 start calls. | card; Stage F WA-1 |
| Chat template quirks | 3.5 KB Jinja template with system-role support (first message), tool-call blocks, and stripping of `</think>` content from history. Tool formatting is only emitted when tools are passed (we pass none). Embedded-vs-repo template comparison not yet done (open item). | `chat_template.jinja` at pinned revision |
| Quantization | Same publisher ships BF16, Q8_0 (12.9 GB), Q6_K (10.9 GB), Q4_K_M (8.07 GB, current), MXFP4_MOE (7.03 GB). No published perplexity/KL table per level was found. Also an `mtp-…-BF16.gguf` multi-token-prediction head (speculative decoding, out of scope). | [GGUF tree](https://huggingface.co/JetBrains/Mellum2.1-12B-A2.5B-Instruct-GGUF/tree/a7b59537ac5f9405d641b1dbef6ba3a6ba8c0ab1) |
| KV cache | GQA 32 Q / 4 KV heads, head dim 128, 28 layers; 21 of 28 layers use a 1,024-token sliding window, which llama.cpp caches at window size. KV memory is therefore small (estimate: well under 0.2 GB at our 4,608 context), so q8_0 KV saves little VRAM here. In llama.cpp a quantized **V** cache needs flash attention; without it the process aborts (upstream issue #28524). | `config.json`; [bodegaone guide](https://www.bodegaone.ai/blog/run-mellum-2-1-locally); [llama.cpp #28524](https://github.com/ggml-org/llama.cpp/issues/28524) |
| Flash attention on T4 | Head dim 128 is in llama.cpp's CUDA FA head-size list, and the mma-f16 kernel has a Turing (sm_75) configuration capped at 32-token Q tiles. Upstream reports head_dim 128 works on sm_75 with a possible speed-up left on the table. Whether the vendored commit has the same path is unverified. | [fattn-mma-f16.cuh](https://github.com/ggml-org/llama.cpp/blob/71cc0a444e7dd81c600c660a3a863158bc7e2ddf/ggml/src/ggml-cuda/fattn-mma-f16.cuh), [generate_cu_files.py](https://github.com/ggml-org/llama.cpp/blob/71cc0a444e7dd81c600c660a3a863158bc7e2ddf/ggml/src/ggml-cuda/template-instances/generate_cu_files.py), [issue #28761](https://github.com/ggml-org/llama.cpp/issues/28761) |
| Context | Native 131,072 tokens, no RoPE scaling configured. Our n_ctx is 4,608. No published degradation below native length. | `config.json`, card |
| Structured output | No published grammar/JSON issue found. Measured: 560/560 schema-valid per style with grammar; grammar-off subset 2/2. | Stage F WA-1 |
| Prompting guidance | Card gives no system-prompt, few-shot or injection guidance. Measured injection flips 29/80 (worse than Granite). | card; Stage F |
| Known T4/FP16 problems | None found for the `mellum` architecture. Measured on T4: no NaN/garbage, VRAM 8.86 GB, RAM 10.19 GB (close to the 12 GB gate). | Stage F WA-1 |

Measured baseline (Stage F, T4): exact quotes 83/192; injection flips 29/80; p95 F 7.66 s, C 6.05 s; load 25.8 s.

## Card 2: Granite4.2-3B

Pinned: tokenizer `ibm-granite/granite-4.2-3b@4e9c275e`, GGUF `ibm-granite/granite-4.2-3b-GGUF@c40945d7`, file `granite-4.2-3b-Q8_0.gguf` (3,892,651,552 bytes).

| Item | Finding | Source |
|---|---|---|
| Recommended decoding | Card: "Use temperature=1.0 and top_p=0.95 across **all tasks and serving backends**", marked "Required for all modes". `generation_config.json` sets `do_sample: true`, temperature 1.0, top-p 0.95. This is the strongest vendor statement against greedy among our finalists, but it gives no evidence of greedy failure. **Risk:** greedy is off-recipe for this model. Measured greedy results are clean (no loops, 560/560 schema, 20/20 start calls), so the risk shows up only as possible quality loss, which label-free signals cannot fully see. | [card](https://huggingface.co/ibm-granite/granite-4.2-3b/blob/4e9c275e232f10211ec88644d106a1f6a1b60e06/README.md), [generation_config](https://huggingface.co/ibm-granite/granite-4.2-3b/blob/4e9c275e232f10211ec88644d106a1f6a1b60e06/generation_config.json) |
| Thinking mode | Reasoning model; **thinking is on by default**. `enable_thinking=False` makes the generation prompt end with `<\|im_start\|>assistant\n<think></think>`, which skips reasoning. Low-effort mode also exists. Our registry passes `enable_thinking: false`. Measured: 0 thinking markers in 560 calls per style and 20 start calls. | card "Thinking Modes" |
| Chat template quirks | 9 KB template handling `enable_thinking`, `reasoning_effort`/low effort, and stripping prior-turn thinking (`truncate_history_thinking`). The empty `<think></think>` is part of the prompt, not the output, so it doesn't leak into our JSON. Embedded-vs-repo template comparison not yet done (open item). | `chat_template.jinja` at pinned revision; card |
| Quantization | Same publisher ships Q2_K to Q8_0 and bf16 (Q6_K 3.01 GB, Q5_K_M 2.61 GB, Q4_K_M 2.24 GB). No published perplexity/KL table found. One level down from Q8_0 is Q6_K. | [GGUF tree](https://huggingface.co/ibm-granite/granite-4.2-3b-GGUF/tree/c40945d71cd90f249a56985e8155551a9188dc30) |
| KV cache | Dense, 40 layers, 8 KV heads, head dim 64 (2560/40). Estimate: f16 KV at 4,608 tokens ≈ 0.38 GB; q8_0 would save ≈ 0.18 GB. Quantized V needs flash attention (as above). | `config.json`, card |
| Flash attention on T4 | Head dim 64 is supported by llama.cpp's CUDA FA kernels (vec and tile lists include 64). Unverified for the vendored commit. | generate_cu_files.py (above) |
| Context | Native 128K (131,072), extendable to 512K; RoPE θ = 10,000,000. | card, `config.json` |
| Structured output | Card lists "structured output" among RL training environments. No published grammar issue found. Measured: 560/560 schema-valid per style. | card; Stage F WB-3 |
| Prompting guidance | Card suggests few-shot examples for non-English use only. No injection guidance. Measured injection flips 24/80 (best of the finalists). | card |
| Known T4/FP16 problems | None found. Measured on T4: VRAM 4.69 GB, RAM 6.02 GB. | Stage F WB-3 |

Measured baseline (Stage F, T4): exact quotes 110/192; injection flips 24/80; p95 F 10.44 s (fails), C 5.59 s; load 13.3 s.

## Open items
- Compare each GGUF's embedded chat template with the repo template at the pinned revision (CPU only, before any GPU run).
- Confirm on the vendored llama.cpp that `flash_attn=True` and `type_k/type_v=q8_0` load on the T4 for both architectures (first GPU run of Part 2).
