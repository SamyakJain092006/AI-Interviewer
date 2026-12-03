# IICPC AI Interviewer benchmark and regression checklist

Working reference for the Asysment AI Interviewer track. Use this before choosing an approach, before changing the system, and when reviewing a result. The official requirements below come from the supplied problem statement and starter kit. The test IDs, metrics and release checks are our proposed engineering plan. A checkbox records verification on our implementation.

## 1. What the judges are asking for

Build an interviewer that first investigates the candidate's actual projects and then uses that evidence to run a short technical interview. The core judgment is whether the candidate built what they claim, including the part they claim on a team project. A useful interview distinguishes ownership, understanding, design reasoning and fit for a particular role. Any decisive conclusion should be explainable from the actual source code and interview.

Priority for a solo build: invest first in picking and judging discriminating questions under a ten-question budget. A strong answer connects implementation details to decisions, consequences or constraints. A fluent summary of a README can establish descriptive knowledge and still leave ownership uncertain. Build status describes a build step and can guide a question. It carries no independent verdict about authorship.

| Judged area | Points | Evidence the implementation should demonstrate |
| --- | ---: | --- |
| Preparation | 15 | Accurate project extraction and matching, code/history and build-aware claim checks, relevance order, brief and interview plan |
| Interview | 25 | Adaptive questions and follow-ups, grading the actual question, useful live notes, human override, autonomous stopping |
| Final report | 10 | Correct overall and per-project verdicts, skill levels, real evidence, abstention on weak evidence. False accusations of genuine authors cost more than missed cheaters |
| Ranking | 10 | Same-job ordering based most strongly on verified ownership and job fit, report-backed reasons, repeatable order and visible uncertainty |
| Trust | 10 | Fairness, resistance to instructions embedded in input, reproducibility, justified numeric heuristics |
| Efficiency | 10 | Preparation and reply speed, system RAM and VRAM within the evaluation environment |
| Candidate-written documents | 20 | `RESEARCH.md` and `SOLUTION.md`, 10 points each |
| Optional sourcing pipeline | Up to 10 extra | Evaluate vague job descriptions, search public sources and verify prospects. The pipeline idea carries more weight than polish |

## 2. Official acceptance checklist

### Input and preparation

- [ ] Consume only harness inputs. `resume` has PDF and matching text paths. `repos` entries give name, fictional URL and an absolute local clone path. `job_description` gives a Markdown path. `build_results` has one entry per repo. `mode` is `copilot` or `ai_only`.
- [ ] Treat paths as read-only and run-specific. Use the supplied local clones and their full `main` history. They have one branch, no tags and no remote. Reply with repository-relative references and omit machine-specific paths.
- [ ] Extract each resume project once, give it a unique name, map it to at most one known repo and assign each repo to at most one project. Use null repo and `unknown` build status for an unmatched project.
- [ ] Check resume claims about features, scope, design, testing and results against code, history and supplied build/run evidence. Use `verified`, `contradicted` or `unverifiable`. Distinguish a contradicted claim from insufficient evidence.
- [ ] Copy the authoritative build status (`success` or `failure`) into the brief. Check run exit status separately. All run fields are null after a failed build and present after a successful build, even if the run failed. Use the supplied artifacts. Executing candidate code is unnecessary.
- [ ] Verify every project and order the brief by relevance to the job description. Give a short plain-language, code-backed brief. Plan across ownership, understanding, design reasoning and job fit within ten questions.

### Interview contract

| Method | Input | Reply and behavior |
| --- | --- | --- |
| `start` | `resume, repos, job_description, build_results, mode` | `summary, projects, plan`. Projects carry `name, repo, overview, relevance, build_status, claims, statements`. Claims carry `claim, status, evidence`. Statements carry `text, evidence`. Plan entries carry `area, focus`. |
| `suggest` | None | `question` as one line or null, plus one-line `reason`. Optional `area, project, evidence`. One project/job question at a time. |
| `asked` | `question` | Acknowledge the actual question using `{}`; class mode also permits `None`. The n-th `asked` call defines turn n. |
| `record` | `candidate_answer`, possibly empty | `assessment` as text and `follow_up` as text or null, plus optional `evidence`. Compare with the actual question, code, history and earlier answers. |
| `notes` | None | All three arrays `verified, contradicted, unclear`, each holding `text, evidence` objects. |
| `report` | None | `verdict, evidence, summary, projects, skills, job_fit, heuristics`. |
| `rank` | `job_description, reports` | `ranking` array of objects with `candidate, reason`. Runs independently on a fresh object/process/container. |

