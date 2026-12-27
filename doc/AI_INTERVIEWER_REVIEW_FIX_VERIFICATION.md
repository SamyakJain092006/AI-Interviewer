# AI Interviewer review fix verification

The review targeted `bf9f236796a4d2ec2a83d4462dd8c8df8c9c045e`. At the start of this task, the local branch and its recorded `origin/main` both pointed to that commit and the checkout was clean. The original repository's Git metadata was available via `.git-metadata`. The managed worktree tool could not discover the repository through `.git`, so verification used detached worktrees in a temporary clone of the available metadata. The working checkout contains the fixes. Verification snapshots were committed only inside that clone.

Samyak specified the seven acceptance cases, CPU-only development on Parcel Tracker, fresh-context review, and evaluator control of Jotter. The Jotter manifest stayed sealed. These engineering notes record the tests and decisions for Samyak's own submission writing.

## Decisions and evidence

| Question | Baseline and alternative | What the paired checks establish |
|---|---|---|
| What contributes to JD priority? | The baseline inherited priority across some headings. The shared preparation and ranking parser classifies explicit requirement sections. | On identical inputs, must-have outranks nice-to-have, wrapped text stays together, and Benefits does not affect score or the report's requirements. Unknown headings cannot add priority merely by following a classified section. |
| When does the adapter stop? | The baseline generated feedback and suggestions separately. The adapter now surfaces an outstanding feedback follow-up via `suggest()`, with the actual question still determining assessment. | The same incomplete refund answer continues into the offered question, a supported answer resolves it, and a copilot replacement retains its own evidence. Turn ten still ends the interview. The suite measures scheduling of the reviewed probes. |
| Which turns determine demonstrated understanding? | The baseline used the most recent turn for a criterion. The report now uses the most recent decisive evidence and retains the earlier support and later conflicting citation when they disagree. | A blank or irrelevant repeat preserves level 2 and its exact citation. A later contradiction is cited in live notes and visible in the report. |
| How do we interpret unstructured résumés? | The baseline opened a project on most non-bullet lines. The matcher now uses project and section boundaries, keeping descriptive prose attached to its surrounding entry. | Three synthetic variants preserve exact claims and project names. The 12 public matches remain stable in both descriptor orders. Plain-text layouts can still be ambiguous without delimiters. |
| What happens when a patch cannot fit? | The baseline skipped oversized blobs silently and could lose the entire patch on a combined output cap. The reader reports path-specific omissions and retains complete readable patches within the cap. | A small patch survives both the blob and combined-output budget cases, with the unavailable path and reason disclosed. A claim depending on missing source remains unresolved. |
| What decided ranking? | The score combines normalized must-have levels and ownership, with coverage and nice-to-have levels breaking ties. The baseline explanation gave the coverage count alone. | The tested ordering remains stable. The explanation now shows how level 4 differs from level 2 at equal coverage, and how Inconclusive contributes 1/2 compared with 0 for Not Author. |
| Does preparation work through the official entry points? | The baseline relied on a Campus Eats-only probe and separate matching code. The adapter now consumes the matched, bounded preparation with a reviewed ordered-event probe. | Parcel Tracker exercises normalized matching, committed line evidence, separate build and run outcomes, and an oversized neighboring repo. A valid but unrelated citation passes the official pointer check and fails independent relevance verification. |

## Scope of the CPU result

The review tests cover the Parcel Tracker SQL behavior and the existing refund behavior. The CPU worker recognizes a narrow set of evidence-linked questions and answer patterns. Technical understanding leaves ownership unresolved. General claim verification, free-form grading, the full retrieval benchmark, and measured scaling remain separate research work. The sealed holdout was neither read nor run.

No source changes were made to the official harness or the Campus Eats oracle. The transfer driver reads the public development manifest from the evaluator side. Runtime only sees the official inputs, actual questions, and answers.

## Paired independent results

Each verifier wrote its own tests in a fresh context and copied the same file into the baseline worktree. All seven baseline runs used `bf9f236`. The first six target runs used `739f948`. F7 used `29db6ac`, which included the transfer runner. The working checkout's runtime and tests match `a358127` in the local verification worktree. The byte-identical independent test files were rerun against `bf9f236` after resuming.

