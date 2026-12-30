# Phase 3a general understanding questions, 2026-12-25

Samyak approved Phase 3a on 2026-12-25. He specified the question templates, lexical ranking, project and interview caps, probe priority, and two-answer confirmation. This record captures the implementation choices and local measurements for his submission and follow-up interview.

## Design decisions

| Question | Baseline | Alternative and decision | Evidence that would change the decision |
| --- | --- | --- | --- |
| How can an interview start when a repository lacks a reviewed probe? | The refund and status probes are the only available openings. | Add a deterministic fallback over committed functions. Detect names with language-specific patterns. Use Python syntax for body boundaries and balanced braces for the other languages, with comments and strings masked during the scan. Keep the existing probes first. | A held-out set with frequent missed or incorrect body spans would justify comparing full language parsers on identical snapshots. |
| Which function should be asked about first? | Within the new function pool, path and line order alone would be a simple baseline. | Count distinct terms shared by the function's name/body, the project's résumé claims, and the job requirements. Break ties by path and starting line. Keep up to three functions per project and take one per project in priority order before taking the next from each project. Reserve enough of the ten-question budget for each complete pair. | Compare lexical and path ordering with blinded relevance labels, the same source pool and the same question budget. The harness coverage run measures availability and valid pointers. It does not establish that lexical order improves relevance. |
| When can an explanation contribute to understanding level 2? | The earlier held-out SWE-QA check credited 95 of 300 wrong answers on single model judgments. | Send general answers through the existing hybrid claim check and require model support on the primary and its linked follow-up. Keep rules-only general answers unresolved. | Paired correct and wrong answers, including correlated mistakes across turns, are needed to measure false credit and lost coverage. |

Both general questions point to the same `SourceExcerpt`. Its inclusive span covers the first through last body lines, with the original line content and indentation. A conditional follow-up uses the first recognized `if` condition, collapsed to one line. The fallback asks what the function returns or changes. The actual question is normalized and matched to a criterion, so a known copilot override is judged against what was asked. When a reviewed probe completes, the scheduler can continue with a general question. The report still distinguishes untested understanding from questions that yielded no demonstrated level. Overall and project verdicts remain `Inconclusive`.

## Local comparison

Both arms used the official class-mode harness on the same six candidate folders, with model artifacts unset and the same four short answers. Every script question was null, so the harness requested the adapter's suggestion. The baseline started two of six copilot interviews and recorded four turns total. Phase 3a started six of six and recorded 24. The two AI-only runs used the same Phase 3a script and questions. [Script](../../runs/phase3a/script.json)

| Candidate | Mode | Baseline suggestions / turns | Phase 3a suggestions / turns | Phase 3a harness | Primary questions in order |
| --- | --- | --- | --- | --- | --- |
| 01 | copilot | 0 / 0 | 4 / 4 | exit 0 | `selfchat/cli.py:build_parser`, `src/world.js:stepWorld` |
| 02 | copilot | 2 / 2 | 4 / 4 | exit 0 | Refund mechanism, `src/campuseats/http/ApiServer.java:handleOrders` |
| 03 | copilot | 2 / 2 | 4 / 4 | exit 0 | Parcel status, `scripts/demo.py:run` |
| 04 | copilot | 0 / 0 | 4 / 4 | exit 0 | `jotter/store.py:search`, `logtally/__main__.py:main` |
| 05 | copilot | 0 / 0 | 4 / 4 | exit 0 | `scripts/smoke.js:main`, `src/ics.js:buildCalendar` |
| 06 | copilot | 0 / 0 | 4 / 4 | exit 0 | `src/wal.cpp:Wal::append`, `src/trace.cpp:read_trace` |
| 01 | ai_only | — | 4 / 4 | exit 0 | Same questions as copilot |
| 02 | ai_only | — | 4 / 4 | exit 0 | Same questions as copilot |

Every Phase 3a harness run had zero validation problems and warnings. Baseline runs each warned that the next scripted turn had no suggestion. Full questions, exact evidence pointers, and per-call timings are in the `baseline-*` and `harness-*` directories. [Run artifacts](../../runs/phase3a)

- `python3 -m unittest discover` passed 162 tests, including seven new general-question tests. The language fixtures cover Python, JS/TS, Java, C#, Go, Rust, C and C++. The confirmation test exercises the real ClaimWorker with a scripted completion backend. [Unit log](../../runs/phase3a/unit.log)
- `python3 -m tests.run_cases vendor/starter-kit tests/campus_eats/oracle.py runs/phase3a/integration-<n>` passed all seven cases in each fresh directory. Each run verified 28 interviews across class and JSON Lines connections and checked reply equality. [Run 1](../../runs/phase3a/integration-1.log) · [Run 2](../../runs/phase3a/integration-2.log)
- The initial unit run exposed a bare-carriage-return mismatch between Python's parser and committed line counting. Those files are now excluded from general selection. The existing status-probe tests check that its conditional follow-up still stops when satisfied and that a rejected probe can fall through to a general question. [Initial unit log](../../runs/phase3a/unit-initial.log)

## Limits and T4 handoff

The selector works within the existing preparation bounds. Repositories with only unsupported languages, no usable body, or source outside that read budget can still yield no general question. Filtering relies on conventional paths, filename patterns, and generation markers. Braced matching is best-effort for constructs such as macros, alternate literal syntax, and expression-bodied functions. Demo and smoke scripts can rank among regular project sources, as candidates 03 and 05 illustrate. The harness verifies the format and evidence locations. These runs used placeholder answers and did not measure grading accuracy or whether the selected questions were the most relevant.

The T4 overlay needs `ai_interviewer/general_questions.py`, `ai_interviewer/interviewer.py`, and `ai_interviewer/preparation.py`. Local verification covered the rules-only entry points and a scripted ClaimWorker backend. Model grading, timing, memory and restart repeatability for the new path are for Claude Code's T4 checks.
