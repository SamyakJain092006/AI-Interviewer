"""Measure how the model chooses the code for the interviewer's own questions.

Usage: python3 probe_picks.py BANK.json CANDIDATES OUT.jsonl CPU_FOLDER|- [OFF_TOPIC]
OFF_TOPIC is a number of off-topic questions to add per candidate. They should all get none.
"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_interviewer.llm.notes_judge import NotesJudge
from cpu_model import model
from questions import open_session

OFF_TOPIC = ["Tell me about yourself.", "What was the hardest part of the project?", "How did you split the work with your team?",
             "What would you improve with one more week?", "Why do you want this internship?", "What is a hash table?",
             "What is the difference between a process and a thread?", "Did you use any AI tools?", "How would you deploy this?",
             "What did you learn from this project?"]


def main(bank, candidates, out, cpu="-", off_topic=0):
    worker, process = model(cpu)
    judge = NotesJudge(worker.backend, worker.renderer, {})
    with open(out, "w") as stream:
        for name, rows in json.loads(Path(bank).read_text()).items():
            session = open_session(Path(candidates) / name)
            asked = [(row["question"], row) for row in rows["own"]] + [(text, None) for text in OFF_TOPIC[:int(off_topic)]]
            for question, gold in asked:
                seen = []

                def choose(text, codes):
                    seen.append(judge.choose_code(text, codes))
                    return seen[-1]

                session.worker = type("Chooser", (), {"choose_code": staticmethod(choose)})()
                found = session._find_function(question, "")
                place = found.excerpt.evidence() if found else None
                right = bool(gold and place and place["repo"] == gold["repo"] and place["path"] == gold["path"]
                             and place["start_line"] <= gold["last"] and place["end_line"] >= gold["first"])
                stream.write(json.dumps({"candidate": name, "question": question, "about_code": gold is not None, "found": place,
                                         "by_model": bool(seen), "right": right}, ensure_ascii=False) + "\n")
                stream.flush()
    if process is not None:
        process.close()
    rows = [json.loads(line) for line in open(out)]
    code, other = [row for row in rows if row["about_code"]], [row for row in rows if not row["about_code"]]
    print(f"about code: right {sum(row['right'] for row in code)}, other code {sum(bool(row['found']) and not row['right'] for row in code)}, "
          f"none {sum(not row['found'] for row in code)} of {len(code)}; off topic: none {sum(not row['found'] for row in other)} of {len(other)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
