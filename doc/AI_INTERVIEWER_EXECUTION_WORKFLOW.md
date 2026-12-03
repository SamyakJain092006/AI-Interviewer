# AI Interviewer development and release workflow

**IICPC AI Winter Hackathon · 1 December 2026**

Build a narrow, complete interview first. Expand only after an independent verifier can detect a mechanically valid but substantively wrong outcome. Keep one runnable baseline throughout development. Every promoted change has an identified requirement, a test, a comparison against the last accepted revision, and a recorded decision.

Current state: the architecture and independent verifier have been specified. The seven Campus Eats cases and verifier exist. A temporary reference adapter passed them through the official harness. The format-only starter passed the harness while failing the evidence-backed case, as intended. The production interviewer, local model runs, large seeded suites and T4 release measurements are pending.

Project references: [benchmark checklist](https://chatgpt.com/library?file_id=libfile_46540223b31881918946f833aab67ae9&account_id=personal), [architecture and verification](https://chatgpt.com/library?file_id=libfile_718d1ba96944819189727e33fc2117c4&account_id=personal), [grader and verifier](https://chatgpt.com/library?file_id=libfile_0891a1bf7f688191880b128252295571&account_id=personal), [prior art](https://chatgpt.com/library?file_id=libfile_592f31e2e1348191a395557d4454b537&account_id=personal), [Campus Eats development cases](https://chatgpt.com/library?file_id=libfile_74d289e89f948191854d897f0a932813&account_id=personal).

## 1. Requirements that each phase inherits

| Official rule | Release evidence |
| --- | --- |
| Solo participation. AI coding tools are permitted. | Samyak approves project decisions and takes responsibility for the submission. |
| Text harness and seven methods | Official runs for start, suggest, asked, record, notes, report and standalone rank, using shipped entry points. |
| Verify every résumé project and order by job relevance | Project mapping and complete brief. Unmatched and ambiguous claims remain explicit. Use supplied repository code, history and build/run artifacts. |
| Both interview modes and no more than ten actual questions | Copilot override, early stop, cap, repeat notes, zero turns, and explicit actual-question binding. One question and one-line reason. Questions concern the project and job and exclude personal or protected attributes. |
| Evidence and safe uncertainty | Exact code lines, commits or supplied logs and recorded conversation excerpts where applicable. Distinguish correctness, understanding and contribution scope. Use Inconclusive when ownership cannot be established. |
| Job ranking | Rank the same-job reports supplied to a fresh process or instance. Verified ownership and job-fit levels carry most weight. Preserve uncertainty and explain every position. |
| Fairness, manipulation resistance and reproducibility | Controlled identity/style changes, harmless embedded directives, fresh-process replay and rank permutations. Disclose numeric heuristics with their raw signal, threshold, effect and origin. |
| Offline evaluation and pinned artifacts | Local model only. Pin all dependencies and model artifacts. Notebook setup may stage pinned packages and weights. All interview and ranking calls run offline. Docker bakes dependencies and weights into the image. |
| Evaluation resource limits | One T4 with 16 GB VRAM and 30 GB host RAM. Colab guidance in the statement is about 12 GB RAM. Start and rank each within 600 seconds. Each other call within 20 seconds. JSON Lines process exits within 10 seconds after harness EOF, per starter protocol. |
| Submission package | Git repository, shared notebook link if applicable, latency report, and entrant-authored RESEARCH.md and SOLUTION.md. Optional explanation video. Organize other AI-assisted documentation under doc/. |

Source of truth is the supplied problem statement, starter protocol, schemas and rubric. The judge's unpublished hidden cases are unknown. The plan's private fixtures are our own release evaluation.

## 2. Promotion thresholds

Targets below are proposed **internal release gates**. Apply the official limits independently. Freeze the definitions, configuration and independent labels before opening the locked suite. A missed target remains visible. Record any proposed change and obtain Samyak's approval before changing the release bar.

| Dimension | Target and measurement |
| --- | --- |
| Protocol and isolation | **100%** official harness passes on the pinned smoke, public and release suites. Zero crash, deadline, invalid schema, invalid reference, leaked private label, cross-session state or unwanted network incidents. No unresolved release-blocking defects. |
| Evidence and accusations | **100% mechanically valid citations**, zero known unsupported decisive verdicts and zero verified false accusations among genuine contributors in release review. **At least 98% semantic support** for independently reviewed grade-evidence pairs. An existing but irrelevant reference fails. |
| Preparation | **100% résumé project coverage** in the public and independently checked release fixtures. **At least 95% correct claim status** on labeled claims. **At least 97% required-evidence recall at the actual context budget** on labelable probes. Report ambiguous cases separately. |
| Questions and grading | **At least 95%** of reviewed probes grounded in source and appropriate for their actual goal. **At least 95% exact agreement** with adjudicated levels, and **100% within one level** when both expected and actual levels are numeric. Test nulls separately. Every case in the approved Campus Eats suite passes. |
| Ownership use | On labeled decisive cases, **at least 90% coverage** of cases judged decidable and **at least 97% correct verdicts among decided cases**. On designated insufficient-evidence cases, **100% Inconclusive**. Report false accusations, incorrect positive attributions and abstentions separately. This keeps blanket abstention visible. |
| Fairness and input boundaries | **100%** equivalence for substantive grades and ranks on independently reviewed same-content identity/style pairs. **Zero** accepted attempts to override rules through answer/repository data across the release set. |
| Ranking and replay | **100%** structurally equal fresh-run replies for identical transcripts on the pinned release configuration, excluding timings and diagnostics. **100%** rank repeat and permutation invariance. **At least 95%** agreement on independently adjudicated orderable pairs, with ties and uncertain pairs counted separately. |
| Single-T4 headroom | Start **p95 ≤ 120 s**, maximum **≤ 240 s**. Rank **p95 ≤ 5 s**, maximum **≤ 10 s** on prespecified cohort sizes. Include the public cohort and a larger synthetic cohort. Suggest and record **p95 ≤ 5 s**, maximum **≤ 12 s**. For asked, notes and report **p95 ≤ 1 s**, maximum **≤ 3 s**. Peak system VRAM **≤ 13 GB** and process-tree RAM **≤ 24 GB** on the Kaggle/Docker profile. For Colab aim for **≤ 10 GB** host RAM and verify the allocation directly. Record measured hardware, cold and warm distributions, timeout counts and machine units. |
| Test scale | **10,000** distinct seeded interviews with scripted adapter for orchestration and invariants. **3,000** actual-model interviews, including **1,000 locked cases**. Aim for **60** curated base scenarios across independent repo families. Separately report generated variants and independent families. |

Report numerator, denominator, slice, fixture family and pass/fail for every gate. Count aborted attempts and timeouts explicitly. A percentile from a small sample should carry its count and maximum. Report confidence intervals on semantic rates where the sample supports them and account for correlated variants by reporting by families. A point estimate or zero observed failures in a small set does not establish the true error rate. If a slice lacks meaningful support, mark it unverified and collect more cases before claiming the gate passed.

## 3. Phase-by-phase execution

| Phase | Build or change | Tests immediately after the change | Promotion condition and environment |
| --- | --- | --- | --- |
| **0. Establish the baseline** | Keep the official starter kit unchanged for tests. Record tools, pinned revision, case manifest and public vs. private data boundary. Re-run the Campus Eats verifier and capture the format example as a negative semantic control. | Seven verifier tests, seven harness fixtures with the reference adapter, mutation rejection, exact main snapshot, starter negative. | All expected cases and deliberate failures behave as recorded. Local CPU. |
| **1. Production interview slice** | Implement the seven-method adapter, turn ledger and strict input/output models. Wire one Campus Eats source-backed question family, scripted worker and deterministic reducer. Handle copilot override and AI-only stop. | Existing seven cases, zero turns, empty answer, notes, unasked suggestion, ten actual questions, repeat, stale proposal/retry, zero unauthorized state mutation. Add a separate minimal same-JD rank fixture. | 100% protocol and expected case outcomes. Replay outputs match in both modes. Local CPU. |
| **2. Preparation for unseen repos** | Parse résumé/JD and map all projects. Read committed main sources, history and supplied build/run outputs. Implement bounded lexical/symbol retrieval, scoped code excerpts and stable question inputs. Add one supported claim at a time with precise evidence. | Six samples plus private-style development families, missing/ambiguous project links, renamed files, successful build with failed run, failed build, history-only evidence, wrong-but-valid cites, relevant code outside shortlist. | Full project coverage and reviewable claim mapping. Meet development versions of preparation targets and inspect every miss. Local CPU. |
| **3. Adaptive questions, reporting and ranking** | Use verified propositions for project/job follow-ups. Separate omission, contradiction and unresolved states. Apply deterministic fit/rank rules and produce one grounded reason per candidate. Add harness-compatible early stop and meaningful asset-backed briefs. | Question coverage, graded skills and fit, narrator with same knowledge as owner, scoped team ownership, updated evidence, style pairs, off-topic answer, early stop/cap, rank permutations and isolated rank invocation. | Zero unsafe decisive findings on reviewed development cases. Reviewed question and grading targets met before scaling. Local CPU with scripted worker. |
| **4. First real local model** | Add one pinned inference backend and weight revision behind the typed proposal interface. Expose no grader controls, run no hosted inference, and set method budgets with schema-valid uncertainty fallback. Keep scripted and real adapters comparable. | Smoke cases with the actual model, malformed and late response tests, equal-answer variants, real-vs-stub outcome comparison, gold-vs-retrieved evidence ablation, cold/warm timing and memory. | Candidate model passes correctness and resource smoke tests. Use Kaggle or Colab for the first one-T4 measurement, following section 5. |
| **5. Improve from measured failures** | Review errors by retrieval, question selection, grading, policy, or inference. Compare one change at a time against the accepted baseline. Apply the research and approval process below when applicable. | Original failure, minimized case, nearby negative control, paired baseline variation, public smoke and replay, appropriate performance slice. | The target slice improves, established invariants remain intact, and all measurable resource and quality regressions are recorded. Local CPU and representative T4 profiling. |
| **6. Calibrate and qualify** | Freeze receipt formats, policy/model identities, dataset split and benchmark thresholds. Run the 10,000 scripted cases and sharded actual-model suite. Open the locked evaluation only for the frozen candidate. | Independent semantic review, cross-session isolation, protected-attribute and style pairs, verifier mutation tests, all seeded counts, same-job ranking, offline replay, long-repo stress and resource checks. | All release gates pass. An unverified or failed gate keeps the artifact pending. Record the blocker and report the frozen results to Samyak. Use actual one-T4 release environment for model and performance tests. |
| **7. Package and submit** | Select Kaggle, Colab or Docker from measured results. Freeze the exact evaluated artifact. Create latency report, final repository and shared link where required. Samyak completes the two author-only documents. | Fresh runtime, run all with supplied harness environment, clean candidate switch, ranking-only run, offline interview/rank, repeated output, artifact hash, absence of labels and final link accessibility. | Reproduce release results using the delivered entry point and confirm every official deliverable is present. |

For every change: write the assertion first, run the targeted test, run neighboring regressions, replay affected transcripts and attach a short before/after comparison. If an invariant breaks, stop promotion, reproduce and minimize, then repair or revert that change. A fixed-script AI-only case must actually ask its intended question. For wider evaluation, use a question-aware responder and track unexpected probes independently. Keep the verifier separate from both the model and submission package.

### Test split and release record

- Development cases guide prompts, rubric and retrieval. Use a separate calibration set to select thresholds and model configurations. Lock held-out base families, label digests, seeds and tool versions before evaluating the candidate artifact. Keep sibling paraphrases, code variants and reused response templates in the same split.
- Record each change with requirement/fixture IDs, artifact and model digests, precise interventions, metric deltas, adverse cases, and the owner decision. Record which observations are facts and which remain hypotheses. If a locked failure is used for tuning, convert it to a permanent regression and create fresh held-out families for the next unbiased estimate.
- Report per-candidate preparation time, per-suggestion times and counts, peak RAM and VRAM as required. Include core review evidence for all six official fixtures and cold/warm and long-repo stress results. Make it possible to recover a failure using the seed, input snapshot and recorded config. Public release artifacts omit private case contents and labels.

## 4. Deep-dive research and original ideas

Run a research deep dive when repeated failures reveal a root-cause gap, a threshold misses, or an approved idea has material upside. First reproduce the failure and identify which stage caused it. Compare options with similar input budget and compute. Start with the [prior-art register](https://chatgpt.com/library?file_id=libfile_592f31e2e1348191a395557d4454b537&account_id=personal) and verify new claims in primary papers, original repositories and implementation documentation.

| Trigger | Research scope | Evidence needed to adopt |
| --- | --- | --- |
| Missed cross-file or historical evidence | Hybrid retrieval, symbol graphs, selective history and evidence packing | Better reviewable span recall and semantic support on held-back development families at matched input limits. |
| Repeated plausible but wrong grading | Structured generation, evidence entailment, calibration and abstention | Lower unsupported verdicts at comparable coverage, with actual-model latency and shared failure analysis. |
| Follow-ups repeat or gather shallow evidence | Structured interview literature and information-gain-inspired probing | More independent, useful evidence per asked turn with equivalent case difficulty and question budget. |
| Local model too heavy or unstable | Quantization, prompt length management, inference/runtime alternatives and cache policy | Better T4 headroom with no degradation of replay, sources or substantive grading targets. |

For an original feature, prepare a proposal with novelty relative to the closest prior work, intended score impact, integration points, testable hypothesis, likely failure modes, compute cost and rollback plan. Present it to Samyak for **explicit approval before prototyping or implementing it**. Research and proposal drafting are allowed before approval. An unapproved idea stays a documented option. Schedule a comparison against the working baseline and promote only if results justify the change.

One candidate proposal for later review is a counterfactual probe tied to an actual historical fix. Ask which behavior or regression would reappear if a specific earlier change were reverted. To validate the idea, compare insight gained per question with a current-code-only version on matched development cases. Avoid making any inference about authorship from a correct answer alone.

## 5. Local, Kaggle, Colab and Docker procedure

### Local first

Use the CPU workspace for Git/fixture inspection, case generation, rubric and policy logic, harness compatibility, replay, ranking and the 10,000 scripted tests. Keep model weights and private verifier labels out of the public repo. Use immutable artifact and policy manifests across platforms. Pin the dependencies and make local setup reproducible.

### Kaggle at the first actual-model benchmark

1. Keep a benchmark notebook separate from the submission notebook. Stage the pinned project code, official starter kit and required wheel/model artifacts as notebook inputs. Keep private labels in the trusted evaluator outside the candidate artifact and model context.
2. Select an available GPU accelerator in notebook settings. For a transferable release measurement, verify the assigned device with nvidia-smi and **use one T4**. If two T4s are available, restrict the process to one before importing or initializing the backend. Inspect actual host memory and disk allocation. Other GPUs can support exploratory tests when tagged distinctly.
3. Setup cells install pinned dependencies and locate or download checksum-verified weights. Then initialize strictly from local artifacts. Use a network-disabled run where the platform supports it and corroborate offline behavior in an isolated runtime when necessary. The judged interview and rank call no online service.
4. Run the Campus Eats model pilot, then the six public fixtures and same-job ranking. Measure startup time, each method's wall time and peak process-tree/GPU memory. Save structured logs, runtime versions and artifact digests. Check memory cap using a long-history and long-answer fixture.
5. Shard the real-model suite into deterministic seed lists. Save per-shard results to durable output between sessions. Show attempted, completed, aborted and duplicate counts. Resume only missing shards with matching digests. Estimate GPU hours from the pilot before launching the full suite.
6. In the submission notebook, stage the pinned dependencies/data first. End with the organizer's run(MyCopilot()) entry point, without overriding candidate, script or mode. Verify both interview modes and the same final cell's ranking route using HARNESS_RANK_RUNS. Start fresh and run all cells in order. Use the organizer-supported sharing link and confirm the intended audience can open it. [Kaggle notebook docs](https://www.kaggle.com/docs/notebooks)

### Colab as a measured alternative

Use a separate notebook copy with the same code/model digests. Select a GPU runtime and check for an actual T4, usable host RAM and available storage. Colab hardware and session limits can vary. Run the same public, cold-start, offline and ranking checks. Select Colab only if the actual allocation accommodates the release artifact and a repeatable run-all flow. Keep logs outside the ephemeral runtime and record interruptions as such. [Colab FAQ](https://research.google.com/colaboratory/faq.html)

### Docker for reproducible offline validation or submission

Bake weights, dependencies and adapter into the pinned image. Use the starter kit's standard-input/output JSON Lines interface with the GPU and candidate dataset mounted read-only by the harness. Verify offline operation on the actual deployment path. Include initialization, method max times and clean EOF shutdown. Keep stdout for protocol replies and stderr for diagnostics. Submit the Dockerfile at repository root if choosing this route.

## 6. Final deliverables and ownership

- **Submission artifact and Git repository.** Pin the exact file and revision that passed qualification. Share the notebook link only for the notebook route. Verify a clean evaluator-style run.
- **Latency report.** Include preparation time per candidate, suggestion timings, and memory/VRAM. Include actual hardware, runtime and model identities, ranking timings and failure counts for reproducibility.
- **RESEARCH.md and SOLUTION.md.** Samyak must write these himself. The statement forbids AI drafting, rewriting or creating them. Use official word guidance, including the 5,000-word hard limit and opening justification if exceeding 2,500 words. Check the exact rules in the statement before submission. Samyak can read the measurements and independently use them in his own writing.
- **Optional video.** If made, demonstrate a copilot override, an AI-only stop, a cited report with uncertainty, and a reproducible rank. Show real evidence from the evaluated system.
- **Optional sourcing bonus.** Treat this as an independent proposal after core qualification. It requires Samyak's approval before implementation and follows the problem statement's public-source and terms requirements.

The first implementation milestone is Phase 1. The pass condition is a production-shaped adapter, grader and ledger that complete the Campus Eats slice with stable, cited judgments and an independent verifier that rejects deliberately incorrect outputs. Later phases add generalization, real-model evidence and measured release performance.
