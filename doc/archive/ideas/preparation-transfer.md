# Prove Preparation in a Short Interview

## Problem

How might we help a technical interviewer use ten questions to learn what a candidate understands and contributed when the starting point is an unfamiliar repository?

## Direction

Make a short interview outside Campus Eats the first success test for repository preparation. Use the CPU pipeline to take one résumé claim through matching, evidence retrieval, an opening question, a candidate answer, and a cited follow-up. Start on Parcel Tracker and evaluate on a separately labeled repository family held back from tuning. The existing Campus Eats tests are regressions for one behavior and one completed turn per case. [Campus Eats verifier](../../../tests/campus_eats/README.md)

| Approach | Value | Risk |
|---|---|---|
| Broad preparation first | Exercises the official inputs and language coverage early. | A high recall score can coexist with weak questions. |
| Short interview first | Shows whether evidence changes what the interviewer can ask and assess. | A narrow demo can overfit. A second family and fixed evaluation criteria make that failure visible. |
| Model pilot first | Tests the feasibility of interpreting evidence from a free-form answer. | Adds GPU work and can make retrieval and grading failures hard to distinguish. |

## Assumptions to validate

- [ ] The same question and feedback pipeline works outside its development repository. Run it unchanged on a held-out family through the official harness.
- [ ] Selected diffs improve some follow-ups. Compare current code alone with current code plus one relevant diff using the same initial exchange and context cap. Record when the extra history leaves the question unchanged.
- [ ] Simple retrieval supplies enough of the required evidence for the checkpoint. Score the actual excerpts against independently labeled source spans, and inspect misses before investing in parsers.

## First milestone

Use file search and overlapping line windows, bounded Git inspection, and a narrow CPU question and feedback path. Complete a held-out interview with an answer-dependent follow-up and cited feedback. Judge whether the follow-up is relevant, answerable, and useful to the interviewer. A controlled grader tests the workflow and question selection. Measure general grading separately with the actual local model.

## Later work

Use the checkpoint's evidence misses to prioritize Java and Python parser comparisons before expanding the multilingual benchmark. Consider a dependency graph after repeated cross-file misses. Schedule Colab when the project needs the first real local-model benchmark on a verified T4. [Preparation design](../AI_INTERVIEWER_PREPARATION_DESIGN.md)
