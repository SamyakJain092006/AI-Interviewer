# Judging accuracy, iteration 2

Samyak approved this iteration on 2026-12-26. Claude Code owns the Kaggle runs and reviews the local work. The build deadline is 2026-12-28.

## Evidence from iteration 1

On SWE-QA practice, the original metric counted every answer marked correct by the dataset as a positive. Under the 20% wrong-credit cap, GLM 4 9B led with a 29.3 percentage-point gap. Granite 4.2 3B followed at 28.6 points. Their per-call p95 times were 1.46 s and 0.81 s, with peaks of 6,070 and 4,182 MiB of VRAM respectively. Both used 2,636 probability calls. The GLM gain was small relative to the added inference time. The measurements motivated the two-model round-2 comparison. [Round-1 setup](archive/AI_INTERVIEWER_ACCURACY_ITER1.md) · [Saved probes](../runs/acc1/kaggle)

The provability review found that two blinded labellers agreed that the shown code established 38 of 150 practice right answers, with kappa 0.88. Two of the 38 came from worked-example question families. After omitting all three example families, the new SWE-QA objective uses 36 provable right answers and 294 wrong answers. Both prompt arms use the same exclusions. On CoSQA practice, the 300 true and 300 false labels come from human annotations of query–code pairs. The claim converter turns those queries into candidate answers. With the existing code-term overlap rule, 60 true and 69 false claims have no eligible sentence and therefore receive no credit. The resulting ceiling on true-claim acceptance for this practice set is 240/300.

### Round-1 probes scored with the iteration-2 SWE-QA objective

The table uses the full research grid through five sentences. All feasible winners used `any_yes`.

| Model | Prompt | Examples | k | Yes ≥ | No ≥ | Margin | Provable right accepted | Wrong credited | Gap (pp) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen 3.5 9B | whole | off | 5 | .9 | .5 | off | 29/36 | 27/294 | +71.37 |
| Ministral 3 14B | focus_strict | on | 5 | .3 | .9 | .1 | 28/36 | 36/294 | +65.53 |
| GLM 4 9B | focus_strict | on | 3 | .6 | .9 | .3 | 30/36 | 54/294 | +64.97 |
| Granite 4.2 8B | focus_strict | off | 3 | .4 | .4 | .3 | 30/36 | 56/294 | +64.29 |
| Granite 4.2 3B | focus_strict | off | 5 | .7 | .4 | off | 28/36 | 53/294 | +59.75 |
| Seed-Coder 8B | whole | off | 3 | .8 | .8 | off | 24/36 | 48/294 | +50.34 |
| Olmo 3 7B | whole | off | 3 | .4 | .3 | off | 18/36 | 48/294 | +33.67 |
| Mellum 2.1 12B A2.5B | — | — | — | — | — | — | — | — | Infeasible |

The ordering changed under the narrower positive set and expanded margin grid. Qwen's SWE-QA lead comes from fewer wrong credits on this practice sample. With 36 positive answers, one changed acceptance moves the gap by about 2.8 points. The two approved finalists are Granite 3B and GLM 4 9B. Both still need CoSQA practice results and the runtime gates. [Counts, settings and trade-off curves](../runs/acc2/sweqa-practice.json)

## Decision plan

| Question | Baseline | Alternative | Evidence for the decision |
|---|---|---|---|
| Which positives should drive tuning? | All SWE-QA answer-key positives | SWE-QA provable positives plus human-labelled CoSQA claims | Maximize the mean of two per-set gaps with a 20% credit cap on each set. Report both gaps and counts so one set cannot hide poor transfer to the other. |
| Does a minimum yes–no difference help? | Single-token argmax reference and the separate thresholds from iteration 1 | Apply `p_yes - p_no >= margin` to the yes vote after the no veto | Compare the same saved calls and show the best gap at credit caps from 0% through 100% in five-point steps. Sweep thresholds .3 through .9 and margins 0 through .4 in steps of .1. Margin off is encoded as -1 and retains the round-1 threshold rule. At margin zero, yes must still be at least as likely as no. |
| Which rules fit the turn budget? | Any yes with a no veto over up to three sentences | Strict majority or strict overlap-weighted majority over 1, 3 or 5 ranked sentences | Keep the full grid for research and use the best rule within the three-sentence runtime cap for selection. Abstentions count toward the majority denominator. Break ties by lower combined false credit, fewer sentences, examples off, whole evidence and stable configuration ordering. |
| Which finalist should ship? | Granite 4.2 3B | GLM 4 9B | Compare each finalist's runtime-eligible settings on the same practice sets. A higher feasible practice gap supports GLM if it passes the same runtime gates. Prefer Granite when performance is tied because it used less time and memory in round 1. |

The runtime uses `choice_probs` over the worker pipe. A valid distribution yields yes, no or cannot_tell through the same rule the tuner and final scorer use. A missing probability result falls back to the whole, grammar-constrained check for that sentence. A no vote vetoes support. The judge preserves the 2,048-token prompt cap including the verdict prefix, the three-sentence cap and code-term quote grounding. Supported model judgments remain provisional until the linked follow-up rule confirms them. `CLAIM_CONFIG` holds the placeholder model and settings together pending round-2 measurements.

Both probe notebooks load one model, then produce separate CoSQA practice, CoSQA test and SWE-QA held-out directories. The notebook overlay includes model inputs and hashes, with answer keys and provability labels kept local. The tuner guards probe paths before opening them and validates exact practice IDs. The final evaluator checks the freeze flag before opening any test files and creates its Markdown report exclusively. It compares the frozen probability replay against the saved old whole/greedy judge on SWE-QA. Saved whole/greedy CoSQA test outputs are unavailable.

