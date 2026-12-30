# Phase 0 baseline, 2026-12-25

Local CPU, Python 3.14.10, Git 2.56.1. The official sample smoke runs used candidate 01 and the bundled demo. The independent Campus Eats integration used candidate 02, with expected outcomes applied by the oracle after each run. The case manifest SHA-256 is `df40500195e82522fa5985293cfb5c05ed38590eb8b913c560cbfc8da9e8e033`.

| Check | Observed result | Evidence |
| --- | --- | --- |
| `python3 -m unittest discover` | 155 passed in 11.503 s | [Unit log](../../runs/phase0-20261225-3cPoih/unit.log) |
| `python3 -m tests.run_cases vendor/starter-kit tests/campus_eats/oracle.py runs/phase0-20261225-3cPoih/integration` | 7/7 cases, 28/28 runs verified, replies equal across replays and connections | [Integration log](../../runs/phase0-20261225-3cPoih/integration.log) |
| Starter Kit demo with `--class examples/docker/copilot.py:MinimalCopilot` | Exit 0, three recorded turns | [Starter log](../../runs/phase0-20261225-3cPoih/starter-demo.log) |
| Adapter demo with `--class ../../ai_interviewer/interviewer.py:Interviewer` | Exit 0, zero turns | [Class log](../../runs/phase0-20261225-3cPoih/adapter-class.log) |
| Adapter demo with `--cmd 'python3 ../../ai_interviewer/interviewer.py'` | Exit 0, zero turns, reply payloads equal to class mode | [JSON Lines log](../../runs/phase0-20261225-3cPoih/adapter-jsonl-file.log) |

Run the demo commands from `vendor/starter-kit` with `python3 -m harness run`, `--script examples/scripts/demo_script.json`, `--mode copilot` and a fresh `--out` directory. The class run included the workspace root on `PYTHONPATH`. The rules-only adapter was exercised directly and through its environment-selected JSON Lines entry point with `AI_INTERVIEWER_ARTIFACTS` unset.

The first JSON Lines invocation tried `python3 -m ai_interviewer` and failed before `start` because the package has no `__main__`. The file entry point used by the integration runner passed on retry. [Initial attempt](../../runs/phase0-20261225-3cPoih/adapter-jsonl.log)

Both adapter demo runs warned that the first suggestion was null. This measures the current coverage gap on the public sample. The integration results establish repeatability and semantic checks on the seven Campus Eats cases. Model-enabled runs and T4 gates remain pending for this phase sequence. Phase 0 used zero Kaggle GPU hours on both accounts.
