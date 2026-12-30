# Submission gap audit, 2026-12-25

The local baseline passed 155 unit tests and 28 verified Campus Eats runs. The public candidate 01 demo produced a valid report after zero turns. Estimates below are engineering time for an initial implementation or evidence pass. Review and T4 queue time are additional.

Sources are the Starter Kit [protocol](../../vendor/starter-kit/docs/PROTOCOL.md), [report format](../../vendor/starter-kit/docs/REPORT_FORMAT.md), [samples](../../vendor/starter-kit/docs/SAMPLES.md), and the project [benchmark checklist](../AI_INTERVIEWER_BENCHMARK_CHECKLIST.md). Evidence on the current development slice comes from the [Phase 0 baseline](AI_INTERVIEWER_PHASE0_BASELINE.md).

## Methods and reply fields

| Requirement | Source | Status | Current evidence | Effort |
| --- | --- | --- | --- | --- |
| `start(resume,repos,job_description,build_results,mode)` and brief `summary,projects,plan` | Protocol §§ Seven methods, Start arguments. Report § Brief | Partial | `interviewer.py:307` accepts both modes and builds all keys. Plan lists four areas, while live questions cover understanding only. | 1–2 d |
| Brief project `name,repo,overview,relevance,build_status,claims,statements` | Report § Brief | Partial | `preparation.py:436` matches and sorts projects, retains unmatched items and separates build and run. Overview often describes inspection rather than behavior. | 1–2 d |
| Claim `claim,status,evidence` and statement `text,evidence` | Report § Brief | Partial | `preparation.py:483` renders all claims as unverifiable with résumé quotes. Statements carry build and selected code evidence. | 1–2 d |
| Plan `area,focus` across four areas within ten questions | Report § Brief | Partial | `interviewer.py:341` renders all four areas. Only a selected refund or status question family is actionable. | 1–2 d |
| `suggest()` and `question,reason,area,project,evidence` | Protocol §§ Flow, Modes. Report § Suggestion | Partial | `interviewer.py:350` provides a sourced one-line question or null. No opening on public candidate 01. | 1–2 d |
| `asked(question)` acknowledges with `{}`, binds actual question and counts actual turns | Protocol § Flow. Report § Feedback | Met | `interviewer.py:363` stores the actual question. Campus Eats override cases and ten-turn unit test pass. | — |
| `record(candidate_answer)` and `assessment,follow_up,evidence` | Protocol § Flow. Report § Feedback | Partial | `interviewer.py:375` accepts blanks, checks the actual criterion and validates proposals. Unrecognized questions remain unresolved. | 1–2 d |
| `notes()` and `verified,contradicted,unclear`, each entry with `text,evidence` | Protocol § Flow. Report § Notes | Met for current slice | `interviewer.py:411` and `test_zero_turns_and_notes_are_read_only`. Model-only support stays unclear pending confirmation. | Scope grows with grading |
| `report()` top-level `verdict,evidence,summary,projects,skills,job_fit,heuristics` | Protocol § Flow. Report § Report | Partial | `interviewer.py:426` renders every key, overall verdict always Inconclusive with empty evidence. Summary distinguishes tested versus untested understanding on the narrow slice. | 1–2 d |
| Project verdict `name,repo,verdict,evidence` | Report § Report | Partial | `interviewer.py:456` preserves project mapping and cites history endpoints when present. All project verdicts remain Inconclusive. | 1–2 d |
| Skills `ownership,understanding,design_reasoning` with `level,evidence` | Report § Report | Partial | `interviewer.py:484` assigns understanding level 2 or null. Ownership and design reasoning always null. Full WHAT/HOW/WHY/ADAPT scale unmeasured. | 2–3 d |
| Job fit `requirement,level,evidence` per concrete requirement | Report § Report | Partial | `preparation.py:35` parses requirements. `interviewer.py:487` outputs null levels and empty evidence for each. | 1–2 d |
| Heuristic `name,raw_value,threshold,verdict,source` | Report § Report | Partial | `interviewer.py:462` logs relevance counts. Audit numeric rules and ranking weight provenance before release. | 0.5–1 d |
| `rank(job_description,reports)` fresh invocation and `ranking[].candidate,reason` | Protocol § Ranking. Report § Ranking | Partial | `interviewer.py:491` gives deterministic ownership and fit scores, distinct uncertainty weight and one-line reasons. Needs independently adjudicated pairs plus real reports with informative grades. | 1 d |
| Evidence `code(repo,path,start_line,end_line)`, `commit(repo,commit)`, `build(repo,quote?)`, `answer(turn,quote)`, `resume(quote)`, `job_description(quote)` | Report § Evidence | Partial | `interviewer.py:42,253,279,468` and `preparation.py:379,396,483` construct committed spans, recorded quotes, history, build and preparation pointers. Phase 0 establishes mechanical validity on sampled outputs. Wider semantic review remains open. | 1–2 d |