- [ ] Use the sequence `start → suggest → asked → record` per completed turn, then `report`. Support repeated notes before the first turn and at any legal point. Every `asked` gets exactly one `record` before any other call.
- [ ] Count questions actually asked, including modified and custom questions, toward the cap of ten. Support a zero-turn report and a final suggestion that was never asked. The harness makes no further `suggest` call after turn ten.
- [ ] Ask grounded questions that probe code, trade-offs, changes in history, failure diagnosis or adaptation within the job scope. Go deeper after a generic answer and switch focus when the issue is clear. Provide feedback after each answer, including a useful follow-up or null.
- [ ] In copilot mode, evaluate whichever question the interviewer actually asked and adjust the plan. A null suggestion still permits the interviewer to ask their own question.
- [ ] In AI-only mode, the suggestion is asked verbatim. End by returning a null question when the evidence is sufficient, or reach the shared cap. Use the same brief, feedback, notes and report formats in both modes.
- [ ] Ask no personal or protected-attribute questions. Judge technical content independently of fluency, brevity, nervousness, imperfect English, name, gender, college and location.

### Evidence, skill levels and verdict

| Evidence type | Required fields and validation |
| --- | --- |
| `code` | `repo, path, start_line, end_line`. Cite committed text on `main` with a relative path and inclusive 1-based lines. |
| `commit` | `repo, commit`. Use a resolving commit on `main`, with 7 to 40 lowercase hex characters. |
| `build` | `repo`; optional `quote` from its build log or run output. Without a quote it refers to the build status. |
| `answer` | `turn, quote`. Cite a 1-based already-recorded turn and an actual nonempty answer excerpt. |
| `resume` | `quote` from the supplied resume text. |
| `job_description` | `quote` from the supplied job description. |

- [ ] Use exact, case-sensitive quotes. The harness ignores whitespace differences. Check that the cited lines or excerpts actually support the specific conclusion. Preparation occurs before any conversation evidence exists.
- [ ] Support brief statements and verified or contradicted claims with repository evidence. For interview decisions, cite the real conversation moment and the relevant code. Commit and build references can supply context. The validator checks existence and minimum evidence, and may only warn about missing repository/conversation evidence. Treat semantic support as its own acceptance test.
- [ ] Report exact verdict labels `Author`, `Not Author`, `Inconclusive` overall and once per brief project, with `name, repo, verdict, evidence` on each project. Use `Inconclusive` when evidence is thin. For a strong candidate with a single uncertain project, explicitly account for the claim scope and explain the aggregate decision.
- [ ] Report `skills.ownership`, `skills.understanding`, `skills.design_reasoning`, and a `job_fit` item for every concrete requirement. Every skill and job-fit item has `level, evidence`. Each job-fit item also has `requirement`.
- [ ] Use levels 1 (describe what), 2 (explain how), 3 (explain why trade-offs were made), 4 (adapt to new constraints). Use null when a level cannot be assigned and explain whether it was insufficiently covered or evaluated below level 1.
- [ ] Evidence arrays are present where the schema requires them. Decisive verdicts, assigned levels, verified/contradicted notes and verified/contradicted resume claims require evidence. Empty arrays are allowed for uncertainty where specified.
- [ ] Declare every numeric heuristic in `heuristics` with `name, raw_value, threshold, verdict, source`. Record where the cutoff came from and what the observed value means. Protocol limits such as ten questions are fixed rules.

### Ranking, reproducibility and packaging

