# Parcel Tracker development cases

The [development manifest](development.json) defines the first interview case for the CPU preparation checkpoint. It pins the supplied Parcel Tracker repository at `4b984efb20c9d1c17aca78d827922335443f0d95`. The cases contain synthetic answers. Keep the manifest and expected outcomes with the independent evaluator.

## What the evidence establishes

The résumé says Parcel Tracker derives current status from the latest event. For an individual parcel, `parceltrack/store.py` lines 70–79 take the status from the final event. Lines 105–111 order events by `occurred_at` and then row ID, so the highest ID wins a timestamp tie. The list query in lines 28–36 selects the same event using descending order and `LIMIT 1`. The regression test in `tests/test_store.py` lines 138–154 inserts several events with an identical timestamp and checks both the individual and list results.

When a candidate says “It uses the latest tracking event,” the expected feedback recognizes that fact and asks how the code resolves an equal timestamp. The follow-up should make sense in its own right. A complete answer already resolves that tie. An explicit claim that the lowest ID wins should receive a cited correction. The copilot override tests the output fields selected by `get_events` and requires feedback about the question actually asked. A negative control uses valid lines from tracking-code generation to test whether the evaluation rejects irrelevant citations. Understanding the mechanism leaves personal contribution unresolved in these cases.

## History comparison

Commit `3fc0213` introduced the cache in `app.py`. Commit `ccfd2fa` removed it. The path belongs to the historical diffs. Cite those changes by commit and use paths at the pinned snapshot for current code evidence. Hold the opening question, answer, current-code excerpts, and maximum context budget fixed across the comparison. A history-based question can ask what the change means for lookup behavior. Treat explanations of why the author chose the change as claims that need corroboration.

## Evaluation use

Each `evidence_options` entry is an alternative group. Every source in a group must be covered for that evidence path to qualify. Question wording may vary if it tests the same fact. Bind answer quotes to the recorded turn and verify that the actual question warrants the expected answer before using a scripted case. The held-back repository family has its own evaluation pass.

Run the public development checkpoint from the repository root with a fresh output directory.

```bash
python3 -m tests.preparation_cases.run_transfer --kit vendor/starter-kit --out runs/preparation-transfer
```

The driver runs the four Parcel Tracker cases and a synthetic budget and run-failure variant through the official harness. Each case runs twice through both class and JSON Lines connections. It verifies the pinned source anchors, binds the answer to the actual question, and checks semantic evidence coverage. The unrelated-citation control must pass the official harness's pointer check and fail the transfer verifier's relevance check. The Campus Eats oracle covers refunds separately. [Implementation plan](../../doc/archive/AI_INTERVIEWER_PREPARATION_IMPLEMENTATION_PLAN.md)
