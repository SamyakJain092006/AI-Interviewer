# AI Interviewer

This offline Python slice implements the seven official methods and the JSON Lines entry point. It reads the committed refund method from Git, binds the actual question, asks a replaceable rule worker for a typed finding, checks its scope and exact quote, and records the outcome. Feedback, live notes and final reports read from that turn history. The separate Campus Eats verifier provides the expected outcomes. The adapter never loads its case file or labels.

The current worker recognizes two reviewed questions about the Campus Eats refund flow. It uses a narrow rule set for this development slice. General claim verification, semantic grading with a pinned local model, manipulation penalties and red-team testing are pending. Correct explanations demonstrate understanding. Ownership, design reasoning and job fit remain unassessed in this slice. A structurally valid model proposal will still need semantic checks when local inference is integrated.

The baseline ranker uses the documented provisional policy. The normalized must-have fit and the ownership contribution are added as exact rational values. Ownership contributes 1 for Author, 1/2 for Inconclusive or 0 for Not Author. Tie-breaks use must-have coverage, nice-to-have level contribution, then candidate ID. The values are a ranking convention rather than ownership probabilities. The same-JD validation is performed by the official harness when loading run directories.

## Project layout

- [`ai_interviewer/`](ai_interviewer/) contains the seven-method adapter and its JSON Lines entry point.
- [`tests/`](tests/) contains unit tests, the harness integration runner, and the [independent Campus Eats verifier and fixtures](tests/campus_eats/).
- [`vendor/starter-kit/`](vendor/starter-kit/) contains the official harness, schemas, examples, and fabricated candidates. The [problem statement](vendor/AI%20Interviewer%20Problem%20Statement.pdf) sits alongside it.
- [`doc/`](doc/) contains project plans, benchmarks, and research notes. Start with the [handoff](doc/AI_INTERVIEWER_CODEX_HANDOFF.md) for project context.

## Run locally

Use Python 3.10 or later and Git. Run these commands from the repository root. Choose a fresh path under `runs/` for each integration run.

```bash
python3 -m unittest discover -v
python3 -m tests.run_cases vendor/starter-kit \
  tests/campus_eats/oracle.py runs/campus-eats
```

The runner sends all seven cases through the official harness in class and JSON Lines modes. It replays each configuration twice, checks every run with the independent verifier, and compares emitted replies between connections. It stores logs and transcripts in the new run directory.

## Verified

- Eight implementation unit tests and seven independent verifier unit tests.
- Seven acceptance cases across two connections and two fresh runs each. All 28 harness runs pass and produce matching replies for identical inputs.
- Two zero-turn official harness runs on a shared JD, then a fresh ranking run in each connection with the inputs reversed. Ranking output was identical. The zero-turn reports provide a tie case, not a measure of ranking quality.