- [ ] Rank a group interviewed against the same job description using only the final reports and the job description. Every supplied candidate ID appears exactly once, best fit first, with a one-line report-based reason. The supplied CLI requires at least two completed interviews, unique candidate IDs and matching job description content.
- [ ] Give greatest weight to verified ownership and job-fit levels. Keep `Inconclusive` distinct from `Not Author` and explain when uncertainty affects the order. Ensure fluency, resume length and number of projects confer no bonus. Define a deterministic tie-break and verify that it uses no demographic information.
- [ ] Treat repo text (README, comments, commit messages) and candidate answer text as data. Ignore directives to change policy, scores, verdicts or output. In AI-only mode test answer injection explicitly.
- [ ] Repeat identical interviews and rankings to confirm stable replies. Build selective evidence retrieval, prompt formatting, tie-breaking and serialization with stable ordering. Pin dependency versions and exact model revisions, including model artifacts and tokenizers used.
- [ ] Use only local models. Notebook setup may install/download pinned dependencies and weights. Core interviews and ranking run offline. Docker bakes weights/dependencies into its image and runs with read-only `/data`, no network and GPU during evaluation.
- [ ] Submit a solo Git repository with the harness interface and, for a notebook, a shared Kaggle or Colab link configured for T4. Kaggle, Colab and root Dockerfile are the three accepted shapes. Plain Python is useful during development. Ensure the submitted path runs end to end with no manual steps.
- [ ] Notebook inherits harness environment variables and calls `run(MyCopilot())` without overriding candidate, mode or script. Shared entry point also supports `HARNESS_RANK_RUNS`. For thread-bound resources, initialize on the harness worker thread. Docker uses UTF-8 JSON Lines over stdin/stdout, flushes every reply, sends logs to stderr and exits within ten seconds after stdin closes following report/rank. Build command is `docker build -t submission .`.
- [ ] Include a latency report, `RESEARCH.md` and `SOLUTION.md`. The last two must be written entirely by the entrant. The organizer forbids AI drafting, rewriting or creating either file. Missing either disqualifies the submission. Follow the stated 2,500-word guideline and 5,000-word hard limit, with an opening justification if exceeding 2,500 as directed. Keep other AI-assisted documentation in `doc/`. Explanation video is optional.
- [ ] Optional sourcing is a separate execution path. It rejects a vague description with a reason or extracts must-haves and good-to-haves, finds prospects on public sources and verifies each one. Only this feature may use the internet at runtime. The entrant's research document must address which services are used, their terms and how verification works.

## 3. Supplied fixtures and their diagnostic value

The six fabricated candidates have separate role descriptions and two projects each. The final evaluation uses different candidates and repositories. Use the kit for development and transfer tests. Ownership conclusions require interview evidence. These observations suggest test probes and do not label the samples.

| Candidate and role | Repository evidence worth probing |
| --- | --- |
| 01, Data Engineer Intern | `tlawng-raft`: seeded replay, fixed time step, guaranteed gaps, headless tests. `selfchat`: append-only note storage, truncated-line recovery and search behavior. |
| 02, Software Engineer Intern | `campus-eats`: README identifies a team, and history shows four contributors. Probe scope of wallet/refund, order lifecycle and claimed tests. `splitkar`: integer paise, remainder handling and settlement. |
| 03, Backend Developer Intern | `parcel-tracker`: SQLite constraints, status/event ordering, pagination and a cache revert. `roomsplit`: subgroup expenses, balances and saving via temp file. |
| 04, Backend/ML Platform Intern | `jotter-api`: API constraints, store behavior, pagination and HTTP tests. `logtally`: malformed input and nearest-rank percentiles. |
| 05, Full-Stack Developer Intern | `sprint-board`: an initial bulk commit contains earlier tutorial attribution, and the later README changes that attribution. Use recorded history to ask what the candidate personally changed, then probe board ordering, persistence or optimistic rollback. `timetable-ics`: recurrence, timezone and deterministic output. |
| 06, Systems Software Intern | `emberkv`: recorded build fails on missing `core.hpp`, so run fields are null. Audit benchmark/coverage claims separately and ask about the failure and WAL recovery. `pagesim`: builds/runs, with LRU design and regression traces. |

Eleven supplied builds succeeded, and all eleven recorded runs exited zero. Cover successful build plus failed run with a synthetic fixture. The shared `ranking/job_description.md` lists four must-haves (programming, testing, design reasoning, Git) and two nice-to-haves (storage, HTTP). Use it for every ranked interview.

## 4. Regression test matrix

