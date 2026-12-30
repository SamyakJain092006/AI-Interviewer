# Candidate reporting research and experiment plan

**4 December 2026 · Design and baseline audit**

The candidate report should help someone make two different decisions. Between questions, the interviewer decides which remaining question is worth spending time on. After the interview, the reader decides what the evidence supports about contribution, technical competence and fit. A polished summary can satisfy neither if it hides missing coverage or relies on citations that do not support the claim.

The strongest candidate design so far is an evidence-linked report paired with a live display of **what changed this turn and which important gap remains**. It is a hypothesis. This document compares the alternatives, records what the fixture audit actually established, and defines the experiments that can change the choice.

Related designs: [Report and live coverage](https://chatgpt.com/library?file_id=libfile_9c46a094ea94819189ff3d44f752c314&account_id=personal) and [Grader and verifier](https://chatgpt.com/library?file_id=libfile_0891a1bf7f688191880b128252295571&account_id=personal).

## What the literature changes

| Source | Transfer to the hackathon | What remains to test |
| --- | --- | --- |
| Mislevy et al., evidence-centered assessment design | Start from the claim we want to establish, identify what observations would support it, and choose a task that elicits those observations. This motivates a record linking claim, question, observed answer and evidence. [ETS report](https://www.ets.org/research/policy_research_reports/publications/report/2003/hsgs.html) | Whether claim-level links make software interview judgments more useful and accurate. Use the same rubric for the comparison. |
| U.S. OPM structured interviews | Stable job competencies and common scoring standards are a useful comparison against unconstrained adaptive questioning. Our project questions vary by repository, so standardize the criterion and anchors and vary the probe. [OPM guide](https://www.opm.gov/policy-data-oversight/assessment-and-selection/structured-interviews/) | Whether adaptation covers equally important requirements within the same budget. This guide cannot validate our interviewer or ranking. |
| Gao et al., ALCE | Measure factual correctness and citation quality independently of fluency. A visible citation can still be irrelevant. Check support and completeness at claim level. [EMNLP paper](https://aclanthology.org/2023.emnlp-main.398/) | Repository and conversation evidence have different roles, so reviewers must assess the pair and the scoped inference. ALCE studies generated text with citations. |
| Nielsen, progressive disclosure | Show the small set of information needed for the current decision and make supporting detail available. In the official console, visible note text is the main place to expose late-breaking evidence and gaps. [NN/G article](https://www.nngroup.com/articles/progressive-disclosure/) | Whether concise coverage plus one priority gap helps readers locate the right detail. A text console has different affordances from a layered GUI. |
| Adaptive AI interviewer study | Use fixed-question replay to compare follow-up quality while holding the preceding answer constant. Use a separate interactive test to measure the cumulative effect of question choices. [Scientific Reports study](https://www.nature.com/articles/s41598-026-46517-7) | The study's setting is semi-structured psychological interviewing. It gives us a method, while software assessment still needs its own labels, tasks and outcome measures. |

## Comparable approaches

Hold the candidate, actual turns, graded findings, repository snapshot and official JSON format fixed in the rendering experiment. A grader change must never be bundled into a presentation comparison.

| Approach | What it offers | Limitation or risk | Decision |
| --- | --- | --- | --- |
| A. Official starter console with conventional field summaries | Compatibility, a familiar format, and an exact empirical baseline. | In the audit it showed counts in place of evidence locations. The reference adapter's notes did not tell the interviewer which job requirement to probe next. | Keep as control. |
| B. Transcript-first review | Full chronology, including the exact answer and any self-correction. Useful to audit a disputed claim. | Reading several turns to reconstruct coverage costs time. An unrelated early statement can be mistaken for current evidence. | Compare as audit-first control. Retain transcript as drill-down in any design. |
| C. Short model-written narrative | Potentially smooth summary, cohesive reading and small visible footprint. | Can erase distinctions between untested and weak, introduce a new inference, or vary across replays. It adds a model dependency to report. | Compare in development only against a fixed evidence ledger. Require proof of semantic fidelity and exact replay before considering adoption. |
| D. Fixed competency checklist with evidence pointers | Direct comparison across candidates. Shows what is open and handles missing levels explicitly. A deterministic renderer is straightforward. | A long checklist repeats stable items each turn. It identifies an open requirement but may leave the human to choose which one matters now. | Leading simple candidate for the final report and live baseline. |
| E. Evidence-led final report with live changes and one priority gap | Keeps D's complete final report while making the live view show what this turn added, what remains unresolved, and why the proposed next question matters. | Can overemphasize recent events or steer the interviewer to the wrong gap if the planner is miscalibrated. The full coverage remains available through notes, including high-priority untested requirements. | Main hypothesis. Separate the live rendering experiment from the planner experiment. |
| F. Probability-based information gain for choosing the next probe | Explicitly values a question when plausible answers would change a decision. Can serve as an ablation against fixed priorities. | Requires calibrated outcome probabilities and an agreed utility function. Proxies from model confidence can turn uncertainty into false precision. Extra inference may increase latency. | Research option. Compare a deterministic decision-change approximation before investing in a probability model. |

### Candidate idea for review

A **decision-changing question** is one whose plausible answers could change an important current conclusion. Derive this without asking the model for a probability. For each reviewed question, annotate a small set of rubric-relevant outcomes and map them to consequences. For example, whether an answer would establish a must-have, resolve a material contradiction, or leave the evidence state unchanged. Show one sentence explaining the consequence.

The proposal combines established assessment ideas with our bounded interview and scoped attribution constraints. Any novelty claim needs a closer prior-art comparison. This idea awaits Samyak's approval before prototyping. The approach should be dropped if it yields no measurable improvement over a stable coverage checklist or makes interviewing less fair.

## Pilot already executed

Audited the seven existing Campus Eats runs made through the official harness with the fixture-driven reference adapter. Re-rendered each saved final report and live notes using the official console's own show_report and show_notes functions. Compared visible text with structured results and checked the paired copilot and AI-only transcripts. This was a deterministic feature audit with existing data.

| Observation | Measured result |
| --- | --- |
| Official harness result | 7 of 7 exit codes were zero. |
| Job fit field coverage | 7 of 7 reports contained all six JD entries. This establishes field presence only. |
| Cases with a demonstrated understanding level | 4 of 7. Each of these contained source evidence in the structured report. |
| Direct PaymentService.java source pointer visible in console report or notes for the four demonstrated cases | 0 of 4. |
| Exact actual question visible in console notes or final report | 7 of 7. The reference adapter's note already mentions it. That gives reviewers turn context. Coverage and evidentiary support remain separate checks. |
| Same question and same answer in the copilot and AI-only control | Equal final report objects for the tested pair. |

The audit identifies a real display gap despite successful protocol validation. It measures neither reading speed nor the accuracy of a real local model. The seven cases are variants from one fixture family and cannot establish generalization, fairness, or the relative utility of approaches B–F.

## Experiments that decide the design

### E1. Report and live-note presentation

Use independently labeled snapshots from different repository families. Include one-turn evidence, a late correction, a skipped must-have, multiple projects, a wrong-but-valid citation and differing evidence completeness. Assemble identical graded findings for all variants. Randomize and counterbalance variant order across reviewers. Where cases are repeated, use matched cases with equal difficulty to limit learning effects. Expose the same official artifact and transcript access when measuring findability.

- Compare A, C, D and E using identical accepted findings. B is an audit comparator. Compare C with D at a comparable visible reading length. Compare D with E at the same question budget and with identical proposed next questions for this test.
- Ask reviewers to identify the scoped verdict, point to the evidence, distinguish untested from weak, select the most valuable next topic and explain the reason. Score against independent expected answers. Log time to first correct answer and navigation effort. Report timeouts and error rates alongside medians.
- Primary metrics are correctness of decision interpretation, correctness of coverage interpretation, and time to locate evidence. Record completion, evidence access and reader confidence as secondary measures. A faster layout that increases mistaken authorship or missed must-have gaps fails.
- Use a small exploratory study first and report all denominators. Reviewers should be independent of the variant author where feasible. If the sample is small or effects vary across repository families, keep the uncertainty visible and gather further evidence. A preference score alone cannot decide the render design.

### E2. Follow-up choice under a fixed budget

First run paired, fixed-prefix replay. Give each policy the same actual question, answer, coverage and permitted repository snippets. Independently pre-label a set of acceptable next probes, including an option to stop when appropriate. Compare a fixed competency order, the existing unresolved-gap policy, and the proposed decision-changing policy only after approval.

Then run a question-aware simulated responder with author, scoped contributor, code reader and ambiguous-provenance cases, plus a reviewed human subset. Use the same rubric, same context budget, same model and at most ten actual turns. Compare coverage of must-haves, supported conclusions gained per asked turn, repeated probes, early-stop quality, unsafe determinations and latency. Cases where several probes could help should allow more than one acceptable answer. A fixed turn-index script is only valid when the actual question matches its intended topic.

### E3. Evidence quality and replay

Compare plain pointers, short cited statements, and an audit trail containing the exact answer quote and code. Check whether a human can resolve the source quickly and whether the citation actually supports the candidate-specific statement. Independently check required claim coverage and misleading extra claims. Replay each frozen proposal in fresh processes, compare complete structured outputs, and treat a difference as a failure. Include incorrect valid line numbers, correct technical explanation with unproven authorship, and ignored embedded directions with the existing separate integrity policy.

## Decision rule and project record

1. Disqualify variants that break the official schema, omit projects or job requirements, invent evidence, accept unsupported penalties, or introduce replay variance. Apply existing performance gates to the shipped entry point.
2. Require the workflow's evidence support and correctness targets before using readability results to promote a design. Compare errors by family and reviewer. Report paired differences and uncertainty when defensible. Do not pick thresholds after seeing locked results.
3. Among qualifying designs, prefer faster correct retrieval of the verdict, evidence and important unresolved gaps, with a reproducible improvement on the comparable baseline. If the improvement is inconclusive, ship the simpler evidence-linked checklist and retain the experimental variant for review.
4. Record each method, scope, dated hypothesis, artifact digest, seed manifest, observed failures, decision and reason in the architecture decision log. Keep the research artifacts separate from the entrant-authored hackathon documents.
