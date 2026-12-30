# Judging accuracy, iteration 1

Samyak approved the local build on 2026-12-25. Claude Code owns review and the Kaggle runs. The experiment asks how much correct-answer acceptance we can retain while crediting at most 20% of wrong answers on practice data.

## Baseline and comparisons

The deployed ClaimWorker checks up to three sentences. A single contradicted sentence vetoes support, and one supported sentence suffices otherwise. On the final SWE-QA set, the grammar-constrained Granite 4.2 3B baseline accepted 74/150 right answers and credited 95/300 wrong answers. The focused strict prompt accepted 78/150 and credited 82/300. These historical results motivate a screen. The paired comparisons for this iteration use the new practice cases. [Held-out results](AI_INTERVIEWER_HELDOUT_RESULTS.md) · [Focused claim results](AI_INTERVIEWER_PHASE3B_FOCUSED_CLAIMS.md)

| Question | Baseline | Alternative | Evidence for choosing |
|---|---|---|---|
| Can confidence cut false credit? | Whole prompt, first-token argmax on the three verdict buckets, top three sentences, contradiction veto | Separate yes and no thresholds | Higher right acceptance minus wrong credit under the 20% cap. The first-token reference approximates the existing grammar-based judge. The raw probability space and capped probe prompts differ. |
| Do focused evidence and examples help? | Whole excerpt, examples off | Focused strict evidence, examples on or off | Compare the four arms for each model and case. Both example conditions within a prompt variant use the same evidence clipping budget. |
| How many sentences should agree? | One yes among the top three, with a no veto | Top one, three or five, strict majority or overlap-weighted majority | Prefer configurations with higher constrained gap. In a tie prefer fewer wrong credits, then fewer calls. |
| Do other models justify higher inference cost? | `granite4.2-3b--c` | Seven eligible models with the same four prompt arms | Compare constrained gap, then verify turn latency, RAM, VRAM, schema validity, repeatability and thinking-output gates before any runtime change. |
| Does missing evidence explain right-answer rejection? | Dataset answer key for all 450 final answers | Acceptance on externally labelled provable right answers | Report acceptance and label coverage alongside the full numbers. This diagnostic uses the frozen final evaluation and stays outside tuning. |

## Data and measurement

The practice split uses the pinned SWE-QA source and held-out filters with seed 20261227. It selects 150 of 8,075 eligible source rows from 12 repositories, with one correct and two wrong options each. The 150 held-out question rows and all 20 Test 2b question rows are excluded. Local verification found zero overlap by both source-row index and exact repository, question and excerpt. The probe strips labels before rendering any candidate data.

The three examples use `d003-D` (yes), `d012-C` (no) and `d004-A` (cannot_tell). They use short code fragments with paraphrased claims and reasons, about 165 tokens by the local rough counter. The full probe covers 450 answers, and the tuner omits all nine answers from the three example questions for every arm. The tuning denominators are 147 right and 294 wrong. Some SWE-QA correct options still make claims the excerpt cannot establish.

The probe ranks up to five sentences by shared code terms and breaks ties by sentence order. There are 2,636 planned calls per model before prompt skips, across the four arms. Each model loads once. Prompts use the pinned chat template and a fixed JSON assistant prefix. The backend resets before evaluating the combined prompt and reads the last logit row through the pinned C binding. It sums full-vocabulary softmax mass for the distinct canonical first tokens of `yes`, `no` and `cannot`, including plain and space-prefixed forms. A split word contributes its first piece. Other tokens retain their mass, so the three reported values can sum to less than one. These values are first-token scores and do not measure the probability of the full JSON verdict. No sampling or text generation is involved. [llama-cpp-python 0.3.37 source](https://github.com/abetlen/llama-cpp-python/blob/v0.3.37/llama_cpp/llama.py) · [Pinned logit API](https://github.com/abetlen/llama-cpp-python/blob/v0.3.37/llama_cpp/llama_cpp.py)

The tuner sweeps both thresholds from 0.3 to 0.9 in steps of 0.1, with any yes, strict majority and strict overlap-weighted majority over the top 1, 3 or 5 sentences. A no at or above the no threshold always yields contradiction among the selected sentences. Sentence overlap supplies the weight for weighted majority and abstentions contribute to the denominator. It prints the Pareto frontier with exact counts, and picks the highest acceptance gap among points with wrong credit at or below 20%. Ties then use fewer wrong credits, smaller k, no examples and the whole prompt before deterministic configuration ordering.

## Screen inputs

Each notebook attaches code-10 v1, the fixed runtime fetch v1 and the model group fetch v1. The pinned setup verifies inputs and the new overlay verifies every embedded file against its SHA-256 manifest. The requested accelerator is one T4, with Internet Off and private visibility. Estimates use 2,636 calls per model, about 0.4–2.3 seconds per call depending on model, plus setup, artifact verification and model loading. They are planning estimates from the prior workloads.

| Group | Screen models | Estimated GPU min |
|---|---|---:|
| WB-3 | granite4.2-3b--c | 25–45 |
| WA-3 | seed-coder-8b | 30–60 |
| WA-1 | qwen3.5-9b, mellum2.1-12b-a2.5b | 55–110 |
| WB-2 | glm4-9b-0414 | 30–60 |
| WB-1 | ministral3-14b, granite4.2-8b | 65–125 |
| WB-5 | olmo3-7b | 30–60 |

Stage S loaded all nine candidates inside the VRAM budget. Qwen 3.5 9B and Ministral 3 14B had two long start-call timeouts, with no thinking markers in the completed record calls. Their no-thinking gate had incomplete evidence from the start calls. GLM 4 9B and Granite 4.2 8B failed only the longer workload's p95 gate. All four remain in the shorter, next-token screen. Gemma 4 12B is omitted because its registry pin records an empty thought block with thinking disabled. Its Stage S compact record calls had no measured thinking markers and both start calls timed out. [Stage S run log](../AI_INTERVIEWER_M1_RUN_LOG.md)

## Local verification and decision status

- The unit suite passed 175 tests. The seven Campus Eats cases passed both connections and both replays with equal replies.
- The 20-case Granite FakeBackend smoke collected 96 calls across all four arms and ran the tuner on all 20 cases. A full-dev two-model smoke recorded 2,636 calls per model and tuned on 441 cases. These synthetic scores verify the pipeline.
- The first notebook fixture run found that the pinned code archive lacked `schemas.code_terms`. Adding the current schema file to the verified overlay fixed the import. The six offline fixture runs then used the pinned code archive, exercised the notebook cells through ZIP export and verified 96 FakeBackend calls per model.
- The original scorer reproduced the published held-out counts. Synthetic labels verified the provability report in single-file and paired modes. The final provability labels belong to the separate review.
- GPU quality and resource measurements are pending. Pick from dev first, freeze the configuration, then evaluate on the final set. A deployable change also needs per-turn p95 ≤10 s, max <20 s, peak VRAM ≤10 GB, RAM ≤12 GB, fully valid output, byte-identical repeats including restart and no thinking output.

Run after downloading probe output:

```bash
python3 -m tests.acc.tune /path/to/probability-files/*.jsonl
python3 -I tests/heldout/score.py --provable runs/heldout/provable.jsonl /path/to/adapter.jsonl
```