| ID | Command | Before | After |
|---|---|---|---|
| F1 | `python3 -m unittest -v tests.test_independent_f1` | 1/5 methods. Hyphenated headings inherited the wrong priority, and Benefits changed ranking. | 5/5. Preparation and standalone ranking agree on all three project tiers. |
| F2 | `python3 -m unittest -v tests.test_independent_f2` | 2/5. The advertised follow-up was lost at `suggest()`. | 5/5, including the complete-answer, override, and turn-cap checks. |
| F3 | `python3 -m unittest -v tests.test_independent_f3` | 0/6 class/JSON Lines scenarios. Blank and unrelated repeats erased support, and the report omitted the conflict. | 6/6. The live contradiction report carries the exact later evidence and the final report names both turns. |
| F4 | `python3 -m unittest -v tests.test_independent_f4` | 0/3 synthetic cases. 24/24 public descriptor-order matches. | 3/3 synthetic cases and 24/24 public descriptor-order matches. |
| F5 | `python3 -m unittest -v tests.test_independent_f5` | 0/4. The blob-cap omission was silent, and the output cap discarded readable evidence. | 4/4. Retained patch, path-specific omission, and unresolved dependent claim. |
| F6 | `python3 -m unittest -v tests.test_independent_f6` | 2/4. Ordering was stable but the depth and uncertainty reasons were missing. | 4/4, including all 24 fresh-instance input permutations. |
| F7 | `python3 -m unittest -v tests.test_independent_f7` | 0/8. The original adapter had no pinned Parcel Tracker finding or supported turn, no run-failure statement, and no transfer verifier. | 8/8. Seven official interviews inside the independent tests and one unrelated-source revalidation. |

The final snapshot also covers a bare `Benefits` heading and the accurate “bigger id wins” paraphrase surfaced by the independent F7 reviewer. Both cases failed on the interim implementation. Ranking reasons also omit zero-denominator displays when a JD has no requirements in a tier.

## Combined review fixes

The first combined review passed the requested suites and independently reproduced three further defects on `4833fd9`. The status worker misread a losing lower ID as a contradiction and credited an answer that said to ignore the latest event. It now checks for an asserted selection and treats opposing assertions as unresolved. An archived query could establish live behavior. The probe now requires a SQL literal used in an executable Python query expression, with coverage for stale documentation and unused constants. The adapter silently removed malformed UTF-8 bytes from run-output quotes and failed the official citation check. Bounded log reads now use the harness's UTF-8 replacement convention. These changes are part of the same CPU checkpoint and preserve the original transfer expectations.

The five identical checks in `python3 -m unittest -v tests.test_independent_integration_fixes` passed 0/5 on `4833fd9` and 5/5 on `fedb054`. The second review showed that a local parameter could shadow the module-level query and that an answer about what the tie-breaker would do could receive credit. The probe now ignores ambiguous bindings and guards against tentative assertions. The source reader also leaves the probe unresolved when standalone carriage returns make Python's line count diverge from the official citation line count. All three new cases failed on `fedb054` and passed on `76aa3fa`. A third review showed that an explicitly hypothetical sentence followed by a denial of the tie-breaker still earned credit on `76aa3fa`. Tests on `e6ca84f` cover hypothetical language before and after a supported phrase and an explicit denial after a positive claim. These now preserve uncertainty and the available follow-up.

Further conditional paraphrases exposed the need to bind the selected ID to equal timestamps. Requiring the condition within the same sentence initially rejected a supported answer that stated the timestamp condition in the preceding sentence. The final worker accepts that preceding context while keeping a hypothetical tie rule or an explicit denial open for follow-up. The five independent integration tests remain byte-identical.

## Final commands

```bash
python3 -m unittest discover -v
python3 -m tests.run_cases vendor/starter-kit tests/campus_eats/oracle.py runs/review-fixes-final
python3 -m tests.preparation_cases.run_transfer --kit vendor/starter-kit --out runs/review-fixes-transfer-final
python3 -m unittest -v tests.test_independent_f6
```

The working checkout passed 81 unittest methods at `a358127`. The Campus Eats harness runner passed 28 interviews across two connections and two replays, with the existing oracle confirming evidence and behavior. The Parcel Tracker runner passed 20 interviews across both modes, two connections and two replays. A separate official check accepted the valid pointer in the negative control, and the transfer verifier rejected its relevance. Among those 48 harness interviews, the longest observed `start` call was 0.166 seconds. These observations cover the fixture workload. The package's example demo exited 0 from the starter-kit directory.

The final fresh-context reviewer reran the suite and both harness runners on `a358127`. They passed eight separate checks of the supported cross-sentence answer and the hypothetical denial across both modes and connections. Both connections accepted ten actual questions and rejected the eleventh. The reviewer audited local input and Git access with network and evaluator-file reads blocked. A separate checkout audit resolved all 1,380 citation objects in the 48 transcripts against their registered sources.

Four fresh ranking calls received the same three non-tied synthetic reports in normal and reversed order over class and JSON Lines. They returned the same reasons and scores of `7/4`, `3/2`, and `1`. The middle candidate was Inconclusive. The test suite also covers all orderings of a cohort with a genuine tie.

The CPU plan's paired history/no-history comparison remains separate from this review gate.