## Claude Code handoff

1. Run the two private, Internet Off notebook folders in [runs/acc2/kaggle](../runs/acc2/kaggle) with `--accelerator NvidiaTeslaT4`. Both are pinned to code-10 v1, runtime-fixed v1 and their own fetch-group v1. Estimated GPU minutes are 75–135 for WB-3 and 90–180 for WB-2. Verify `phase-exit.json`, the per-split probe summary and the zero-network-attempt audit before scoring.
2. Run the joint tuner with the WB-2 and WB-3 round-1 SWE-QA practice probes and their round-2 CoSQA practice probes. The four arguments must correspond to the same two models.

   ```bash
   python3 -m tests.acc.tune2 "$SWE_GRANITE" "$SWE_GLM" \
     --cosqa "$GRANITE_PROBE/cosqa-practice/granite4.2-3b--c.jsonl" \
             "$GLM_PROBE/cosqa-practice/glm4-9b-0414.jsonl" \
     --json runs/acc2/joint-practice.json
   ```

3. Use the `runtime_best` rows and the practice evidence to select a configuration. Check the runtime on a T4 with a p95 of at most 10 s per turn, max below 20 s, VRAM at most 10 GB, RAM at most 12 GB, fully schema-valid replies, byte-identical repeats across restart and no thinking output. If neither finalist meets both practice caps and the runtime gates, record the failed condition before considering a separate experiment.
4. Record the selected settings and the basis for the decision. Set the model and thresholds in `CLAIM_CONFIG` and set `frozen=True` in that same edit. Run the final evaluator once with the chosen model's downloaded `probe` directory.

   ```bash
   python3 -m tests.acc.final_eval "$FROZEN_MODEL_PROBE"
   ```

   The output is `runs/acc2/final-eval.md`. It reports counts and 95% Wilson intervals on both test sets. SWE-QA has clustered wrong options, so its per-answer intervals are descriptive. The probability replay measures the judge on saved inputs before hybrid rules and follow-up confirmation. Use the frozen test scores to report generalization.

## Local verification

- Both generated notebooks passed the pinned-archive FakeBackend smoke through ZIP export. Each checked 20 cases per split, with 268 calls and zero blocked network attempts per model. [Smoke evidence](../runs/acc2/notebook-smoke.log)
- Both integration runs passed all seven Campus Eats cases on both connections and both replays, with equal replies. [Run 1](../runs/acc2/integration.v1rf2F/check.log) · [Run 2](../runs/acc2/integration.oEXtQx/check.log)
- All 195 unit tests passed. The suite checks the probability math, abstention, fallback, FakeBackend pipe determinism across restarts, practice path guards, per-set caps and the freeze guard. [Unit log](../runs/acc2/unittest-post-review.log)
- A synthetic end-to-end final evaluation exercised both tables and confirmed that a second invocation preserves the existing report.
- Round-2 real model results, runtime gates and final evaluation remain pending. Local work used zero GPU hours.

## Freeze and final evaluation (2026-12-26, Claude Code)

Round-2 joint practice tune (SWE-QA practice provable 36 / wrong 294 + CoSQA practice 300/300; 20% false-credit cap; runtime k ≤ 3; `tests/acc/tune2.py`):

| Model | Setting | SWE right (provable) accepted | SWE wrong credited | CoSQA true accepted | CoSQA false credited | Gap | k=3 turn p95 / max (round-1 SWE probe) |
|---|---|---:|---:|---:|---:|---:|---:|
| GLM4-9B-0414 | whole, no examples, any_yes, yes≥.8, no≥.9, margin off | 27/36 | 32/294 | 26.0% | 18.7% | **+35.72** | 2.98 s / 3.91 s |
| Qwen3.5-9B | (see above) | 24/36 | 16/294 | 25.0% | 19.7% | +33.28 | 2.58 s / 3.30 s |
| Granite4.2-3B | focus_strict, no examples, any_yes, yes≥.9, no≥.4 | 23/36 | 36/294 | 30.0% | 19.3% | +31.16 | 1.64 s / 2.23 s |

Decision rule fixed before round 2: highest joint gap at the 20% cap among runtime-eligible settings. GLM4-9B wins; the margin over Qwen (≈2.4 points, about one provable answer) is inside noise, and Qwen credits half as many SWE-QA wrong answers. Recorded as the close alternative, not chosen, to avoid changing the rule after seeing results.

`CLAIM_CONFIG` frozen in `ai_interviewer/llm/claim.py` (backup `runs/acc2/claim.py.pre-freeze`). `tests/acc/final_eval.py` run once → `runs/acc2/final-eval.md`:

- SWE-QA held-out: right accepted 31/150 (21%), provable right accepted 16/30 (53% [36–70]), wrong credited 24/300 (8% [5–12]). Old default (Granite 3B whole greedy): 74/150, 27/30, 95/300.
- CoSQA test: true accepted 105/313 (34% [29–39]), false credited 42/291 (14% [11–19]), accuracy 354/604 (59% [55–62]).

What it supports: wrong-answer credit fell from 32% to 8% on fresh SWE-QA questions; CoSQA shows a real but modest separation (34% vs 14%). What it costs: provable right answers accepted fell from 90% to 53%, below the 75% seen on practice, so the judge is now conservative and many right answers stay unresolved for a follow-up question. Scores replay saved probabilities; the runtime T4 check is separate.
