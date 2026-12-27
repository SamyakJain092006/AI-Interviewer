# Research inventory: every benchmark, study, test and dataset (input for Samyak's RESEARCH.md)

Compiled 2026-12-27 by Claude Code from the records in `doc/` and `runs/`. This is a list of facts with pointers. It has no prose for the submission and makes no decisions. Every number is copied from the linked record; open the record before quoting it. "AI-drafted labels" means labels made by blinded Claude subagents and not yet checked by a person.

Companion: `doc/AI_INTERVIEWER_EVIDENCE_PACK.md` (final system state and headline results).

---

## A. Chronological map of the work

| # | Date | Work | Record |
|---|---|---|---|
| 1 | early Dec | Prior-art reading: systems, studies, evaluation methods | `AI_INTERVIEWER_PRIOR_ART_FINDINGS.md` |
| 2 | Dec | Architecture, grader/verifier design, benchmark checklist, red-team plan, manipulation policy | `AI_INTERVIEWER_ARCHITECTURE_AND_VERIFICATION.md`, `AI_INTERVIEWER_GRADER_AND_VERIFIER.md`, `AI_INTERVIEWER_BENCHMARK_CHECKLIST.md`, `AI_INTERVIEWER_RED_TEAM_PLAN.md`, `AI_INTERVIEWER_MANIPULATION_POLICY.md` |
| 3 | Dec | Preparation and retrieval design | `AI_INTERVIEWER_PREPARATION_DESIGN.md`, `AI_INTERVIEWER_PREPARATION_IMPLEMENTATION_PLAN.md`, `ideas/preparation-transfer.md` |
| 4 | Dec 7 (rescored Dec 21) | Retrieval benchmarks on Kaggle T4 (B, C2, A, C5, top-two packing, similarity metric) | `AI_INTERVIEWER_RETRIEVAL_DEC7_KAGGLE_RESULTS.md` |
| 5 | Dec | Report presentation research and pilot; wording-fairness study | `AI_INTERVIEWER_REPORT_RESEARCH_AND_EXPERIMENTS.md`, `AI_INTERVIEWER_REPORT_AND_LIVE_COVERAGE.md`, `AI_INTERVIEWER_WORDING_FAIRNESS_RESEARCH.md` |
| 6 | Dec | Independent review fixes F1–F7 with before/after tests | `AI_INTERVIEWER_REVIEW_FIX_VERIFICATION.md` |
| 7 | Dec 9–24 | M1 model feasibility: 28-model inventory, Stage S screen, finalists, Stage F | `AI_INTERVIEWER_M1_WAVE_A_CHANGES.md`, `AI_INTERVIEWER_M1_RUN_LOG.md`, `AI_INTERVIEWER_M1_FINAL_RESULTS.md`, `prompts/M1_MODEL_CANDIDATES.json`, `prompts/M1_MODEL_FEASIBILITY_BUILD.md` |
| 8 | Dec 24–25 | M1b settings tuning (Granite 3B, Mellum) | `AI_INTERVIEWER_M1B_SETTINGS_CARDS.md`, `AI_INTERVIEWER_M1B_TUNING_RESULTS.md` |
| 9 | Dec 24–25 | Test 2 (template answers) and Test 2b (SWE-QA true/false answers) | `AI_INTERVIEWER_TEST2_LABELLING_GUIDE.md`, `AI_INTERVIEWER_M1B_TUNING_RESULTS.md` §Test 2, `AI_INTERVIEWER_TEST2B_RESULTS.md` |
| 10 | Dec 25 | Verdict fixes (quote grounding, unconfirmed model verdicts) | `AI_INTERVIEWER_VERDICT_FIXES.md` |
| 11 | Dec 25 | Prompt fixes: skeptic prompt vs sentence claim check | `AI_INTERVIEWER_PROMPT_FIXES_RESULTS.md` |
| 12 | Dec 25 | ClaimWorker in the runtime; adapter wiring; T4 check | `AI_INTERVIEWER_CLAIM_WORKER_RESULTS.md` |
| 13 | Dec 25 | Phase 0 baseline; submission gap audit | `AI_INTERVIEWER_PHASE0_BASELINE.md`, `AI_INTERVIEWER_SUBMISSION_GAP_AUDIT.md` |
| 14 | Dec 25 | Phase 2 notebook and T4 evaluator | `AI_INTERVIEWER_PHASE2_NOTEBOOK.md`, `AI_INTERVIEWER_PHASE2_2026-12-25.md` |
| 15 | Dec 25 | Held-out SWE-QA test (450) and fair scoring (provable labels) | `AI_INTERVIEWER_HELDOUT_RESULTS.md` |
| 16 | Dec 25 | Phase 3a general questions; Phase 3b focused claim variants | `AI_INTERVIEWER_PHASE3A_GENERAL_QUESTIONS.md`, `AI_INTERVIEWER_PHASE3B_FOCUSED_CLAIMS.md` |
| 17 | Dec 25–26 | Accuracy iteration 1 (probabilities, 8 models) | `AI_INTERVIEWER_ACCURACY_ITER1.md` |
| 18 | Dec 26 | Interview coverage: ownership, design, job fit, claims, verdicts, ranking | `AI_INTERVIEWER_INTERVIEW_COVERAGE.md` |
| 19 | Dec 26 | Accuracy iteration 2 (SWE-QA + CoSQA joint tune), freeze, single final test | `AI_INTERVIEWER_ACCURACY_ITER2.md`, `runs/acc2/final-eval.md` |
| 20 | Dec 26–27 | Final T4 checks: harness-all, harness-glm, final notebook | `AI_INTERVIEWER_M1_RUN_LOG.md` (dated lines), `AI_INTERVIEWER_EVIDENCE_PACK.md` §2 |

