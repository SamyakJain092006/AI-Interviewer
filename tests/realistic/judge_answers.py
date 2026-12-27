"""Judge every answer in the bank on its own, with the rules and with the model separately.

Usage: python3 judge_answers.py KIT BANK.json CANDIDATES OUT.json [PYTHON] [ARM]
"""

import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared import Interview, Server

KINDS = ("right", "partial", "wrong")


def main(kit, bank, candidates, out, python=sys.executable, arm="hybrid"):
    sys.path.insert(0, str(kit))
    from harness import run
    server = Server(python, dict(os.environ, AI_INTERVIEWER_JUDGE=arm))
    rows = []
    try:
        for name, entries in json.loads(Path(bank).read_text()).items():
            folder = Path(tempfile.mkdtemp())
            (folder / "script.json").write_text('{"notes_after_each_turn": false, "turns": []}')
            with contextlib.redirect_stdout(io.StringIO()):
                run(Interview(server), candidate=str(Path(candidates) / name), script=str(folder / "script.json"),
                    out_dir=str(folder / "out"), mode="copilot")
            for entry in entries["answers"] + entries["own"]:
                for kind in KINDS:
                    began = monotonic()
                    found = server.call("_judge", question=entry["question"], answer=entry[kind], key=entry.get("key"))
                    rows.append({"id": entry["id"], "area": entry["area"], "kind": kind, **found,
                                 "seconds": round(monotonic() - began, 3)})
    finally:
        server.close()
    Path(out).write_text(json.dumps(rows, indent=0, ensure_ascii=False) + "\n")
    print(len(rows), "answers judged")


if __name__ == "__main__":
    main(*sys.argv[1:])
