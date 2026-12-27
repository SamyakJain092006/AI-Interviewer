"""Give each bank entry the purpose, the question and the code that the current judge would get.

Usage: python3 tests/realistic/refresh_bank.py BANK.json CANDIDATES OUT.json
Only the judge's inputs change. Questions asked, answers and labels stay the same.
"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "vendor/starter-kit"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.interviewer import follow_purpose
from ai_interviewer.llm.notes_judge import shown_code
from ai_interviewer.retrieval import SourceExcerpt
from questions import open_session


def locate(session, code):
    for project in session.preparation.projects:
        for source in project.repository.sources if project.repository else ():
            position = f"\n{source.text}\n".find(f"\n{code}\n")
            if position >= 0:
                first = source.text.count("\n", 0, position) + 1
                return SourceExcerpt(source, first, first + code.count("\n"), code)
    return None


def main(bank, candidates, out):
    rows, missing = json.loads(Path(bank).read_text()), 0
    for name, groups in rows.items():
        session = open_session(Path(candidates) / name)
        entries = groups["answers"] + groups["own"]
        known = {entry["id"]: entry for entry in entries}
        for entry in entries:
            question = entry["question"]
            entry["shown"] = entry["code"]
            if not entry["code"].startswith("@@"):
                excerpt = locate(session, entry["code"])
                missing += excerpt is None
                entry["shown"] = shown_code(excerpt) if excerpt else entry["code"]
            entry["judged"] = question
            if entry["purpose"] == "how":
                entry["purpose"] = follow_purpose("hunk" if question.startswith("In that change to ") else
                                                  "adapt" if "which part would you change first for that" in question else None, question)
            if entry["purpose"] == "next":
                entry["judged"] = f"{known[entry['id'].removesuffix(':follow')]['question']} Follow-up question: {question}"
    Path(out).write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n")
    print({purpose: sum(entry["purpose"] == purpose for groups in rows.values() for entry in groups["answers"] + groups["own"])
           for purpose in ("how", "case", "example", "what", "change", "why", "adapt", "next")}, "code not found:", missing)


if __name__ == "__main__":
    main(*sys.argv[1:])
