# CPU Preparation Checkpoint Implementation Plan

> **For agentic workers:** Use `superpowers:executing-plans` for inline execution or `superpowers:subagent-driven-development` for delegated execution. Complete the verification step for each task before advancing.

**Goal:** Run a short, evidence-backed interview outside Campus Eats using the CPU pipeline.

**Architecture:** Prepare each résumé project from supplied artifacts, using a pinned Git snapshot and bounded history. Retrieve evidence with file-level search and line windows. Pass supported findings and exact citations to the existing seven-method adapter for a narrow interview and a paired history comparison.

**Tech stack:** Python 3.10+, standard-library `unittest`, Git, and the official harness.

**Spec:** [Preparation and retrieval design](AI_INTERVIEWER_PREPARATION_DESIGN.md) · [Scope decision](ideas/preparation-transfer.md)

## Constraints and review focus

- Keep the CPU checkpoint offline. Read committed Git objects and supplied build and run artifacts as data. Scope reads and evidence to the confirmed repository and pinned commit.
- Keep every résumé project in the brief. Exact URL matching precedes conservative normalization. A name-only candidate remains a possible match. Order projects by evidence-backed must-haves, then nice-to-haves, then résumé order.
- Keep build and run outcomes distinct. Use `unverifiable` for claims outside the direct checks. Keep verifier labels and expected answers in the independent test driver.
- Preserve the seven harness methods, standalone ranking, and the ten-question limit in both modes. The official limits are 600 seconds for `start` and `rank`, and 20 seconds for each other method. [Official protocol](../../vendor/starter-kit/docs/PROTOCOL.md)
- For the first comparison, start with 40-line windows at a 32-line stride and an 8 KiB UTF-8 budget per query, including excerpt headings. Use a 256-commit history scan and at most eight selected diffs per query. These are initial experiment settings. Record truncation and freeze the settings before evaluating the held-out family.

The tests below cover normalized-link collisions, stale working-tree content, renamed historical paths, incorrect build/run conflation, and feedback tied to a suggested question that the interviewer overrode.

## Scale and failure checks