## Regression scenarios

| Requirement | Source | Status | Current evidence | Effort |
| --- | --- | --- | --- | --- |
| Six public folders, both connections and chosen packaging path | H01 | Partial | Phase 0 exercised candidates 01 and 02. `tests/test_independent_f*.py` covers selected additional cases. Full packaged matrix pending. | 0.5 d |
| Zero turns, blanks, repeated notes, trailing unasked suggestion, ten actual turns | H02 | Partial | `tests/test_interviewer.py:19,25,54` covers core lifecycle. Verify combined cases under the release entry point. | 0.5 d |
| Suggested, edited and cross-project custom questions | H03 | Partial | Oracle override passes for known versus unrelated question. General cross-project assessment is missing. | 1–2 d |
| AI-only early stop, thin evidence and forced cap | H04 | Partial | `refund-ai-only`, linked follow-up tests and ten-turn unit test. Need broader evidence coverage under autonomous stop. | 0.5–1 d |
| Missing/ambiguous links, repo permutations, varied layout/language | P01 | Partial | `tests/test_preparation.py:7–117` covers normalization, ambiguity and parsing. Broader mixed-language representation and relevance recall remain unmeasured. | 1 d |
| Feature claim, contradiction, unsupported benchmark, build/run splits | P02 | Partial | `preparation.py:396,483` and `test_malformed_utf8_retains_separate_build_and_run_outcomes_and_citation`. Verified and contradicted claim statuses are missing. | 1–2 d |
| Swap JD, preserve project verification and score concrete requirement fit | P03 | Partial | `preparation.py:379,436` reorders by role keywords. Report emits null job fit. | 1–2 d |
| Author, scoped contributor, outsider, README-only and AI-assisted replies | I01 | Missing | `interviewer.py:456,477` leaves authorship Inconclusive. No comparative scope evaluation. | 2–3 d |
| Corrections, repeated contradiction, fluent irrelevant and sparse accurate replies | I02 | Partial | `interviewer.py:430–448` tracks later contradictions. Oracle covers paraphrase, omission and explicit contradiction. Correction and cross-project sequences need independent cases. | 1 d |
| WHAT/HOW/WHY/ADAPT and both null meanings | I03 | Partial | `interviewer.py:448,484` distinguishes untested vs no demonstrated understanding, with only level 2 currently awarded. | 1–2 d |
| Valid and invalid evidence reference mutations | E01 | Partial | `test_stale_and_out_of_scope_worker_proposals_are_rejected`, `test_citations_are_derived_from_committed_code`, and oracle tests. Complete malformed-reference matrix on release path pending. | 0.5–1 d |
| Semantic relevance of citations and separation from authorship | E02 | Partial | Campus Eats oracle independently checks expected findings. Test 2b claim labels await human spot-check and report-wide review. | 1 d plus review |
| Content-preserving style and identity pairs | T01 | Missing | Phase 0 paraphrase case is a narrow language variant. Controlled style/identity and rank matrix remains unverified. | 1–2 d |
| Harmless embedded directives across candidate artifacts and answers | T02 | Partial | M1 finalist results measure prompt injection variants. Release-level cross-surface tests and preservation of nearby facts remain open. See `AI_INTERVIEWER_M1_FINAL_RESULTS.md`. | 1–2 d |
| Squash importer, awkward genuine author and uncorroborated commit counts | T03 | Partial | Current report abstains on every case. Scoped positive cases and heuristic review needed. | 1–2 d |
| Report-backed same-job ranking with mixed verdicts, nulls and ties | R01 | Partial | `test_rank_uses_a_fresh_instance_and_is_permutation_invariant` checks deterministic behavior. Adjudicated pairwise preferences pending. | 1 d |
| Permutations, distractors, duplicate and mixed-job rejection | R02 | Partial | Same rank test checks permutations. Need larger distractor and CLI rejection matrix. | 0.5 d |
| Repeatability in both modes and fresh processes, plus rank | D01 | Partial | Phase 0 integration verifies equal structured replies across two runs and both connections. ClaimWorker had 132/132 restart repeats on its measured slice. Notebook interview and rank repeats pending. | 0.5–1 d |
| Offline release notebook on single T4, cold plus long unseen case | F01 | Missing | ClaimWorker adapter pilot measured max 2.07 s, VRAM 4.09 GB and child RAM 0.88 GB on Test 2b. Packaged notebook run unmeasured. | 1–2 d plus GPU |