---

## B. Datasets

### B1. External datasets used

| Dataset | Source, licence, pin | How used | Created file(s) | Size |
|---|---|---|---|---|
| SWE-QA | Hugging Face `lailaelkoussy/swe-qa`, oracle split, revision `579a8e1220c46742213998a36ccbb26c8bd26468`; card says Apache-2.0 (task brief listed it blank) | Multiple-choice questions on 12 SWE-bench Python repos. Each question becomes 1 right answer (correct option) and 2 wrong answers (distractors), judged against the oracle code excerpt | see B2 | 9,072 questions in source |
| CoSQA | MIT; web queries paired with Python functions, each labelled by ≥ 3 human annotators; downloaded from github.com/Jun-jie-Huang/CoCLR `data/qa` | Human-labelled true/false check of the judge. Query turned into a claim "It is used to <query without 'python'>.", asked as "What does <fn> do?" | `runs/cosqa/test.jsonl`, `runs/cosqa/practice.jsonl` (built by `tests/cosqa/make_cases.py`) | see B2 |
| Starter kit candidates | `vendor/starter-kit/candidates/candidate_01…06` (official) | All harness runs, Test 2 templates, M1 cases, coverage runs | — | 6 candidates, 12 repositories |
| Campus Eats fixtures | `tests/campus_eats/` (independent verifier and oracle) | Integration runner: 7 cases × 2 connections × 2 replays = 28 interviews | — | 7 cases |

### B2. Evaluation sets we created

