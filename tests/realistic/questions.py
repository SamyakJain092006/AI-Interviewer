"""List every question a candidate can be asked, with the code its answer is checked against.

Usage: python3 tests/realistic/questions.py CANDIDATES OUT.json [ID ...]
"""

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "vendor/starter-kit")]


class Asks:
    """Stands in for the loaded judge, so that a session plans the questions the real system asks."""

    checks_the_question = True

    @staticmethod
    def propose(request):
        return None


def open_session(candidate, worker=Asks()):
    """Start an interview through the harness and keep the started object."""
    from ai_interviewer.interviewer import Interviewer
    from harness import run
    session = Interviewer(worker)
    scratch = tempfile.TemporaryDirectory()
    session.scratch, folder = scratch, Path(scratch.name)   # removed together with the session
    (folder / "script.json").write_text('{"notes_after_each_turn": false, "turns": []}')
    with contextlib.redirect_stdout(io.StringIO()):
        result = run(session, candidate=str(candidate), script=str(folder / "script.json"), out_dir=str(folder / "out"),
                     mode="copilot")
    if result.exit_code:
        raise RuntimeError(f"{candidate}: {result.problems}")
    return session


def rows(candidate):
    from ai_interviewer.claim_gaps import ClaimGap
    session = open_session(candidate)
    keys = []
    for key in dict.fromkeys([session.opening, *session.schedule]):
        reviewed = {"duplicate": "status", "event_status": "event_tie"}.get(key)
        harder = session.step_up.get(key)
        keys += [key, reviewed, session.code_follow_ups.get(key), harder, session.code_follow_ups.get(harder),
                 session.step_down.get(key)]
    for key in dict.fromkeys(item for item in keys if item is not None):
        detail = session.assessment_probes.get(key, (None, None))[1]
        if detail == "attribution" or isinstance(detail, ClaimGap):   # recorded, never judged by the model
            continue
        kind = session.purpose(key)
        source = session.sources[key]
        if not hasattr(source, "text"):   # an account from the résumé: recorded, never judged
            continue
        yield {"candidate": Path(candidate).name, "key": key, "area": session.areas[key], "purpose": kind,
               "project": session._project_of(key), "question": session.questions[key],
               "evidence": source.evidence(), "code": source.text}


if __name__ == "__main__":
    folder, out, *only = sys.argv[1:]
    found = [row for path in sorted(Path(folder).iterdir()) if not only or path.name in only for row in rows(path)]
    Path(out).write_text(json.dumps(found, indent=1, ensure_ascii=False) + "\n")
    print(len(found), "questions")
