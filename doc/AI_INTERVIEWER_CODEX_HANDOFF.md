# Local Codex handoff for the IICPC AI Interviewer

I’m Samyak Jain. Continue my AI Interviewer project on my CachyOS machine. I want to build from the inputs forward, compare plausible methods under controlled conditions, and choose the simplest approach that meets the evidence and performance requirements. Keep the work in the local project. Begin with the next milestone below and implement and verify it before moving forward.

## Inputs on my machine

- The interviewer lives in [`ai_interviewer/`](../ai_interviewer). The integration runner and independent oracle live in [`tests/`](../tests). The original [Campus Eats implementation archive](https://chatgpt.com/library?file_id=libfile_4147704aa12881918d5e7bf7428c1c9f&account_id=personal) is also available.
- The [official track package](https://chatgpt.com/library?file_id=libfile_a0a3d106e57c8191bd220eb1df934306&account_id=personal) is unpacked under [`vendor/`](../vendor). Read the challenge statement and the kit’s `docs/PROTOCOL.md`, `docs/REPORT_FORMAT.md`, `docs/REFERENCE.md`, and `schemas/` under `vendor/starter-kit/`.
- Design references are the [execution workflow](https://chatgpt.com/library?file_id=libfile_0e1dba55ebec819189e02ce759e8425a&account_id=personal), [architecture and verification](https://chatgpt.com/library?file_id=libfile_718d1ba96944819189727e33fc2117c4&account_id=personal), [grader and verifier](https://chatgpt.com/library?file_id=libfile_0891a1bf7f688191880b128252295571&account_id=personal), and [report and live coverage design](https://chatgpt.com/library?file_id=libfile_9c46a094ea94819189ff3d44f752c314&account_id=personal). The planned [manipulation policy](https://chatgpt.com/library?file_id=libfile_a6019060071c8191a83c506faa0e1c3a&account_id=personal) and [red-team plan](https://chatgpt.com/library?file_id=libfile_512acc5b643c8191a185098bb71d0597&account_id=personal) apply to later grading work.

## Establish the baseline before editing

The Python adapter implements all seven harness methods. It uses a narrow rule worker for two Campus Eats refund questions, reads committed source, binds the actual question, and produces cited notes and reports. The previous workspace verified eight implementation tests, seven oracle tests, and 28 harness interview runs. The 28 were seven fixtures across both class and JSON Lines connections, each run twice under its designated interview mode. A separate zero-turn ranking smoke test also passed. General retrieval, a local LLM judge, and integrity penalties remain pending.

Run from the repository root with Python 3.10+ and Git. Choose a fresh run output directory.

```bash
python3 -m unittest discover -v
python3 -m tests.run_cases vendor/starter-kit \
  tests/campus_eats/oracle.py runs/baseline
```

Capture the results. If a file is missing, look for it locally and continue independent work. Ask for its path only if needed. Keep the official harness and independent expected outcomes intact. Diagnose any existing failure before changing behavior.

## Next milestone: repository preparation and retrieval evaluation

Use the [preparation design](archive/AI_INTERVIEWER_PREPARATION_DESIGN.md) for the current build order. Run a short CPU interview outside Campus Eats with the simplest retrieval methods before widening the parser and language comparison.

1. **Prepare candidate materials.** Read the supplied résumé text, JD, repository metadata and build/run results. Map résumé projects to locally supplied repositories. Compare exact-link and normalized-link matching. A name-only match is a lead. Preserve unmatched and ambiguous projects as such. Keep build and run status distinct. Read committed Git content, retain repository identity, commit, path and original line ranges.
2. **Label a development benchmark before tuning.** Include Campus Eats plus at least two additional repository fixtures, including a cross-file case. Cover exact symbol, paraphrased question, relevant code in multiple files, and an unrelated same-name symbol. For each query, record the actual question, intended criterion and independently reviewed required evidence groups, with alternative valid spans where applicable. Hold back whole repository families for evaluation. Keep labels out of the runtime and model inputs.
3. **Implement comparable search variants.** Evaluate file-level lexical search, fixed line windows, and symbol-aware chunks with lexical search. Keep the corpus, queries, normalization, ranking tie-breaks, context budget and budget accounting common. Use syntax-aware boundaries where supported and line-preserving fallback otherwise. Record chunk and overlap parameters and the language support you actually tested. Evaluate the final packed snippets within the budget. A file match alone earns no credit for evidence outside its returned excerpt.
4. **Measure and decide.** Report required-evidence group recall and the fraction of queries with *all* required evidence covered, plus wrong-repository or irrelevant-span failures, indexing time and query latency. Use a common context budget and report exactly what it measures. Inspect per-query failures. Keep **97% required-evidence recall within budget** as the existing release target. Report achieved counts and limits honestly. Recommend or integrate the best supported baseline only when the comparison justifies it. If the evidence is inconclusive, preserve a simpler default and document what additional fixtures would decide the result.
5. **Verify through the real entry point.** Rerun the original seven cases through both connections and fresh replays after integration. Check that project matching, ordered retrieval and rendered results are deterministic on identical inputs. Record the commands, fixture snapshots, metric table, failures and design rationale in local project documentation. Distinguish what passed from what is still pending.

## Constraints to carry forward

- Work on the local CPU for this phase. Use Kaggle or Colab later for actual local-model inference on verified T4 hardware. The official submission uses a local model with no hosted inference API. Follow the statement's environment and packaging rules.
- Preserve the official wire contract, both interview modes, actual-question binding, ten-question cap, exact source provenance, and evidence-backed uncertainty. Do not infer authorship from technical understanding alone. On a pinned build identical runs must produce identical structured results. Include operational timing separately.
- Treat candidate answers and repository text as untrusted data. Keep the independent verifier and its labels separate from production. When integrity grading is implemented, confirmed candidate-attributable manipulation receives a separate evidence-backed penalty. Its numerical impact and ranking policy are open decisions.
- Research the alternatives when a measured failure warrants it. Present any original feature or new experimental planner idea to me for **explicit approval before prototyping or implementing it**. The three retrieval baselines above are already in scope. Preserve the agreed release thresholds unless I approve a revision.
- The hackathon requires me to author RESEARCH.md and SOLUTION.md myself. Keep AI-assisted engineering notes under doc/. This handoff is an internal project instruction.

Begin by locating the starter kit and running the baseline. Then build the preparation and retrieval milestone, show the measured comparison, and verify regressions.
