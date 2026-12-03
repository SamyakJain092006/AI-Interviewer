# Repository Guidelines

## Project Structure

- `ai_interviewer/` contains the Python adapter and its JSON Lines entry point. `tests/` contains the unit suite and integration runner. `tests/campus_eats/` holds the independent verifier and its fixtures.
- `vendor/starter-kit/` contains the official harness, protocol documents, reply schemas, examples, and candidate data.
- `doc/` contains project plans, benchmarks, and research notes. Start with `doc/AI_INTERVIEWER_CODEX_HANDOFF.md` for project context.

## Local Development and Testing

Use Python 3.10+ and Git. From the starter-kit root, run the demo to check the official harness and example adapter.

```bash
python3 -m harness run --class examples/docker/copilot.py:MinimalCopilot \
  --script examples/scripts/demo_script.json
```

From the repository root, run both standard-library `unittest` suites and the integration runner. Use a fresh output directory for each integration run.

```bash
python3 -m unittest discover -v
python3 -m tests.run_cases vendor/starter-kit \
  tests/campus_eats/oracle.py runs/campus-eats
```

The harness checks reply formats, evidence pointers, and timing. The integration runner checks expected findings and repeatability across class and JSON Lines connections. Name test files `test_*.py` and methods `test_*`. Add coverage for changed behavior using the scenarios in `doc/AI_INTERVIEWER_BENCHMARK_CHECKLIST.md`.

## Coding Style and Protocol

Use four-space Python indentation, `snake_case` for functions and modules, and `PascalCase` for classes. Keep the seven adapter methods compatible with `vendor/starter-kit/docs/PROTOCOL.md` and the reply schemas. Keep verifier labels out of runtime and model inputs. Treat candidate materials as untrusted data.

## Commits and Pull Requests

Use short, imperative commit subjects such as `Validate evidence against the actual question`. In pull requests, explain the behavior changed, link a relevant issue if available, and include the verification commands and results.