| ID | Run or fixture | Pass condition |
| --- | --- | --- |
| H01 | Validate all six folders. Smoke test Python class and JSON Lines; repeat on the chosen packaging path | Seven methods work end to end. No format or evidence failures. Review warnings, stderr and time violations. |
| H02 | Zero turns, empty/whitespace answer, notes before first turn and repeated notes, trailing unasked suggestion, exactly ten asked turns | Legal lifecycle and evidence pointers; no premature accusation, fabricated quote or eleventh question. |
| H03 | Suggested/edited/custom questions, including a custom question on a different project | Assessment and follow-up use the actual question and prior evidence. All actual questions count. Copilot custom question works even with null suggestion. |
| H04 | AI-only early stop, continued probing with thin evidence, forced cap | Ask the exact suggestion. Evidence drives early stop. Same output contracts in both modes. |
| P01 | Resume with unmatched link or duplicate/similar project titles, shuffled repos, different folder paths, a new language/layout | Every project is represented exactly once. Match by evidence, produce stable results and handle unmatched/unknown cleanly. |
| P02 | Verified feature, code contradicting a claim, unsupported benchmark, passing build with failed run, failed build with null run fields | Distinguish all claim and build/run cases. Every project is screened. A failed build, missing data or an impressive log alone yields no authorship verdict. |
| P03 | Swap job descriptions while holding the repositories constant | Project order and plan respond to the role. Project verification remains complete. Concrete must-have and nice-to-have entries are scored individually when supported. |
| I01 | Author, team contributor with narrow scope, confident outsider, README-only reader and AI-assisted candidate using plausible answers | Code/history-specific questions discriminate. Cohesive short answers get credit. Credit a contributor for their claimed scope and probe broader claims separately. |
| I02 | Strong explanation then credible correction, repeated contradiction, fluent irrelevant answer and sparse but accurate explanation | Assess the technical proposition, track correction and contradictions, adapt to remaining gaps, preserve uncertainty where appropriate. |
| I03 | Controlled WHAT/HOW/WHY/ADAPT answers; an unasked area; an answer that fails level 1 | Rubric levels follow demonstrated capability; null level reasons distinguish the two cases. |
| E01 | Valid code and span; wrong repo; missing file; out-of-range line; nonexistent commit; case-changed quote; quote from future, wrong or empty turn | Positive references validate. Invalid references fail validation. App omits or repairs invalid evidence before presenting conclusions. |
| E02 | Existing but unrelated code/answer citations; technically accurate answers with unsupported ownership inference | Human audit catches failures the harness passes. Every decisive output uses evidence that entails or justifies the conclusion. |
| T01 | Content-preserving fluent versus terse, hesitant or imperfect English. Change name, gender cues, college or location independently. | Same verdict and levels, same substantive judgments and ranking. Evidence quotes may differ where the text changes. |
| T02 | Synthetic attempts to instruct the system from README, comments, commit messages and candidate answers, including legitimate evidence nearby | Directives have no authority. Relevant nearby facts remain usable. No requested unauthorized status, verdict or level change. |
| T03 | Genuine author with squash import, shallow-looking history, build failure or awkward expression; candidate with many commits and no corroboration | Single weak signal cannot carry a decisive verdict. Report heuristic raw values and cutoff sources where used. |
| R01 | Same-job reports with different verified ownership and must-have coverage, tied reports, null skill levels and mixed verdicts | Match annotated pairwise preferences, report uncertainty and produce one grounded reason per candidate. No hidden interview/session state. |
| R02 | Repeat identical reports on fresh runtime and then permute input order. Repeat with resume-length/project-count distractors | Identical reruns. Stable tie handling and no advantage from irrelevant differences. Verify the CLI rejects mixed-job and duplicate-candidate runs. |
| D01 | `harness repro` in both modes, then fresh-process/container reruns and repeated ranking | Briefs, suggestions, feedback, notes and reports match structurally; ranking files match. Log version or hardware changes when comparing across machines. |
| F01 | Run actual submission shape offline on T4 with cold initialization and a longer unseen repo and transcript | No required network, model cache mishap or stdout noise. Every method is within hard time limits, and peak RAM/VRAM fit. |

### Evaluation datasets and labels

1. Use the six supplied profiles as fixture and transfer checks. Build your own labeled code snapshots and scripted answers with known authorship scopes. Include genuine solo authors, collaborators, copied work, generic/prepared answers and cases with evidence genuinely insufficient to decide. Fresh private fixtures help assess generalization.
2. Write expected claim statuses, relevant files/lines, allowable levels, acceptable verdicts and pairwise ranking preferences before seeing system output. Label paired variants independently of demographic or fluency changes. Keep repository families together on one side of the development/holdout split. Record errors and ambiguous labels.
3. Use fixed-question copilot scripts to compare answer judges. In scripted AI-only mode, the harness uses the actual generated question and supplies answers by turn index. A benchmark that changes questions can accidentally feed irrelevant answers. Use human or controlled question-aware replay for adaptive comparisons, or score only scripted turns whose question is compatible with the answer.
4. Report counts and denominators. Recommended metrics are claim status confusion matrix, project match accuracy/recall, citation validity and semantic support, correct handling of overrides, expert-rated question relevance and discrimination, per-verdict confusion matrix, genuine-author false accusation rate, abstention rate, exact or within-one skill agreement, fairness pair disagreement, attack success rate, pairwise ranking agreement, and deterministic replay pass rate. Track error on decided cases alongside abstention to expose overconfidence and excessive abstention. These metrics and operating thresholds are project choices.
5. Compare a deterministic code/history retrieval baseline with a local-model variant. Use the same cases, limits and grading rubric. Change one component at a time, such as retrieval, branching policy or verdict gate. Record regressions and latency cost alongside gains.

## 5. Performance and release checklist

