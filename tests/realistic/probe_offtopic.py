"""Are questions about the person left unjudged? Each question is asked at the start and after an answered question about code.

Usage: python3 probe_offtopic.py QUESTIONS.json CANDIDATES_FOLDER OUT.jsonl NAME [NAME ...]      (AI_INTERVIEWER_ARTIFACTS selects the model)
"""

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from ai_interviewer.llm.adapter import ModelInterviewer
from probe_own import state


def main(questions, candidates, out, *names):
    questions, session = json.loads(Path(questions).read_text()), ModelInterviewer()
    if session.model_error:
        raise SystemExit(session.model_error)
    with Path(out).open("w") as stream:
        for number, name in enumerate(names):
            folder = Path(candidates) / name
            about = json.loads((folder / "candidate.json").read_text())
            with tempfile.TemporaryDirectory() as scratch:
                repos = []
                for repo in about["repos"]:
                    subprocess.run(["git", "clone", "-q", str((folder / repo["bundle"]).resolve()), f"{scratch}/{repo['name']}"], check=True)
                    repos.append({"name": repo["name"], "url": repo["url"], "path": f"{scratch}/{repo['name']}"})
                session.start({"text_path": str(folder / "resume.txt"), "pdf_path": str(folder / "resume.pdf")}, repos, {"path": str(folder / "job_description.md")}, [], "copilot")
                fresh = state(session)
                function = next(item for item, _, _ in session.function_index)
                session.asked(f"In {function.excerpt.source.path}, how does {function.name}() work?")
                session.record("It takes its input, goes through it and gives back the result.")
                for when, start in (("start", fresh), ("later", state(session))):
                    for question in questions[number::len(names)]:
                        vars(session).update({key: copy.copy(value) for key, value in start.items()})
                        session.asked(question)
                        criterion = session.pending[1]
                        stream.write(json.dumps({"candidate": name, "when": when, "question": question, "criterion": criterion, "bound": session.sources[criterion].evidence() if criterion in session.sources and session.sources[criterion] else None}) + "\n")
                        stream.flush()
    print("done", len(questions), flush=True)
    session.process.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