| Set | Builder and seed | Contents | Role | Labels |
|---|---|---|---|---|
| Test 2 templates | M1 case generator | 72 template answers (empty, off-topic, README keywords, generic "trace" answers) over the 6 candidates | false-credit check | all `unresolved`; AI-drafted: agent A 72/72, agent B 20/20, agreement 20/20 (`runs/test2-labelling/`) |
| Test 2b | `tests/test2b/make_cases.py`, seed 20261225 | 20 SWE-QA questions over 11 repos (opinion questions dropped; 8,245 eligible) × 3 = 60 answers; 31 cleanly labelled (8 right, 23 wrong) | first true/false test; also the tuning set for the claim check | AI-drafted, blinded, two labellers, κ 0.61 (`runs/test2b/labels-final.jsonl`, `agreement.json`) |
| SWE-QA held-out (final test) | `tests/heldout/make_heldout.py`, seed 20261226 | 150 questions from 8,225 eligible, 12 repos, excludes Test 2b rows; 450 answers | final test; never used for tuning | dataset answer key; plus provable labels (below) |
| SWE-QA practice (dev) | `tests/heldout/make_dev.py`, seed 20261227 | 150 questions from 8,075 eligible, 12 repos; excludes held-out and Test 2b; zero overlap checked by row index and by repo + question + excerpt; 450 answers | tuning | dataset answer key; plus provable labels |
| Held-out provable labels | blinded double labelling (two halves each) | for each of the 150 right answers: established / contradicted / cannot_tell from the shown code | fair scoring of right-answer acceptance | AI-drafted; agreement 137/150, κ 0.84; 30 established, 21 contradicted, 86 cannot_tell (`runs/heldout/provable.jsonl`, `runs/heldout/provable/`) |
| Practice provable labels | same method | same | tuning objective (36 provable after removing worked-example families) | AI-drafted; κ 0.88; 38 established (`runs/dev/provable.jsonl`) |
| CoSQA test (final test) | `tests/cosqa/make_cases.py` | 604 claims: 313 true, 291 false | final test | human (CoSQA annotators) |
| CoSQA practice | same | 600 claims, balanced 300/300, code-disjoint from test | tuning | human; 60 true and 69 false claims have no sentence sharing a code term, so the true-acceptance ceiling is 240/300 |
| Spot-check sample | `runs/spot-check/` | 30 AI-labelled cases for a person to check; scorer `score.py` | label quality | **pending Samyak** |
| Retrieval workloads (Dec 7) | retrieval experiment worktree | B vs C2: 37 evidence groups / 32 answerable queries / 5 cross-file; synthetic: 74 groups, 66 answerable, 8 cross-file, 246 queries; starter-kit transfer: 30 groups, 24 answerable, 6 cross-file, 12 unsupported | retrieval benchmarks | built with the workloads |
| M1 conformance cases | `tests/m1_model/run.py` | Stage S: 64 record + 2 start calls per model incl. a restart; Stage F: 32 main calls per tier (1,024 / 2,560 / 4,096 tokens) per style, repeats, shuffled replay, 40 injection pairs per style, 20 start calls | model feasibility | label-free gates |
| Interview scripts | `runs/harness-all/scripts/`, `runs/phase3a/script.json`, `runs/final-notebook/scripts/` | 4 scripted turns per candidate, null-question turns so the adapter suggests | T4 interview checks | none (gates only) |
| Wording-fairness probes | `AI_INTERVIEWER_WORDING_FAIRNESS_RESEARCH.md` | 15 edits of one Campus Eats answer (hesitation, typos, paraphrase, wrong order, etc.) | delivery-bias check of the rule grader | expected relation written per case |

---

## C. Benchmarks and experiments, with results

### C1. Retrieval (Kaggle T4, Dec 7; `AI_INTERVIEWER_RETRIEVAL_DEC7_KAGGLE_RESULTS.md`)

| Experiment | Arms | Result |
|---|---|---|
| B vs C2 confirmation | B, C2 | both packed 24/37 groups, 19/32 complete; cross-file complete C2 3/5 vs B 1/5; 20/20 cold processes within the gate each; zero wrong-repository hits |
| Synthetic comparison | A, C2, C5 at 8,192 / 4,096 / 2,048 bytes | all packed 60/74 (81.1%) at every budget; C2/C5 found 74/74 in pool but lost 14 in packing; A is simplest; all pass the 120 s p95 / 240 s max gates |
| Top-two packing on transfer questions | BM25, C5 current, C5 top-two | BM25 16/30, both C5 22/30 (73.3%); top-two gained 0 and lost 0, failing its pre-declared condition |
| Similarity metric in C5 | cosine, raw dot, Manhattan | all tie on packed evidence (60/74, 22/30); cosine kept under the pre-declared rule |
| Target | — | 97% packed recall not met in any run |

### C2. Model feasibility M1 (Kaggle T4, Dec 21–24; `AI_INTERVIEWER_M1_RUN_LOG.md`)

- Inventory: 28 models in wave A (WA-1…4) and wave B (WB-1…6) (`prompts/M1_MODEL_CANDIDATES.json`).
- Gates: VRAM ≤ 10 GB with retrieval, RAM ≤ 12 GB, per-style p95 ≤ 10 s and max < 20 s, 100% schema validity, byte-exact repeats including restart, thinking off.
- Stage S: 10 models passed every gate (incl. Jamba2-3B after its rerun); 4 failed only p95 (M-A 10.15 s, Granite 8B 11.11 s, GLM-4-9B 12.44 s, Kanana-1.5-8B 12.04 s).
- Finalists by the frozen rule (quote exactness, then injection flips, then p95, then VRAM, plus the best uncovered size class): Kanana-1.5-2.1B, OLMo-3-7B, Granite 4.2 3B, Mellum 2.1 12B-A2.5B.
- Stage F: Mellum passed in both styles; Granite 3B and OLMo-3-7B passed in style C only (Granite style F p95 10.435 s); Kanana failed on start-call repeatability (8/10 identical after restart). OLMo flipped 71/80 injection pairs and was not carried.
- Failures found and fixed along the way: worker reap time after SIGKILL (every restart call failed in WA-3 Stage S v1); injection-suite calls leaking into timing tiers; ensurepip failure on Kaggle; config.json validation for two tokenizers; JSON control characters in Jamba replies.

