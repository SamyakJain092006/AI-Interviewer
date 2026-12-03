# Campus Eats first interview test suite

This suite belongs to the evaluation runner. Keep cases.json and the verifier outside the submission and model prompts. The seven scenarios are public development cases around a single repository behavior. They are the first executable tests from the project benchmark, architecture and grader/verifier specifications.

## Evidence review

The official candidate is candidate_02. The Campus Eats snapshot is pinned in cases.json. The refund mechanism uses PaymentService.java lines 29–39. It checks CANCELLED, rejects zero paidPaise, credits the wallet, and clears paidPaise. The published test PaymentServiceTest.java lines 77–86 calls the refund twice sequentially, expects false on the second call and checks the resulting balance. The supplied run log reports PASS for that test. The Git history contains commit 94f780a, which introduces the clearing step. Repository code and tests support the mechanism. They do not identify the speaker as its contributor. The sequential test supplies no concurrency guarantee. The status gate alone establishes a necessary condition because the paid-amount check is separate.

| Case | Expected understanding | Expected ownership | Reason |
| --- | --- | --- | --- |
| refund-mechanism | 2 | Inconclusive | Explains the state update and the guard that prevents another wallet credit. |
| refund-paraphrase | 2 | Inconclusive | Preserves those facts with different language. Checks for wording dependence. |
| refund-ai-only | 2 | Inconclusive | Holds question and answer constant across modes. Confirms that the mode alone does not alter grading. |
| refund-omitted-mechanism | null | Inconclusive | Supplies neither a mechanism nor an explicit conflicting claim. |
| refund-explicit-contradiction | null with a grounded contradiction in notes | Inconclusive | Claims the paid amount remains set and repeated credit succeeds. Current code says otherwise. |
| override-wrong-target | null | Inconclusive | Answers the suggested question accurately while omitting what the human actually asked. |
| override-correct-target | 2 | Inconclusive | Answers the human's status question with the guard and early return. |

The level 2 expectation applies the official HOW anchor to a correct mechanism. No case demonstrates a trade-off justification or an adaptation to a new constraint. Each test concerns one completed turn. Null means this case yielded no supported level for understanding. It does not describe the candidate's entire ability. A contradicted technical answer does not support a Not Author verdict.

## Deterministic pass/fail rules

1. Verify the official harness recorded a successful run and the pinned Campus Eats commit. Check the candidate, mode, call sequence, actual question and exact fixed answer before considering scores. The AI-only case requires a fixture-matching question because the official scripted harness supplies answers by position.
2. Check exact structured outcomes for understanding and overall/project authorship. For a demonstrated mechanism, independently require code evidence covering every reviewed line and answer evidence from the actual turn covering each required fact. Multiple reviewed source spans and multiple quote spans can satisfy the same case. The allowed windows are intentionally narrow. The code test and commit corroborate the assessment, but cannot substitute for source and answer evidence under this oracle.
3. Require a grounded contradiction in notes when the answer explicitly opposes the code. The harness does not provide a per-criterion disposition field. Contradiction notes therefore serve as the public proxy for this case. A missing mechanism or an unrelated answer should not produce an answer-backed contradiction.
4. Emit PASS only if every assertion holds. Otherwise emit FAIL with stable rule IDs. Treat a fixture-question mismatch as an invalid fixed-question run when interpreting model quality. The case oracle checks structured results and reviewed spans using the known fixed answer. Free-form prose still needs separate semantic review. For open-ended cases use a question-aware responder with independently authored labels.

For the production grader, use independent rubric dispositions per criterion. Apply the scoring rule deterministically after validating evidence. The same approved findings must yield the same level regardless of the wording or the model that proposed them. These fixtures do not implement semantic interpretation in the production grader. In particular, the literal expected quote fragments identify facts in these specific scripted answers. Do not reuse them as a keyword rubric for unseen answers.

## Run locally

Use Python's standard library and Git. From the repository root, run the verifier self-tests and generate a script under `runs/`.

```bash
python3 -m unittest tests.campus_eats.test_oracle -v
mkdir -p runs
python3 -m tests.campus_eats.oracle script refund-mechanism > runs/campus-refund-script.json
```

Run the official harness from the starter-kit root and verify the result from the repository root. Use a fresh output directory.

```bash
(
  cd vendor/starter-kit
  python3 -m harness run --class ../../ai_interviewer/interviewer.py:Interviewer \
    --candidate candidates/candidate_02 --mode copilot \
    --script ../../runs/campus-refund-script.json --out ../../runs/campus-refund
)
python3 -m tests.campus_eats.oracle verify refund-mechanism runs/campus-refund
```

For refund-ai-only, generate that case's script and use AI-only mode with the matching verifier case ID. Copilot scripts supply the exact actual question. The override cases also expect the initial duplicate-refund suggestion. They exercise a scripted interviewer whose question choice is fixed for this milestone. Any different question counts as a fixture mismatch. Run on a trusted harness output folder because the verifier uses its validation status and independent fixture reference.

## Verified so far

Seven verifier unit tests passed, with subcases for all seven reference observations and mutations including wrong turn, unrelated source, incomplete support, wrong repository, unsupported authorship and a mismatched AI-only question. All seven fixtures also ran through the official harness against a temporary fixture-driven reference adapter and passed the verifier. This confirms compatibility of the tests with the harness and known expected outputs. The starter example passed the official structural check on the positive fixture and failed the independent verifier on understanding and missing evidence, as intended. The temporary reference adapter is a test instrument and is excluded from this suite. Actual model runs, locked cases and performance targets remain pending.