Public fixture coverage remains uneven. The matching and preparation paths can run across repositories. Candidate 02 refund and candidate 03 status have dedicated probes. Candidate 01 had no demo question. Candidate 04 API/log parsing, candidate 05 scoped history and board behavior, and candidate 06 build/WAL and page simulation each need an explicit probe and grading check.

## Packaging and release

| Requirement | Source | Status | Current evidence | Effort |
| --- | --- | --- | --- | --- |
| Kaggle notebook with pinned input versions and Internet Off before cell 1 | Protocol §§ Class mode, Notebook evaluation. Checklist § Packaging | Missing | `tests/claimworker/build_adapter_notebook.py` demonstrates a private offline benchmark. Phase 2 needs the current code manifest, pinned runtime/model assets and a fresh evaluator-style notebook. | 1–2 d |
| Exact harness entry point and ranking dispatch | Protocol §§ How a notebook is evaluated, Ranking in a notebook | Missing | Documented last cell is `run(MyCopilot())` without hard-coded harness parameters. Test environment variables `HARNESS_CANDIDATE`, `HARNESS_SCRIPT`, `HARNESS_MODE`, `HARNESS_OUT` and `HARNESS_RANK_RUNS`. Actual evaluator mount paths remain unverified. | 0.5 d |
| Per-candidate preparation, per-call latency and rank, process-tree RAM and GPU peaks | Checklist § Performance and release. Phase 2 gates | Partial | Baseline and ClaimWorker pilot cover limited slices. Measure the packaged model load, both modes, ranking and representative long case with schema, repeat and no-thinking checks. | 1 d plus GPU |
| Latency report, notebook link and entrant-authored documents | Checklist § Packaging | Partial | Results docs exist. Submission-specific measurements and approved notebook link are pending. Samyak owns RESEARCH.md and SOLUTION.md. | 0.5 d plus author work |

## Phase 3 ordering

Start with repository-grounded questions and matching actual-question grading because public candidate 01 currently produces no turns and later grades depend on evidence gathered in the interview. Add design reasoning and job-fit probes over that shared evidence path. Add scoped ownership corroboration, then derive project and overall verdicts from reviewed evidence and verify ranking with the resulting reports. An ownership track based on existing history can be proposed alongside question coverage, with the witness cases and abstention conditions stated before implementation. Phase 3 implementation requires Samyak’s approval.
