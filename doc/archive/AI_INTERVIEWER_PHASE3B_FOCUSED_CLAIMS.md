# Phase 3b focused sentence checks

Samyak approved this experiment on 2026-12-25. On the first held-out Granite run, the interviewer accepted 74 of 150 right answers and credited 95 of 300 wrong answers. It contradicted 13 right answers and 49 wrong answers. The question is whether giving the model a smaller, more relevant view of the code reduces false credit while retaining correct answers. [Held-out results](AI_INTERVIEWER_HELDOUT_RESULTS.md)

## Baseline and alternatives

| Variant | Code shown per sentence | Instruction |
|---|---|---|
| `whole` | Full evidence excerpt within the existing prompt budget | Existing confirmation question |
| `focus` | Numbered windows around the lines with the most shared code terms | Existing confirmation question plus a description of the line numbers and gap marker |
| `focus_strict` | The same code as `focus` | Yes requires the same behaviour. A related but different behaviour is no. Partial confirmation is cannot_tell. |

The focused variants count unique shared terms with `schemas.code_terms`. They visit positive matches by decreasing overlap, breaking ties in source order. Each match contributes up to six lines on either side. Overlaps merge, and the last window takes the closest available lines if the 60-line budget would cut it. Source line numbers start at the excerpt's original offset. Interior gaps use `…`. With zero matches, selection starts at the first line and keeps up to 60. The existing sentence selector still chooses at most three sentences from the full evidence.

All variants use the shared escaping and the 2,048-token prompt cap. The focused prompts fit the same excerpt against both instruction lengths to isolate the wording change. Character and token clipping can still drop later lines when selected evidence is long. The test for an oversized sentence exposed that the old cap could be exceeded by the question and sentence alone. Such a sentence is now skipped in every variant.

## Comparison and decision

The private, Internet Off notebook uses the earlier held-out notebook's adapter snapshot and pinned inputs, with the Phase 3b claim code and runner overlaid. The runner loads `granite4.2-3b--c` once and runs all variants through the hybrid worker and `accept()` on the same 450 answers. Execution order rotates across cases and each output keeps the original case order. The timing summary gives per-variant max and nearest-rank p95 seconds, plus shared load time and sampled GPU and worker memory peaks. Only the scorer reads the answer key.

Compare right answers accepted, wrong answers credited, and contradictions within each label group. For each focused variant, pair verdicts against the new `whole` run by case ID. Count switches into and out of `supported` within each label group and report a two-sided exact sign-test p-value. Gaining support helps on right answers and hurts on wrong answers. The two wrong options from each question can be correlated, so treat answer-level p-values as exploratory and inspect whether the gains recur across questions. Check discordant cases for missing context, partial confirmation, and false contradictions. SWE-QA's answer key identifies the expected option, and the excerpt may leave that option unresolved.

Prefer a focused variant only if it meaningfully cuts wrong-answer credit while preserving right-answer acceptance and avoiding an increase in false contradictions. The T4 run must meet p95 ≤ 10 s, max < 20 s, GPU memory ≤ 10 GB, and RAM ≤ 12 GB. Schema validity, repeatability including restart, and absence of thinking output also remain release gates. If both variants qualify and strict wording offers little extra benefit, prefer `focus`. If the result is mixed or the changed verdicts mainly reflect lost context, keep `whole`. Samyak decides after reviewing the results.

Score the downloaded outputs with:

```bash
variants_dir=/path/to/downloaded/results/variants
python3 -I tests/heldout/score.py "$variants_dir"/adapter-{whole,focus,focus_strict}.jsonl
```

## Local verification

- `python3 -m unittest discover` passed all 169 tests. The new claim tests cover source offsets, selection, merging, the line budget, fallback, determinism, per-sentence evidence, instructions and the prompt cap.
- All seven Campus Eats integration cases passed through both connections and both replays. The first launch passed an existing empty directory and exited before running any cases. The retry gave the runner a fresh path to create. [Integration run](../../runs/phase3b/campus-eats-20261225T151022301716272)
- The notebook cells compiled, the pinned inputs matched the earlier run, and the embedded case data matched byte for byte. A local stubbed-model smoke test loaded once, wrote 450 rows per variant, and exercised the timing summary and comparison table. The legacy scorer reproduced the published baseline counts.
- T4 accuracy, resource use and release gates await the Kaggle run. The runtime setting is `whole`.

## T4 result (added by Claude Code, 2026-12-25)
Run `samyakjain092006/ai-interviewer-heldout-variants` v1 (private T4, one model load). 450 held-out SWE-QA answers, ground truth from the dataset key. Outputs: `runs/heldout-variants/out/`.

| Variant | Right accepted | Wrong credited | Gap (right − wrong) | Wrong contradicted | p95 / max turn |
|---|---:|---:|---:|---:|---|
| whole (default) | 74/150 (49%) | 95/300 (32%) | 17 pts | 49 | 2.63 / 3.16 s |
| focus | 59/150 (39%) | 70/300 (23%) | 16 pts | 31 | 2.34 / 2.75 s |
| focus_strict | 78/150 (52%) | 82/300 (27%) | 25 pts | 18 | 2.33 / 2.70 s |

Paired against whole: focus lost support on right answers 17 vs gained 2 (p = 0.0007) and on wrong answers 33 vs 8 (p = 0.0001). It is more cautious overall, not more discriminating. focus_strict changed right answers 11 gained / 7 lost (p = 0.48) and wrong answers 17 gained / 30 lost (p = 0.079). Model load 34.5 s, VRAM 4.09 GB, worker RSS 1.03 GB.

Supported: focus_strict has the best gap and is slightly faster, but its improvement on wrong answers is not statistically significant at this sample size, and it explicitly contradicts fewer wrong answers (18 vs 49). The default stays `whole` until Samyak decides; switching would need a repeatability check of focus_strict.
