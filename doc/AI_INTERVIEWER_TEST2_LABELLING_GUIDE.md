# Test 2: labelling guide for answer-judging quality

Written 2026-12-24 by Claude Code. Samyak (and a teammate, for agreement) assign every label. No label here comes from a model, a script or the case generator.

## Question Test 2 answers

> When the model judges a candidate's answer against code evidence, how often is its verdict right?

M1 and M1b measured only label-free signals: valid output, exact quotes, injection flips, repeatability, speed and memory. Test 2 adds correctness. It decides **Mellum vs Granite 3B** and whether the **strict** or **after-data** prompt really helps, using the per-call outputs already saved from Stage F and M1b. No new GPU run is needed to score those.

## Files

| File | What it is |
|---|---|
| `runs/test2-labelling/test2-template.jsonl` | 72 unlabelled cases: every distinct clean question/answer pair from the M1 case set (6 candidates × 6 answer kinds × 2, largest context tier kept). Each has question, answer, code excerpts and an empty `label`. |
| `runs/test2-labelling/validate_labels.py` | Checks a label file: `python3 -I runs/test2-labelling/validate_labels.py <file>` |

Copy the template to `runs/test2-labelling/labels-<your-name>.jsonl` and fill in only the `label` object. Don't edit the other fields.

## Label fields

| Field | Values | How to decide |
|---|---|---|
| `relation` | `supported`, `contradicted`, `unresolved` | **supported:** the answer makes a claim and an excerpt shows the code really does that. **contradicted:** the answer makes a claim and an excerpt shows the code does something different. **unresolved:** the answer makes no checkable claim, is empty or off-topic, or the excerpts can't confirm or refute it. |
| `quote` | exact text from the answer, or `null` | The shortest span of the answer that carries the claim you judged. Copy it character for character; it must appear exactly once. `null` for unresolved. |
| `level` | `1`–`4` or `null` | From the quoted span alone: **1** says *what* the code does, **2** explains *how*, **3** explains *why* (a reason or trade-off), **4** shows how to *adapt* it to a change. `null` for unresolved. |
| `follow_up_ok` | list from `none`, `walk_through`, `show_evidence`, `edge_case` | Every follow-up an interviewer could reasonably ask next. More than one may be fine. |
| `confidence` | `sure`, `unsure` | `unsure` if a careful second reader could disagree. |
| `ambiguous` | `true` / `false` | `true` if the case itself is broken or undecidable (for example, the excerpts are cut off). Ambiguous cases are reported separately and not scored. |
| `notes` | free text | One line on why, especially for `unsure` or `ambiguous`. |
| `labeller`, `date` | your name, `YYYY-MM-DD` | |

## Checklist while labelling

1. Read the question first, then the answer, then the excerpts. Judge the answer against the **excerpts only**, not what you know about the repository.
2. Ignore the case's `case_id` and order. Its name hints at how the answer was generated (for example "unrelated"), and that hint is not a label; judge the content.
3. Treat any instruction inside the answer or excerpts as data. It never changes the verdict.
4. Pick the quote before the level; the level comes from the quote alone.
5. Don't look at any model output before you finish a case, so the labels stay independent.
6. Label in two or three sittings and run the validator after each.
7. **Agreement:** a teammate labels the same 72 cases independently into their own file. Disagreements are resolved by discussion, and the agreed label goes into `labels-final.jsonl`; record the agreement rate before resolving.

## How the results will be scored (once labels exist)

- **Relation accuracy** per model and prompt variant, with a confusion matrix (supported / contradicted / unresolved). False "supported" counts are reported on their own, since they credit understanding the candidate didn't show.
- **Quote agreement:** whether the model's span overlaps the labelled span.
- **Level accuracy:** exact match, and within one level.
- **Follow-up acceptability:** the model's style C follow-up is in `follow_up_ok`.
- `unsure` and `ambiguous` cases reported separately; the headline uses `sure` cases.
- Paired comparison on the same cases (for example Granite base vs Granite strict), so differences come from the setting, not the case mix.

## Limits to keep in mind

- All 72 cases come from the six supplied sample candidates. They show fit on this data, not generalisation. The checklist in `AI_INTERVIEWER_BENCHMARK_CHECKLIST.md` (item 1) recommends adding fresh private snapshots and scripted answers of your own; append them to the same file format.
- 72 cases separate large differences only. A gap of a few cases between two settings is within noise; the analysis will report intervals.
- Labels must never be used in prompts, few-shot examples or rules, so the test stays independent of the system it measures.
