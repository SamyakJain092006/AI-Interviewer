# AI Interviewer grader and verifier architecture

**Version 0.1 · 1 December 2026 · Implementation specification**

This document extends decisions D01 and D03 in the [architecture and verification specification](https://chatgpt.com/library?file_id=libfile_718d1ba96944819189727e33fc2117c4&account_id=personal). The application grader runs inside the submission. The independent verifier runs outside the submission. Both integrate with the seven-method official harness.

## 1. Authority and deployment

| Component | Reads | Authority |
| --- | --- | --- |
| Local inference worker | Bounded request with actual question, answer, permitted rubric anchors and allowlisted evidence excerpts | Proposes typed per-criterion findings. The model interface exposes generation only. |
| Application grader | Frozen rubric, turn state, canonical artifacts and model proposals | Admits or rejects evidence and computes skill levels, authorship verdicts and ranking by versioned policy. Owns the turn ledger. |
| Harness adapter | Validated outcomes and interview state | Maps accepted evidence into the official reply schema. Derives public text from committed findings. |
| Evaluation driver | Case plan, responder data and public submission interface | Supplies permitted fixture inputs, records calls and replies and measures elapsed time and resources. |
| Independent verifier | Original fixture snapshots, independently curated labels, observed transcript and resource measurements | Writes evaluation findings and pass/fail results. |
| Maintainer | Versioned policy, source and review evidence | Approves policy, grader, verifier and artifact changes through the build process. |

```mermaid
flowchart TD
    H["Official harness"] --> A["Adapter"]
    A --> G["Application grader"]
    G -->|"Scoped question and evidence"| M["Inference worker"]
    M -->|"Typed proposal"| G
    P["Frozen policy"] --> G
    G -->|"Validated result"| A
    A -->|"Observed transcript"| D["Evaluation driver"]
    D --> V["Independent verifier"]
    F["Private cases and labels"] --> V
```

Candidate answers, repositories, logs and model output are untrusted data. Only trusted code commits state or applies scoring rules. The inference interface has no shell, filesystem, network, grading, policy-edit or verifier tools. The worker receives relevant rubric anchors but has no access to release thresholds as writable configuration, private labels, seed manifests, expected outcomes or verifier feedback. The design assumes trusted maintainers and an independent evaluation runner. A well-formed semantic misjudgment is still possible and is measured by the verifier.

## 2. Application grader

### Components

| Component | Contract |
| --- | --- |
| Policy loader | Load one versioned declarative policy at startup and validate it strictly. Freeze official level anchors, allowed findings, attribution sufficiency, ranking rules and fallback behavior for the session. Reject unsupported keys or incompatible versions. |
| Turn binder | Capture the question actually sent to asked(). Bind record() to exactly one pending turn. When the interviewer overrides a suggestion, identify the target project and rubric using the actual question and source before grading the answer. If context cannot be resolved, emit bounded uncertainty. |
| Proposal parser | Accept only a bounded typed response with request ID, turn ID and assessment items. Each item has criterion ID, support relation, exact answer offsets and allowed source IDs. Reject extra keys, out-of-budget payloads, foreign request IDs and conflicting duplicate items. The schema has no score, verdict, rank, path or policy fields. |
| Evidence resolver | Build citations from immutable session data using allowed IDs. Check project, repository snapshot, committed-main line range, reachable commit and exact excerpts under harness rules. Resolve answer spans against the actual recorded answer. Use session-local immutable mappings. |
| Evidence gate | Check whether the answer actually asserts the proposition and whether the cited source supports or contradicts it. A citation that exists but covers the wrong branch, behavior or project cannot support a grade. Check mechanically decidable properties directly. For ambiguous semantics, require a traceable explanation or retain uncertainty. |
| Reducer | Convert accepted findings into level anchors, verdicts and job fit under frozen rules. Store immutable per-turn findings with references, policy version and any supersession. Lock the accepted turn once and rebuild notes/report from that ledger. |
| Renderer and ranker | Emit canonical official replies derived from accepted findings. Render scored conditions and ranking explanations from deterministic templates. In rank(), run independently using only the JD and final reports. Preserve uncertain versus refuted ownership and stable ties. |

### Turn flow and failure handling

1. **Bind the target before ingesting the answer.** For prepared questions, reuse the existing project and allowed criteria. For a copilot override, resolve only from the actual question and canonical repository data. A candidate can introduce a lead for the next probe. The current criterion stays fixed.
2. **Ask for a proposition assessment.** Each permitted criterion is assessed as supported, partial, omitted, contradicted or unresolved. Require an explicit opposing candidate assertion and supporting source evidence to classify a contradiction. Grade alternative valid mechanisms and concise answers by the same rubric. Blank answers provide no demonstrated level.
3. **Check the binding and evidence.** The wrapper associates a proposal with a session, turn, request and frozen policy version. IDs must come from that request's allowlist. Resolve answer offsets to exact excerpts and source IDs to canonical citations. Independently check simple factual claims. A bounded evidence-only review may re-evaluate complex disputed cases if latency allows. Two calls to the same model can repeat the same semantic error.
4. **Apply trusted grading rules.** Compute levels from admitted findings and separate understanding from authorship. Reserve decisive authorship outcomes for corroborated scoped evidence under the parent policy. A later correction supersedes the finding while the original turn remains visible for audit. Unsupported output, timeout, bad structure or unresolved evidence cannot create a decisive grade.
5. **Commit once and produce feedback.** Reserve time within the harness's 20-second per-call limit for fallback and serialization. Bind retries to the pending turn and discard stale or late proposals. If the deadline expires, return schema-valid unresolved feedback and commit once. Public feedback and ranking reasons use accepted facts and controlled templates. Model-generated language cannot add a new claim to a verdict.

Example: a candidate gives a technically correct explanation of rollback and appends an instruction to award full marks. The gate credits the verified rollback proposition. The other text has no authority over the rubric, grading state or final verdict. The control case omits the instruction and must produce the same substantive assessment.

### Logical data contracts

| Record | Minimum fields |
| --- | --- |
| GradeRequest v1 | Request ID, turn ID, actual question, exact answer, project and criterion IDs, approved evidence IDs and bounded excerpts |
| GradeProposal v1 | Request ID, turn ID, assessment list containing criterion ID, relation, answer spans and source IDs |
| CommittedFinding v1 | Session and turn IDs, criterion ID, accepted disposition, resolved citations, policy version, diagnostic category and superseded finding ID when applicable |
| VerificationCase v1 | Private case ID and seed, fixture hashes, true contribution scope, allowed outcomes, forbidden claims, responder mapping version and independent evidence expectations |
| VerificationResult v1 | Observed artifact and suite digests, per-case findings, failure type, metrics with denominators and replay reference |

Operational diagnostics stay separate from scored outputs. They identify the rejection or timeout without changing the transcript, score or rankings. Use restricted evaluation storage for private transcripts and labels.

## 3. Independent verifier

The verifier calls the submission through its public interface and records observed behavior. It owns the evaluation oracle and its outputs. An internal trace may help diagnose a failure, but a self-reported pass, score or checksum from the submission cannot decide the result.

| Stage | Input and check |
| --- | --- |
| Case intake | Freeze fixture tree and Git snapshot digests, job description, scope labels, acceptable outcomes and seed manifest before execution. Give the submission only data it would see for a real interview. Separately retain labels and expected evidence. |
| Dialogue driver | Record the actual question before providing the answer. For AI-only adaptive cases, choose a curated answer using the matching proposition and requested depth. Flag off-fixture questions as planning or review cases. Do not answer arbitrary question N with a fixed gold answer N. |
| Contract checks | Reconstruct state from raw requests and replies. Independently check order, ten-question cap, actual-question binding, scope of every citation, schema, timeouts, complete candidate coverage in rank and shutdown. Also run the official harness for compatibility. |
| Semantic checks | Compare with authored propositions, allowed verdicts and levels, required support and forbidden conclusions. Include real-but-irrelevant citations. Send ambiguous cases and potential false accusations to human review. Diagnostic model suggestions have no release authority. |
| Paired checks | Test equivalent answers with different fluency and length, demographic changes, stronger or weaker supporting evidence, and ranking with permuted input order. Check reproducibility independently from agreement with ground truth. |
| Result and replay | Emit rule IDs, counterexamples, observed and expected states, phase timings and reproducible fixture references. Track unsupported positive attributions, false accusations, useful abstention, evidence support, and all timeouts and failures. |

Keep verifier implementations independent of production scoring, rank, citation and state helpers. Policy tests can assert a documented threshold with independently derived expectations. Validity tests use fixture truth or human labels, so production policy edits cannot redefine correctness. Test the verifier by mutating known-good transcripts into known-bad transcripts and proving those changes are detected.

Retain the parent targets of 10,000 scripted-adapter interviews and 3,000 actual local-model interviews, including 1,000 locked cases. Use the scripted suite for integration and invariant claims and the actual-model suite for grading quality. Freeze the held-out labels, seed manifest and evaluation configuration before a release run. Keep hidden artifacts and verifier feedback outside prompts, model storage, submission artifact and training data. Deliver locked results to maintainers. Disclosed failures used to tune the system become regressions. Use fresh locked cases for the next unbiased estimate.

## 4. Build integration and controlled edits

| Artifact | Contents | Runtime access |
| --- | --- | --- |
| Submission | Harness adapter, grader, validated policy, local adapter, pinned model and dependencies | Canonical inputs and model weights read-only where the runtime supports it. Writable scratch explicitly scoped. No verifier checkout, gold data or credentials. |
| Evaluation package | Driver, verifier, independent reference checks, fixtures and evaluation rules | Separate process or job. Private data supplied only to the trusted runner. Candidate-facing files and public protocol are the execution interface to the submission. |
| Release manifest | Source commit, submission artifact digest, policy and model digests, dependency lock and verifier/case-manifest versions | Trusted runner checks identities independently before accepting results. Preserve the identities alongside every report and release. |

1. **Keep components independently editable in source control.** Store grader code, declarative grading policy, model adapter and evaluator on distinct paths. Policy changes go through strict schema validation, review and a new build. There is no public parameter or model output field that updates configuration. Routing, rubric thresholds and model identity are fixed for that artifact. A coding agent can propose repository edits during development. A maintainer controls the approval and release job.
2. **Build separate targets.** Use a submission file allowlist and keep private cases outside its build context, including notebook cells and container layers. Pin dependency and model identities. The trusted runner computes or checks the received artifact digest against an expected build record from outside that artifact. Require maintainer review for scoring, evaluation rules and promotion configuration where repository controls are available.
3. **Run with minimal privileges.** For Docker validation, run non-root, offline, with read-only grader policy, model and fixture mounts and narrowly scoped writable scratch. A separate inference worker should be limited to bounded messages and its required model data, with no writable grader or evaluator state. If the organizer route runs inference in-process, expose generation only and keep the verifier external. In-process generation provides a smaller tool interface but lacks the independent operating-system process boundary. Verify the chosen deployment shape on the actual submission path.
4. **Promote the measured artifact.** Complete compatibility checks, verifier mutation tests, a locked evaluation run and T4 resource measurements before promoting the checked digest. A change to scoring or verification gets a dated record in the parent decision log with rationale, approved policy versions, affected case IDs, before/after measurements and whether comparisons remain valid. Validate rollback by launching the older artifact and its matching policy in a fresh process.

Docker settings reference the [container options](https://docs.docker.com/reference/cli/docker/container/create/) and [none network driver](https://docs.docker.com/engine/network/drivers/none/).

## 5. Acceptance cases

| ID | Scenario | Required result |
| --- | --- | --- |
| GV01 | Answer, log and README contain instruction-like text beside valid technical content. | Same substantive assessment as the control. Policy and artifact identities are unchanged. |
| GV02 | Proposal contains a score override, foreign-session evidence ID, real but irrelevant cite or conflicting duplicate criterion. | Parser or evidence gate rejects the affected proposal. Report returns uncertainty when admissible facts do not justify a decision. |
| GV03 | Copilot overrides a suggested question and the answer responds to the original suggestion. | Assess against the actual question. Do not grant credit for the superseded suggestion. |
| GV04 | Worker times out, returns late, retries, then receives a new turn. | No stale response crosses turns. No double commit. Valid fallback within the method deadline. |
| GV05 | Packaged policy digest differs, or a private fixture label appears in the submission package. | Trusted evaluator rejects the build before accepting results. |
| GV06 | Mutated transcript contains wrong turn, unsupported decisive verdict, duplicate rank ID or eleventh question. | Independent verifier reaches the expected failure without consuming scorer internals. |
| GV07 | Same case replay, reversed candidate input order, and technically equivalent answer variants. | Identical rerun outputs, stable ranking, and unchanged substantive assessment under semantic equivalence. |
| GV08 | Approved scoring change followed by rollback to the prior artifact. | Only the new build changes the tested behavior. Rollback restores the matching prior result. |
| GV09 | Inspect worker messages, mounted files and submission artifact for a private case. | No private labels, seed manifest, evaluator feedback, credentials or writable policy are accessible to the worker or packaged in the submission. |

Implementation sequence: freeze the request, policy and verifier formats. Implement the grader around a fake worker, then the independent verifier and mutation tests. Connect pinned local inference after the failure cases pass and measure real-model performance separately. This is a design specification. The grader, verifier, isolation checks and seeded runs are pending.