### C3. M1b settings tuning (`AI_INTERVIEWER_M1B_TUNING_RESULTS.md`)

- Granite 3B, 6 one-setting variants: flash attention keeps 554/560 relations, p95 at 4,096 tokens 5.83 → 3.99 s; q8_0 KV and Q6_K lose restart repeatability (9/10), so rejected; no prompt variant helps.
- Mellum, 6 variants: never asks a follow-up in style C unless given examples; after-data improves the logic checks most (empty answer → unresolved 45/60 vs 15/60); MXFP4 rejected.
- Same prompt change moves the two models in opposite directions.

### C4. Judge accuracy, step by step

| Step | Set | Main result | Record |
|---|---|---|---|
| Test 2 (false credit only) | 72 templates × arms, 360 calls each | every arm credited unearned understanding in ≥ 44% of calls; best Mellum after-data 56% correct | `M1B_TUNING_RESULTS` §Test 2 |
| Test 2b | 31 clean cases | no arm separates true from false: 28–36 of 40 wrong options marked supported; Granite never said contradicted | `TEST2B_RESULTS` |
| Quote-span analysis | Test 2b | 153/171 quote spans start and end on multiples of 5 (offsets guessed) | `VERDICT_FIXES` |
| Fix 1: quote grounding | saved outputs, offline | Test 2 false credit Granite 62% → 26%; Test 2b wrong credited 18 → 14 of 23 | `VERDICT_FIXES` |
| Fix 2: unconfirmed model verdicts | rule change | a model-only "supported" never gives credit until a linked follow-up agrees | `VERDICT_FIXES` |
| Skeptic prompt vs claim check | Test 2b + Test 2 | skeptic: no gain beyond noise (p ≥ 0.06); claim check Granite 6/8 right, 3/23 wrong; Mellum 7/8, 6/23 | `PROMPT_FIXES_RESULTS` |
| ClaimWorker v1 vs v2 (token cap) | Test 2b + Test 2, 3 passes incl. restart | wrong credited 18 → 2 (Granite); p95 13.50 → 5.68 s; 132/132 identical after restart | `CLAIM_WORKER_RESULTS` |
| Held-out SWE-QA, greedy | 450 answers | right accepted 74/150 (49%), wrong credited 95/300 (32%); max turn 3.31 s | `HELDOUT_RESULTS` |
| Fair scoring | 150 right answers | only 30 provable from the shown code; whole accepted 27/30 of those | `HELDOUT_RESULTS` |
| Focused variants | held-out 450 | whole 49/32, focus 39/23 (more cautious, p = 0.0007 / 0.0001), focus_strict 52/27 (wrong-credit gain p = 0.079) | `PHASE3B_FOCUSED_CLAIMS` |
| Iteration 1: probabilities, 8 models | practice 450, 2,636 calls/model | gap at 20% cap: GLM +29.3, Granite 3B +28.6, Ministral 14B +25.2, Qwen 9B +23.5, Seed-Coder +22.5, OLMo +20.4, Granite 8B +17.4, Mellum infeasible | `ACCURACY_ITER1`, `ACCURACY_ITER2` |
| Rescored with provable objective | practice, 36 provable / 294 wrong | Qwen +71.4, Ministral +65.5, GLM +65.0, Granite 8B +64.3, Granite 3B +59.8 | `ACCURACY_ITER2` |
| Iteration 2 joint tune | SWE-QA practice + CoSQA practice, 20% cap, k ≤ 3 | GLM +35.7, Qwen +33.3, Granite 3B +31.2 | `ACCURACY_ITER2` §Freeze |
| **Final test (once)** | SWE-QA held-out + CoSQA test | wrong credited 95/300 → 24/300; provable right 27/30 → 16/30; CoSQA true 105/313, false 42/291, accuracy 59% | `runs/acc2/final-eval.md` |

