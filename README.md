# AI Interviewer

An offline system that reads a candidate's resume projects and Git history, plans an interview, judges each answer against the code, and writes a report with evidence. It works beside a human interviewer (copilot mode) or alone (AI-only mode), and ranks candidates interviewed for the same job. Built for the IICPC AI Hackathon on the official text harness.

**Submission notebook:** https://www.kaggle.com/code/samyakjain092006/ai-interviewer-final (Kaggle, one T4 GPU, Internet Off)

## How it works

1. **Prepare.** Match resume projects to repositories, read the code, tests, README, history and build results, check the resume claims, and plan questions across ownership, understanding, design reasoning and job fit.
2. **Ask.** One question at a time. It asks for everything that the answer is graded on. A good answer leads to a harder one (how, then why, then how it would adapt). A vague answer leads deeper into the same code. No answer leads to an easier question. AI-only mode stops when every area is settled.
3. **Judge.** When a question is asked, a local model writes short notes from the code. The answer is then compared with the notes and the code. An answer about a change that is not in the code yet is graded with the code alone. The interviewer's own questions are matched to code and judged in the same way.
4. **Report.** A verdict, a level per area and per job requirement, and the conversation moment and code behind each. When the evidence is thin the verdict is Inconclusive.

The model is Qwen 3.5 9B (4-bit, llama.cpp) on one T4 GPU. If it cannot load, the interview still runs, judges almost nothing, and says so in the brief and the report.

## Bonus: from a job description to verified candidates

`bonus/` reads a job description, refuses it with a reason when it is too vague, searches public GitHub profiles that are marked as available for hire, and checks which requirements the account's own lines show. It contacts nobody. It runs apart from the interviews, in its own notebook with Internet On: https://www.kaggle.com/code/samyakjain092006/ai-interviewer-bonus. Design, terms and all test results, also the missed limits: [doc/BONUS.md](doc/BONUS.md).

## Layout

| Path | Content |
|---|---|
| `ai_interviewer/` | The seven harness methods, repository reading and the judge |
| `bonus/` | The optional bonus feature, see above |
| `submission/` | Builds the Kaggle notebook, the hands-on notebook and the verification notebook |
| `tests/` | Unit tests, and the unseen-repository, hostile-input, realistic-answer and fairness tests |
| `vendor/` | The official starter kit and problem statement |
| `doc/` | Measurements and decision records, listed in [its index](doc/README.md). Start with [the research inventory](doc/AI_INTERVIEWER_RESEARCH_INVENTORY.md) (every benchmark and its result) and [the latency report](doc/LATENCY_REPORT.md) |

## Run

```bash
python3 -m unittest discover            # unit tests, no model needed
python3 submission/build_notebook.py    # writes the notebooks to runs/submission/
```

Without a model, an interview in the terminal:

```bash
cd vendor/starter-kit
PYTHONPATH=../.. python3 -m harness run --cmd "python3 -m ai_interviewer.interviewer" --candidate candidates/candidate_04
```

With the model, use the Kaggle notebook with a T4 GPU and Internet Off. Its last cell is `run(MyCopilot())`, and the harness environment variables choose the candidate, script and mode.