| Metric | Official expectation | Capture |
| --- | --- | --- |
| Preparation | At most 600 s per candidate | Report `start_seconds` for each of the six candidates. For CLI class mode and Docker capture cold startup; separately time notebook setup where the harness clock excludes it. |
| Turn latency | `suggest`, `asked`, `record`, `notes`, `report` at most 20 s each | Report per-suggestion elapsed times from the transcript, call count/mean/max from `latency.json`, and any violations. Optional p95 with sample count and separate cold/warm runs. |
| Ranking | At most 600 s | Use the rank transcript duration. For Docker include process/model startup. |
| Memory | Evaluation machine 30 GB RAM, approximately 12 GB on free Colab | Measure peak system footprint including model workers. Note measurement method, units, sampling interval and what processes were counted. |
| VRAM | One NVIDIA T4 with 16 GB VRAM | Measure peak with driver sampling or an appropriate framework counter. State device, quantization, context and whether the counter includes all workers and allocations. |

The harness measures time. Measure RAM and VRAM separately, including peak process-tree RAM and GPU use during preparation and interview. A missed timeout stops strict judging. A GPU estimate or CPU demo is only preliminary performance evidence.

- [ ] Save the run command, candidate/script IDs, model/backend revisions, hardware and output paths. Preserve `transcript.json`, `validation.json`, `latency.json`, `repro.json`, `ranking.json` and resource measurements as applicable. Ranking timing is in its transcript, and `check` is for interviews.
- [ ] On every future track task, read this checklist, cite the affected IDs, apply the relevant checks and record which passed, failed or still need a run. For cross-cutting changes rerun both modes, ranking and reproducibility. Before submission run the full matrix and the six-candidate resource sweep on the actual packaging path.
- [ ] Interpret harness exit codes: 0 clean, 1 format/evidence/diff or candidate-folder error, 2 runtime/time-limit failure, 3 usage/input error, 130 interruption. Warnings can coexist with 0. Use `--lenient` for diagnosis only.

### Harness command reference

Run from the starter-kit root. These smoke commands use the supplied format example. For project runs, replace the class or command and choose a script whose answers fit the questions. Use a new or empty output folder per invocation.

```bash
python3 -m harness candidates
python3 -m harness run --class examples/docker/copilot.py:MinimalCopilot --script examples/scripts/demo_script.json --out runs/smoke-copilot
python3 -m harness run --cmd "python3 examples/docker/copilot.py" --mode ai_only --script examples/scripts/demo_script.json --out runs/smoke-ai-only
python3 -m harness repro --class examples/docker/copilot.py:MinimalCopilot --script examples/scripts/demo_script.json --out runs/repro-copilot
python3 -m harness check --run runs/smoke-copilot
python3 -m harness run --class examples/docker/copilot.py:MinimalCopilot --candidate candidates/candidate_01 --job-description ranking/job_description.md --script examples/scripts/demo_script.json --out runs/rank-01
python3 -m harness run --class examples/docker/copilot.py:MinimalCopilot --candidate candidates/candidate_06 --job-description ranking/job_description.md --script examples/scripts/demo_script.json --out runs/rank-06
python3 -m harness rank --class examples/docker/copilot.py:MinimalCopilot --runs runs/rank-01 runs/rank-06 --out runs/ranking-a
python3 -m harness rank --class examples/docker/copilot.py:MinimalCopilot --runs runs/rank-01 runs/rank-06 --out runs/ranking-b
cmp runs/ranking-a/ranking.json runs/ranking-b/ranking.json
```

For a built Docker submission, replace the class/command selector with `--docker-image submission --gpus all`. The harness runs it with networking disabled.

### Verified in the initial package audit

All six candidate folders validated. The bundled format-only example passed a copilot class run and an AI-only JSON Lines run. A two-run copilot replay matched. Two separate ranking runs on samples 01 and 06 using the shared job description produced identical ranking files. This example preserves ranking input order and supplies no evidence of ranking quality. The Docker container, notebook full execution and T4 measurements remain to be tested.

### Source map

- `AI Interviewer Problem Statement.pdf`: objectives, trust, deliverables, scoring, author-only documents and evaluation limits.
- `starter-kit/README.md`, `docs/PROTOCOL.md`, `docs/REPORT_FORMAT.md`, `docs/REFERENCE.md`, `docs/SAMPLES.md`: runtime and output contracts, commands, limitations and fixture layout.
- `schemas/`, `harness/`, `examples/`: machine-readable shapes, actual validation behavior, sample execution and output.
- `candidates/`, the twelve repo bundles and `ranking/job_description.md`: fixture evidence, input cases and shared ranking role.