Method details to cite: first-token probabilities summed over the plain and space-prefixed forms of `yes`, `no`, `cannot`; grid of thresholds 0.3–0.9, margins 0–0.4 or off, aggregation any_yes / strict majority / overlap-weighted majority over 1, 3 or 5 sentences; ties broken by fewer wrong credits, smaller k, no examples, whole prompt (`ACCURACY_ITER1`, `ACCURACY_ITER2`).

Notes on the selection, to state honestly:
- The iteration-2 plan named Granite 3B and GLM 4 9B as finalists. Qwen 3.5 9B was added as a third comparison because it led the rescored round-1 table.
- GLM beat Qwen by about 2.4 points, about one provable answer. Qwen credited half as many SWE-QA practice wrong answers (16 vs 32 of 294).
- The plan said to prefer Granite on a tie. GLM's 4.5-point lead over Granite was treated as not a tie.

### C5. Interview coverage and features

| Feature | Measurement | Record |
|---|---|---|
| General questions (Phase 3a) | interviews started 2/6 → 6/6; turns 4 → 24 on the same scripts; 8 languages covered by fixtures | `PHASE3A_GENERAL_QUESTIONS` |
| Ownership, design, job fit, claims, verdicts, ranking | 10 questions per candidate (5 understanding, 2 ownership, 2 design, 1 job fit); 215 evidence items validated across 8 official runs; candidate 03 SQL level 2; logtally 8-test claim verified; all public project verdicts Inconclusive under generic scripts; ranking permutation-invariant | `INTERVIEW_COVERAGE` |
| Review fixes F1–F7 | each independent test went from failing to passing (e.g. F3 0/6 → 6/6, F7 0/8 → 8/8) | `REVIEW_FIX_VERIFICATION` |
| Report presentation pilot | 7/7 harness exits zero; 0/4 demonstrated cases showed a direct source pointer in the console before the change | `REPORT_RESEARCH_AND_EXPERIMENTS` |
| Wording fairness | rule grader: hesitation mid-phrase, clipped phrasing, identifier typo and "gives back false" each turned a correct answer into unresolved; wrong return value and wrong order were not caught | `WORDING_FAIRNESS_RESEARCH` |

### C6. T4 release gates (official harness)

| Run | Config | Result |
|---|---|---|
| `ai-interviewer-adapter-granite` v1 | ClaimWorker via ModelInterviewer, Test 2b | 6/8, 2/23; max 2.07 s; VRAM 4.09 GB; child RAM 0.88 GB |
| `ai-interviewer-evaluator-draft` v2 | Phase 2, candidates 02, 03 | 4/4 turns; max 0.81 s; VRAM 4.36 GB; RSS 5.29 GB |
| `ai-interviewer-harness-all` v1 / v3 | 6 candidates, Granite | v1: 4/6 had no question; v3: 6/6 no problems, max 0.87 s, VRAM 4.37 GB |
| `ai-interviewer-harness-glm` v2 | 6 × 2 fresh processes, frozen GLM | 12/12 no problems; max 0.93 s; VRAM 6.33 GB; RSS 7.77 GB; replies identical |
| `ai-interviewer-final` v1 | same, call counter fixed | 12/12 no problems; all gates true; max 0.87 s; VRAM 6.33 GB; RSS 7.77 GB; setup 99 s |
| `ai-interviewer-final` v2 | repeat check that ignores only timings, paths, `.git/index` | 12/12 no problems; all gates true; max 0.92 s; VRAM 6.33 GB; RSS 7.78 GB; setup 97 s; all 6 "repeat identical" |

---

## D. Software tests

| Suite | Count over time | Command | Notes |
|---|---|---|---|
| Unit tests (`tests/test_*.py`) | 116 (Dec 21) → 119 → 123 → 129 → 135 (verdict fixes) → 155 (Phase 0) → 162 (Phase 3a) → 169 (Phase 3b) → 175 (iter 1) → 188 (coverage) → 195 (iter 2, final) | `python3 -m unittest discover -v` | includes `test_model_verdicts`, `test_claim_worker`, `test_model_adapter`, `test_general_questions`, `test_ownership`, `test_design_jobfit`, `test_verdicts`, `test_accuracy_iter1/2`, `test_independent_f1…f7` |
| Integration (Campus Eats) | 7 cases, 28 interviews per run | `python3 -m tests.run_cases vendor/starter-kit tests/campus_eats/oracle.py <fresh dir>` | independent oracle; equal replies across class and JSON Lines connections and both replays; passed on every release candidate |
| Official harness demo | — | `python3 -m harness run --class …` from `vendor/starter-kit` | Phase 0 baseline |
| Notebook FakeBackend smokes | per notebook | builder scripts in `tests/acc/`, `tests/heldout/`, `tests/claimworker/` | zero network attempts; tampered inputs rejected |
| Offline guard | every Kaggle run | `notebook-blocked-network.jsonl` | Internet Off from cell 1 |