- **Bounded preparation.** Set and record caps for bytes read per blob and command, retained source bytes, and per-repository work within the candidate deadline. Use a repeatable synthetic workload that grows file size, tree width, and history length one at a time. Include a large repository alongside a small one and check that both appear in the brief. Use deterministic limits for the assertions and record timeouts separately.
- **Valid replies under failure.** Exercise failed Git reads, missing logs, and truncated history. Assert that verified findings survive for the evidence we could read, affected claims are `unverifiable`, and timelines visibly indicate partial coverage. Run one candidate after another on the same adapter and compare the second result with a fresh instance.
- **Measured scaling.** Run cold and repeated CPU trials and record workload sizes, preparation and query times, peak process-tree RAM, evidence recall, and all fallbacks. Report median, p95, maximum, and sample count. Start with session-local bounded reads. If repeated Git access dominates timing, compare batched object reads on identical snapshots and queries under the same evidence budget. Require a measured latency improvement with equivalent citation and coverage checks before adopting it. Use the existing [release targets](AI_INTERVIEWER_EXECUTION_WORKFLOW.md#2-promotion-thresholds) for the later single-T4 run.

## Task 1. Freeze the evaluation cases

**Files.** Create `tests/preparation_cases/README.md` and `tests/preparation_cases/development.json` for evaluation instructions and independently reviewed development cases.

- [x] Pin Parcel Tracker (`candidate_03`, `4b984efb20c9d1c17aca78d827922335443f0d95`) as the development repository. Label the résumé claim that status is derived from the latest event. Start with `parceltrack/store.py` lines 29–35 and `tests/test_store.py`'s same-second event test. Review the exact supporting spans and any acceptable alternatives from the pinned commit. For the history comparison, label `3fc0213` and `ccfd2fa` as separate events and record `app.py` as a historical path.
- [x] Reserve Jotter API (`candidate_04`, `d333faceb9dff11f30600071d8bece5066e58d0f`) as the first held-out family. Label and seal its test claim and evidence in a separate evaluation pass before tuning. Inspect its outcome after freezing the development configuration.
- [x] Freeze a current-code opening question and supported and incomplete answers for development. Label an acceptable follow-up or stop for each answer, plus one copilot override and one wrong-citation control. Require original answer quotes and source locations. Record each expected status and why the evidence supports it.

**Verification.** Independently resolve every development citation against the pinned commit or referenced historical object. Mark the held-out case sealed when the evaluator has checked the same properties and frozen its manifest.

The Jotter API evaluation is sealed in the local Git-ignored `runs/preparation-heldout/` directory. The manifest SHA-256 is `0e4f2dfe3bee5390f7f681133b6cce262b650df27a06703c6949817d5e629733`. Have the evaluator check the digest before opening the manifest after tuning is frozen.

## Task 2. Match projects and retain source provenance

**Files.** Create `ai_interviewer/preparation.py`, `ai_interviewer/repository.py`, `tests/test_preparation.py`, and `tests/test_repository.py`.

**Interfaces.** `match_projects(resume_text: str, repos: list[dict[str, str]]) -> list[ProjectMatch]` returns one record per résumé project with its claims, `repo`, match reason, and applied normalization rules. `open_snapshot(repo_name: str, path: Path) -> Snapshot` resolves `main`. `Snapshot.read_source(path: str) -> SourceFile | None` returns committed, numbered text. `Snapshot.scan_history(max_commits: int) -> HistoryScan` returns commit IDs, dates, changed paths, and a completeness flag. `Snapshot.read_diff(commit: str, paths: tuple[str, ...]) -> DiffExcerpt | None` retrieves a bounded patch for known history.

- [x] Add failing tests `test_exact_link_precedes_normalized_collision`, `test_name_only_keeps_repo_unresolved`, `test_source_uses_pinned_main`, and `test_history_reports_renamed_path_and_scan_limit`. Assert exact and normalized matches are unambiguous, working-tree edits cannot change the evidence, and a partial scan cannot masquerade as a complete timeline.
- [x] Add Git failure and budget checks in `tests/test_repository.py`. Verify that a blob over the read cap yields no source citation and that an over-cap history reports the observed span as partial. Simulate a command failure and confirm the reader exposes a controlled error or incomplete result.
- [x] Run `python3 -m unittest tests.test_preparation tests.test_repository -v` and verify the new cases fail for the missing behavior.
- [x] Implement the matching and Git interfaces. Preserve path and URL scheme identity while normalizing the agreed URL components. Use bounded, argument-list Git calls. Keep historical paths and current line citations tied to their own commits. Exercise a repository path containing spaces.
- [x] Rerun the targeted tests and `python3 -m unittest discover -v`. Both must pass before connecting the results to the brief.

**Task 2 results.** All 40 unit tests and 28 Campus Eats harness runs passed. All 12 public résumé projects matched regardless of descriptor order. The corpus check caught an `ACTIVITIES` heading being parsed as a project. Regression and review checks also caught lost history entries at the byte cap, Git line numbers diverging from the harness, ambiguous link boundaries, loosely scoped diffs, oversized historical blobs, and Git ownership checks. Each has a targeted test.

The initial Git limits are 256 KiB per blob or returned patch, 1 MiB per command and across a patch's selected input blobs, and five seconds per command. On a local CPU fixture with 331 commits, 1,800 source files in the root commit, and a 300 KiB blob, the 256-entry history scan took 3.7 ms median (12 reads). With a tighter output cap, the reader retained 330 complete entries and flagged the scan as partial. The selected patch took 6.5 ms median (12 reads). Raw component measurements are in ignored `runs/preparation-task-2/component-smoke-final.json`.

Grouping duplicate URL demand before resolving repository candidates reduced median normalized-collision time from 426 ms to 13 ms with 750 projects and 750 repository descriptors all pointing to the same canonical URL (eight runs per version, same inputs). Both versions left all matches unresolved. This supports grouping for repeated collisions on the tested workload. Candidate-wide resource budgeting and end-to-end stress measurements remain in Tasks 3 and 4.

## Task 3. Prepare the brief and retrieve evidence

**Files.** Create `ai_interviewer/retrieval.py` and `tests/test_retrieval.py`. Extend `ai_interviewer/preparation.py` and `tests/test_preparation.py`.

**Interfaces.** `retrieve(query: str, sources: tuple[SourceFile, ...], *, strategy: str, max_bytes: int) -> tuple[SourceExcerpt, ...]` accepts `files` or `windows` and returns excerpts with repository, commit, path, and inclusive lines. `prepare(resume: dict, repos: list[dict], job_description: dict, build_results: list[dict]) -> Preparation` supplies only the confirmed repository's sources to each retrieval call. It returns ordered projects, four interview goals, scoped source findings, and match and timeline notes for the report.

- [ ] Add failing tests `test_cross_file_evidence_fits_shared_budget`, `test_same_name_code_in_another_repo_is_excluded`, `test_build_success_and_run_failure_are_distinct`, and `test_must_have_evidence_beats_nice_to_have`. Use a held-fixed repository plus a swapped job description for the last test. Assert the returned excerpts actually cover the required lines and fit the common byte cap.
- [ ] Test preparation with one repository that reaches its budget and a second repository with readable evidence. Assert that both projects appear, the bounded project shows its coverage limits, and the healthy project's supported findings remain valid. Exercise a missing build or run log separately from a recorded failure.
- [ ] Run `python3 -m unittest tests.test_preparation tests.test_retrieval -v` and verify the new cases fail for the missing behavior.
- [ ] Implement both retrieval methods with one lexical scoring rule and stable path and line tie-breaks. Check build/run outcomes and direct evidence about checked-in languages, declared dependencies, and recognizable test assertions. Preserve unclassified job requirements and leave them outside the priority score. Prepare compact, evidence-backed relevance statements and disclose ordering counts.
- [ ] Rerun the targeted suites. Score the development evidence spans under both methods and record misses before adding a syntax parser.

## Task 4. Run the transfer and history checks through the harness

**Files.** Extend `ai_interviewer/interviewer.py` and `tests/test_interviewer.py`. Create `tests/preparation_cases/run_transfer.py` for harness execution and independent result checks. Keep the existing Campus Eats oracle separate.

**Interfaces.** `Interviewer.start` stores the `Preparation` result for the current session. The narrow question and feedback path reads a prepared claim and canonical evidence references. It exposes the existing `suggest`, `asked`, `record`, `notes`, and `report` replies. `python3 -m tests.preparation_cases.run_transfer --kit vendor/starter-kit --out runs/preparation-transfer` runs the checkpoint and writes transcripts, validation results, and the paired history comparison. Use a fresh output directory for replays.

- [ ] Add failing tests `test_incomplete_answer_changes_next_question`, `test_override_binds_feedback_to_actual_question`, and `test_unsupported_attribution_remains_inconclusive`. Assert that notes and the report keep the actual turn and citations, and that every confirmed project gets a timeline. Add a driver case that rejects a real citation to the wrong source span.
- [ ] Run `python3 -m unittest tests.test_interviewer -v` and verify the new cases fail for the missing behavior.
- [ ] Integrate preparation and one reusable question template with the narrow CPU worker. Test with the candidate and evaluator responsibilities isolated. Keep the adapter importable as a package module and runnable by file path from the starter-kit directory.
- [ ] Run the transfer driver through class and JSON Lines connections and cover both modes. Match scripted answers to the actual questions. For the history comparison use the same initial exchange and current-code excerpts, with a selected diff available in one arm under the same cap. Record reviewer judgments about whether the follow-up is supported, job-relevant, and resolves a useful gap.
- [ ] Measure the CPU stress workload and repeat the candidate-switch check through the adapter. Check that the bounded path still returns schema-valid replies and reports misses with their resource measurements.
- [ ] Re-run `python3 -m unittest discover -v` and `python3 -m tests.run_cases vendor/starter-kit tests/campus_eats/oracle.py runs/campus-eats-checkpoint`. Check fresh-instance ranking. Record the held-out question, feedback, citations, and failures. Interpret the checkpoint as a test of workflow transfer and question selection.

Expand the retrieval benchmark across the supplied languages after the checkpoint. Use its misses to guide parser experiments on Java and Python. Keep the existing 97% required-evidence recall release target. The local-model benchmark is the first checkpoint that calls for a verified Colab T4. [Benchmark checklist](../AI_INTERVIEWER_BENCHMARK_CHECKLIST.md)
