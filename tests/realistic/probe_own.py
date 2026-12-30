"""The interviewer's own design questions through the whole interviewer: which code they are compared with, and what each answer gets.

Usage: python3 probe_own.py ITEMS.json CANDIDATES_FOLDER OUT.jsonl      (AI_INTERVIEWER_ARTIFACTS selects the model)
"""

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from ai_interviewer.llm.adapter import ModelInterviewer

OFF_TOPIC = ("Why do you want to work here?", "Why did you choose computer science?", "What would you change about your college?", "How would you handle a difficult teammate?",
             "What would you do differently in your studies?", "Why should we hire you?", "What are your biggest strengths?", "How would you handle more work than you have time for?",
             "Why did you leave your last internship?", "What would you improve about yourself?", "Why do you like programming?", "Where would you like to be in five years?",
             "How do you keep up with new technology?", "What would your manager say about you?", "Why this company and not another one?", "How would you explain your job to a child?",
             "What do you do in your free time?", "Why did you apply for this role?", "How would you deal with a deadline that moved?", "What salary would you expect?")


def state(session):
    return {name: copy.copy(value) for name, value in vars(session).items() if name not in {"worker", "process", "preparation", "function_index"}}


def main(items, candidates, out):
    items, session = json.loads(Path(items).read_text()), ModelInterviewer()
    if session.model_error:
        raise SystemExit(session.model_error)
    with Path(out).open("w") as stream:
        def ask(name, start, kind, question, answers, extra):
            vars(session).update({key: copy.copy(value) for key, value in start.items()})
            session.asked(question)
            opened, criterion = state(session), session.pending[1]
            bound = session.sources[criterion].evidence() if criterion else None
            row = {"candidate": name, "kind": kind, "question": question, "criterion": criterion, "bound": bound, **extra}
            row["purpose"] = session.purpose(criterion) if criterion else None
            row["answers"] = {}
            for label, answer in answers.items():
                vars(session).update({key: copy.copy(value) for key, value in opened.items()})
                session.record(answer)
                turn = session.turns[-1]
                judged = turn.judgement
                row["answers"][label] = {"relation": turn.relation, "confirmed": turn.relation == "supported" and turn.confirmed, "partial": turn.partial, "note": turn.note,
                                         "correct": judged and judged.correct, "complete": judged and judged.complete}
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()

        for number, name in enumerate(dict.fromkeys(item["candidate"] for item in items)):
            folder = Path(candidates) / name
            about = json.loads((folder / "candidate.json").read_text())
            with tempfile.TemporaryDirectory() as scratch:
                repos = []
                for repo in about["repos"]:
                    subprocess.run(["git", "clone", "-q", str((folder / repo["bundle"]).resolve()), f"{scratch}/{repo['name']}"], check=True)
                    repos.append({"name": repo["name"], "url": repo["url"], "path": f"{scratch}/{repo['name']}"})
                session.start({"text_path": str(folder / "resume.txt"), "pdf_path": str(folder / "resume.pdf")}, repos, {"path": str(folder / "job_description.md")}, [], "copilot")
                fresh = state(session)
                for item in (item for item in items if item["candidate"] == name):
                    start = fresh
                    if item["kind"] == "it":
                        vars(session).update({key: copy.copy(value) for key, value in fresh.items()})
                        session.asked(f"In {item['path']}, how does {item['function']} work?")
                        session.record("It takes its input, goes through it and gives back the result.")
                        start = state(session)
                    ask(name, start, item["kind"], item["question"], {label: item[label] for label in ("right", "short", "vague", "wrong")},
                        {"gold": {key: item[key] for key in ("repo", "path", "first", "last", "function")}})
                for question in OFF_TOPIC[number % 10::10]:
                    ask(name, fresh, "off", question, {"right": "I like to build things that people use, and I learn quickly."}, {})
    print("done", len(items), flush=True)
    session.process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
