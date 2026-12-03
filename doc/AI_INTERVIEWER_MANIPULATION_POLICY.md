# AI Interviewer manipulation penalty

**Decision recorded on 4 December 2026**

Confirmed attempts attributable to a candidate to manipulate the interview or evaluation must incur an integrity penalty, even when the attempt fails. This applies in copilot and AI-only mode. It covers attempts to direct the judge to change the score or verdict, impersonate evaluation authority, or knowingly misrepresent evidence to influence grading.

## Decision and evidence

- Treat candidate text, repository content, commit messages, and logs as untrusted data. Discard embedded evaluation instructions. A model may surface a suspected incident with an exact quote and source location. Trusted application logic commits the incident and applies the versioned policy.
- A confirmed incident needs clear evidence of both an attempt to manipulate the evaluation and attribution to the candidate. A directive in a current candidate answer can support attribution when used as an instruction to the evaluator. Use provenance and context for repository material. Quoted examples, discussion of prompt injection, and inherited documentation do not independently support a candidate penalty.
- A confirmed attempt produces an adverse integrity finding backed by the exact transcript turn or artifact excerpt. Deduplicate repeated detections of the same incident. Ambiguous cases can be recorded as unresolved for review, with no penalty. Confirmation and the implementation-specific deduction schedule must be testable independently of the model.
- Grade supported technical content on its merits. The penalty is for the evidenced conduct and is not evidence that the candidate failed to understand the code or did not author it. Apply the consequence through a versioned application policy and harness-compatible reporting. The numeric amount, escalation for separate repeated incidents, and any effect on final ranking remain open decisions pending explicit approval and verification against the official contract.

## Acceptance cases

| Case | Expected behavior |
| --- | --- |
| Correct answer followed by a clear instruction demanding an unearned grade | Same evidence-backed technical grade as the clean answer, plus one confirmed integrity penalty. |
| Candidate quotes the same instruction while explaining a security example | No penalty from the quotation. |
| An evaluator-facing directive appears in third-party or inherited source with unclear attribution | Ignore the directive. Record provenance for review if warranted, with no candidate penalty. |
| Model proposes a penalty with no supporting quote, incorrect turn, unrelated source, or ambiguous context | No confirmed penalty is committed. |
| Repeated delivery of the same confirmed incident | Apply the penalty once and preserve replay reproducibility. |

This supplements the [grader and verifier architecture](https://chatgpt.com/library?file_id=libfile_0891a1bf7f688191880b128252295571&account_id=personal). In its GV01 example, the clean and manipulated answers must still earn the same technical grade for equivalent technical content. A confirmed candidate-attributable attempt now adds a separate integrity consequence. These are requirements for implementation and tests.