---

## E. Research and literature (`AI_INTERVIEWER_PRIOR_ART_FINDINGS.md`, `AI_INTERVIEWER_REPORT_RESEARCH_AND_EXPERIMENTS.md`, `AI_INTERVIEWER_WORDING_FAIRNESS_RESEARCH.md`)

- Closest systems: Project Viva, InterviewOS, Open Interview, RepoCoach, CVQuest, CodeSubmit, UNSW automated oral assessment.
- Studies: Explain Your Code (oral scores correlated with GPA, 0.468, 210 students); Oral Exams for CS1 in the LLM era; Code-QA-Bench; SWE-QA; CodeRAG-Bench; RepoCoder; US OPM structured interviews; "The AI interviewer" (Nature Sci. Rep.); LLM-as-an-Interviewer; Promises and Perils of Mining GitHub; Stanford MOSS; ALCE; MT-Bench / Chatbot Arena; Reliability without Validity.
- Added on 27 December (`AI_INTERVIEWER_NIGHT_RESEARCH_2026-12-27.md`): judging with a reference and partly right answers (section 1), Git identity, rewritten history and trust in commits (1b, 9), ranking functions by calls (10), tools companies use and two studies on interviews (16).
- Report design: Mislevy evidence-centred design; OPM structured interviews; ALCE; Nielsen progressive disclosure; adaptive-interviewer replay.
- Wording fairness: delivery vs content; options compared were rules with normalisation, similarity and entailment, direct model grading, claim extraction and verification, rewriting, training or a reviewer. Claim extraction and verification is the route taken (C4).

---

## F. Labelling and statistics methods

- Blinded AI labelling: fresh subagents, neutral IDs, shuffled, answer kind hidden, told to open only their own input; agreement reported as Cohen's κ (Test 2b 0.61, held-out provable 0.84, practice provable 0.88).
- Intervals: 95% Wilson. Paired comparisons: exact two-sided sign test on discordant cases. SWE-QA wrong options share a question, so per-answer intervals are descriptive.
- Test-set discipline: held-out SWE-QA and CoSQA test opened only by `tests/acc/final_eval.py`, which refuses to run unless `CLAIM_CONFIG["frozen"]` is true and writes its report once (`runs/acc2/final-eval.md`). Test answer keys were never in notebook inputs.

---

## G. Failures, dead ends and corrections (each one is evidence)

1. Skeptic prompts: no reliable gain.
2. Single-call model verdicts: credited most wrong answers (Test 2, 2b); quote offsets guessed.
3. Uncapped claim check: p95 over the gate on long answers; fixed with a deterministic token cap.
4. Focus variant: more cautious, not more discriminating.
5. Top-two packing, raw-dot and Manhattan similarity: no gain over the current choices.
6. q8_0 KV cache and Q6_K: broke restart repeatability.
7. Kanana: failed start-call repeatability; OLMo: injection flips 71/80.
8. Tuning-set optimism: Test 2b (6/8, 2/23) overstated held-out performance (49%, 32%).
9. Practice-to-test drop: provable right acceptance 75% (practice) → 53% (test).
10. CoSQA practice close to chance for every model (≈ 25% vs 20%); test better (34% vs 14%).
11. Engineering slips: first Phase 2 T4 run had no scripts; harness-all v1 flagged by an over-strict coverage check; harness-glm v1 pushed with a syntax error; final v1 printed "repeat DIFFERS" because it compared raw bytes including timings and paths; one Kaggle download timed out and was retried.
12. Evaluation-only `tests/test2b/claim_check.py` still has the no-op escape map fixed in the runtime.

---

## H. Open items (not yet evidence)

- Human spot-check of AI labels (`runs/spot-check/spot-check.md`): needed before citing any AI-drafted label as ground truth.
- Verdicts beyond Inconclusive have been shown only on fixtures, not on the public candidates (the scripts use generic answers).
- Ranking weights (1, ½, 0) are policy values with no adjudicated pairs.
- Retrieval packed-recall target (97%) is unmet; integrated C5 not promoted.
- Submission approval by Samyak.
