# AI Interviewer candidate report and live coverage

**Design analysis · 4 December 2026**

Use one evidence ledger for two reading moments. During the interview, the copilot should show **what was covered, what the answer established, and what question would resolve the most important remaining gap**. At the end, the report should show **the candidate's scoped ownership verdict, demonstrated skills and job fit, limits of coverage, and evidence for each decision**. Deriving both views from the same committed findings keeps them consistent.

This design extends the [architecture and verification specification](https://chatgpt.com/library?file_id=libfile_718d1ba96944819189727e33fc2117c4&account_id=personal) and [grader and verifier specification](https://chatgpt.com/library?file_id=libfile_0891a1bf7f688191880b128252295571&account_id=personal). It is a proposal for implementation and review.

## 1. Official contract and presentation implications

The statement calls the hybrid workflow **copilot mode**. In AI-only mode the interviewer selects and asks the next question and ends the interview within the same ten-question budget. Both modes use the same report format and evidence rules.

| Official output | Required content | Presentation decision |
| --- | --- | --- |
| report.verdict and report.evidence | Overall Author, Not Author or Inconclusive, with evidence. | Display the exact verdict first. Explain the scope of the claim and why the available evidence supports the decision. |
| report.summary | Short interviewer summary. Explain null levels as insufficiently covered or asked but below Level 1. | Lead with scope, strongest supported finding and the decision-relevant gap. Group remaining null reasons compactly by area and requirement. |
| report.projects | Every project in the brief, with name, repo or null, verdict and evidence. | Preserve brief order and identity. Include the claimed scope in the explanation when relevant. A missing repository, a failing build and an unasked question are distinct conditions. |
| report.skills | Ownership, understanding and design reasoning, each with level and evidence. | Render the level with its short meaning. Keep ownership skill and the attribution verdict distinct. |
| report.job_fit | One concrete requirement per entry, including null where appropriate, with evidence. | Preserve the JD's order and track must-have versus nice-to-have. Assess each requirement independently. A shared answer supports several entries only when its substance covers each one. |
| report.heuristics | Every numeric heuristic with name, raw value, threshold, verdict or effect and source. | Keep these available in an audit section. Describe the actual decision rule and origin. Avoid invented confidence values. Use an empty array when none apply. |
| record.assessment, record.follow_up and record.evidence | Immediate feedback and nullable follow-up. Evidence is optional in the schema. | Say what was demonstrated, what remains unclear and why. Attach evidence to substantive findings. A follow-up preview does not consume a question. |
| notes.verified, notes.contradicted and notes.unclear | All three arrays at all times. Each note has text and an evidence array. | Encode a compact coverage line and priority gap in official note text so the interviewer can use the existing console. Attach evidence to claims and use an empty array only where the format permits it. |
| suggest.question and suggest.reason | One plain-text question and one-line reason, or a null question at a valid stop. | State what the next probe would resolve. Preserve the actual question boundary if the human overrides it. |

Official levels are **1 What**, **2 How**, **3 Why**, **4 Extend or adapt**. Null is a distinct state. A numeric level or decisive verdict needs evidence. Attach the actual conversation excerpt and relevant repository evidence for scored interview findings. A pre-interview project fact can be grounded in the available artifacts. Evidence references retain their official types and fields.

The starter console visibly prints the summary, note text, project verdicts, skill levels, requirement levels and heuristic records. Several sections show **evidence counts** rather than full evidence items. The proposed design therefore puts compact human-readable pointers such as “Turn 2, PaymentService.java 33–38” in visible text and keeps exact typed references in report.json and transcript.json. The core design relies on the official fields. Schema extras may be ignored by the console. A richer export would be optional and requires approval before prototyping.

## 2. Live view and adaptive interview

Each committed finding carries its project or claim scope, actual turn, criterion, rubric area and applicable job requirement IDs, judgment, admitted evidence, and any superseded finding. Derive coverage at the granularity of **project claim**, **skill area**, and **JD requirement**. Store the original transcript separately from the active evidence state.

| Live state | Meaning | Interview action |
| --- | --- | --- |
| Untested | No completed answer on a question targeting this criterion. | Probe if important. Never infer weakness from missing coverage. |
| Tested, no demonstrated level | The actual question covered the criterion and the answer supplied too little relevant content to establish Level 1. | Clarify if one focused follow-up could help. Keep level null. |
| Tested, evidence unavailable | The question tested the criterion, but canonical evidence is missing, conflicting or unusable. | Seek a narrower answerable question or mark the limit. Do not convert a system evidence gap into a candidate failure. |
| Demonstrated | The evidence supports a rubric anchor. | Move to another priority or test a deeper anchor when the role warrants it. |
| Contradicted or unresolved | There is a grounded conflicting assertion, or disagreement that cannot yet be resolved. | Distinguish a concrete contradiction from uncertainty. Clarify consequential contradictions before attributing work. |

A completed turn is admitted once. The budget consumes an actual asked question even if the answer is blank. A suggestion shown and skipped consumes no turn and earns no coverage. A pending question can consume budget while still contributing no demonstrated evidence. An interviewer override is assessed against the question they actually asked. Incidental answers expand another requirement only when there is explicit evidence for it. A correction may supersede an earlier finding while the audit history remains intact.

### What the interviewer sees between questions

- **Coverage at a glance.** Turns used and remaining, the strongest demonstrated area, and the most important untested or unresolved must-have requirement. Show all four official assessment areas through compact grouped notes when useful. Avoid duplicating the full transcript.
- **Latest change.** A short finding with a precise evidence pointer. Explain whether the new answer demonstrated a skill, resolved a contradiction or left a gap.
- **One proposed next move.** Prioritize a consequential unresolved attribution or role-critical gap before polishing a well-covered area. A useful probe targets an actual repository behavior or trade-off. Explain the intended distinction in the reason. Tie-break through the existing deterministic policy and respect the ten-turn cap.
- **Current notes.** Keep verified findings concise. Put actual evidence conflicts under contradicted, and group untested, too shallow and evidence unavailable items under unclear with explicit language. Notes are a read-only projection. Calling notes repeatedly cannot affect the next question or remaining budget.

For copilot, the human can ask a different question and see the coverage update from that actual turn. In AI-only mode, stop when the existing stop policy finds no material addressable gap or when the budget is exhausted. The report should make residual gaps visible after either stop condition.

## 3. Final report reading order

1. **Decision.** Open with the exact overall ownership verdict and a short explanation of the strongest supported claim and its scope. Explain mixed project outcomes in words. A refuted feature assertion alone cannot establish that a person did not author a project.
2. **Strength and remaining gap.** Give the most useful supported skill finding and the biggest missing role-relevant signal. Keep the short summary scan-friendly as the default. Add compact grouped lines if needed to distinguish null causes. Completeness outranks a hard word cap.
3. **Project outcomes.** Keep one row per brief project. Cite the key code, commit, build artifact or answer evidence appropriate to the actual claim. Distinguish understanding a component, having contributed to it, and owning the whole project.
4. **Skills and job fit.** Show the three cross-project skill levels and every concrete JD requirement. State the strongest supported level, evidence scope and any null explanation. A partial demonstration of a broad Java requirement may leave collections and exceptions untested. The report must not silently generalize beyond the part observed.
5. **Concerns and audit.** Include materially unresolved contradictions and confirmed integrity findings if relevant. Use minimally necessary evidence pointers. Publish heuristic details in the official field. Preserve the independent penalty policy and its distinction from technical competence and authorship. The deduction schedule and effect on ranking are awaiting approval. [Manipulation policy](https://chatgpt.com/library?file_id=libfile_a6019060071c8191a83c506faa0e1c3a&account_id=personal)

Ranking should work from the structured reports and JD in a fresh process. Use stable requirement identity and official evidence. Avoid scoring the summary's tone, the résumé length or the number of projects. A later interviewer should see which ranking rationale depends on uncertain attribution or missing coverage.

## 4. Walkthrough using Campus Eats

This is a hypothetical one-turn interview built on the reviewed refund fixture, not an assessment of the supplied candidate. The job lists Java, object-oriented programming, REST and testing as must-haves, and Git in a team and SQL as nice-to-haves.

**Question actually asked:** What prevents a second sequential refund on the same cancelled order?

**Candidate answer:** “The first refund credits the wallet and sets paidPaise to zero. The next call sees zero and returns false before crediting it again.”

| View | Example content |
| --- | --- |
| Immediate assessment | Demonstrated how the second call is blocked. The first refund clears paidPaise and the zero check prevents another credit. Turn 1, PaymentService.java 33–38. |
| Live coverage | 1 of 10 questions used. Understanding Level 2 on the refund path. Contribution scope and design trade-offs remain untested. REST and testing are still open must-haves. |
| Next possible probe | What does testRefundOnlyOnce establish about repeated refund calls? This checks the role's testing requirement using the actual repository test. |
| Final summary if stopped here | Inconclusive. The candidate explained the sequential refund guard at Level 2 (Turn 1, PaymentService.java 33–38). The exchange did not establish contribution scope. Design reasoning and most role requirements were untested. The Java answer covered a narrow code path. |
| Projects | Campus Eats is Inconclusive on authorship. Splitkar is also Inconclusive because it was untested in this interview. Both remain in the structured report. |
| Skill levels | Understanding 2. Ownership and design reasoning null because this question did not test them. |
| Job fit | Six entries. Java has partial coverage and remains null in this illustrative outcome because the broad concrete criterion was not sufficiently tested. Object-oriented programming, REST, testing, Git in a team, and SQL are null and untested. |
| Evidence and heuristic audit | The understanding finding cites the exact Turn 1 answer and the code span. PaymentServiceTest.java lines 77–86 corroborate sequential behavior. Any claim about concurrent safety remains unsupported by that test. No heuristic entries are illustrated. |

The testing follow-up can be suggested without reporting testing as already demonstrated. If it is skipped or replaced, the next coverage update follows the actual turn. The example leaves both project verdicts unresolved while still giving the interviewer a clear technical signal.

## 5. Deterministic implementation and acceptance

Generate all three views from accepted findings with deterministic templates. Pin the rubric, policy and render ordering. The model proposes scoped technical findings during record. The renderer consumes only accepted structured data and uses minimal exact quotes. Keep unsigned metadata, timings and diagnostics out of compared report content. Identical transcripts on the pinned build should yield structurally identical feedback, notes, report and ranking. CI should compare structured values, including the text shown by the human-facing fields.

| Check | Release expectation |
| --- | --- |
| Official completeness | Both modes yield schema-valid reports. Every project in the brief, all three skills, every JD requirement, all applied numeric heuristics and all required evidence are present. |
| Live-to-final consistency | The displayed tested status matches actual completed turns. Latest accepted corrections appear in both live notes and final output. The independent verifier catches stale or invented findings. |
| Zero turns, blank answers and early stop | Report explicitly identifies untested areas. No fabricated score or decisive verdict. Verify cap and pending budget separately from demonstrated coverage. |
| Override and multidimensional coverage | Give no credit solely for a skipped suggestion. Verify one turn can support more than one requirement when each has a reviewed evidence pair. |
| Meaning of uncertainty | Test an unasked area, an asked weak answer, missing source, explicit contradiction, and unresolved attribution. Meaning remains distinct in visible text even where the wire level is null. |
| Traceability | 100% mechanically valid references. Independent reviewers check claim support. Include valid but irrelevant citations, wrong-turn excerpts and inaccurate summary/proof pairings. |
| Readability | In a small controlled comparison with the starter-style output, ask reviewers to find the overall verdict, one supporting proof, what was tested, one unmet coverage need, and the next good question. Record answer accuracy, time to locate it and annotation disagreements. Choose the ordering that improves these tasks while preserving completeness. |
| Ranking | Same-JD, fresh-process ranking remains deterministic under permuted input. Identical structured evidence yields unchanged substantive results under equivalent candidate wording. |
| Integrity | A confirmed attributable incident has cited evidence and the approved consequence. Quoted or unattributed text incurs no penalty. Technical skill scores stay tied to rubric evidence. |

Start with the official console and existing Campus Eats fixture. Add a mixed-project same-job example, a short interview ending before a must-have is tested, and a copilot override with notes before and after. Compare summary-first versus a view that embeds more evidence in the visible text. Use the existing workflow for broader thresholds and report test counts. The design and examples are ready for review. A production renderer, readability study and end-to-end verification remain pending.
