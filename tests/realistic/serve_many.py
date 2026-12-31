"""Answer the harness protocol for many interviews with one loaded model.

A new interviewer object is created for every `start` and `rank`, so interviews share only the
model, which resets its state before each call. AI_INTERVIEWER_JUDGE selects the ablation arm:
hybrid (as submitted), rules, or model. `_turns` returns the findings, for scoring only.
"""

import json
import os
from pathlib import Path
import sys

from ai_interviewer.assessment import claim_terms_grounded
from ai_interviewer.interviewer import Interviewer, Request, accept
from ai_interviewer.llm.adapter import DEFAULT_MODEL, HybridWorker, claim_worker_from_artifacts


class NoRules:
    @staticmethod
    def propose(request):
        return None


def judge(session, question, answer, key=None):
    """Judge one answer with each arm on its own, outside an interview. Follow-ups play no part."""
    if key is None:
        # Interviews never reuse these keys. Here no turn is recorded, so clear the previous question's.
        for table in (session.questions, session.sources, session.areas, session.code_functions, session.code_follow_ups):
            for name in [name for name in table if name.startswith("own:")]:
                del table[name]
        key = session._bind_question(question, answer)
        if key is None:
            return {"bound": None}
    source = session.sources[key]
    ask = Request(1, key, question, answer, source, session.probe, session.purpose(key))
    result = {"bound": {"key": key, **source.evidence()}}
    for arm, worker in (("rules", session.worker.rules), ("model", session.worker.claim)):
        if worker is None:
            continue
        found = accept(ask, worker.propose(ask))
        relation = found.relation if found else "unresolved"
        probe = session.assessment_probes.get(key)
        if probe and probe[1] == "hunk" and relation == "supported" and arm == "rules" and not claim_terms_grounded(found.quote, source):
            relation = "unresolved"
        result[arm] = relation
    return result


def main():
    arm, claim = os.environ.get("AI_INTERVIEWER_JUDGE", "hybrid"), None
    # AI_INTERVIEWER_NO_MODEL is for rehearsing the notebook on a machine without a GPU.
    if arm != "rules" and not os.environ.get("AI_INTERVIEWER_NO_MODEL"):
        claim, _ = claim_worker_from_artifacts(Path(os.environ["AI_INTERVIEWER_ARTIFACTS"]), os.environ.get("AI_INTERVIEWER_MODEL") or DEFAULT_MODEL,
                                               judge=os.environ.get("AI_INTERVIEWER_JUDGE_DESIGN", "notes"))
    session = None
    for line in sys.stdin:
        request = json.loads(line)
        method, params = request["method"], request["params"]
        try:
            if method in {"start", "rank"}:
                session = Interviewer(HybridWorker(claim, NoRules() if arm == "model" else None))
            if method == "_turns":
                result = [{"criterion": item.criterion, "relation": item.relation, "confirmed": item.confirmed,
                           "area": session.areas.get(item.criterion), "note": item.note} for item in session.turns]
            elif method == "_short":   # the question in play as the judge reads it, under which the written answers are stored
                result = session.pending[0]
            elif method == "_judge":
                result = judge(session, **params)
            else:
                result = getattr(session, method)(**params)
            reply = {"result": result}
        except Exception as error:
            reply = {"error": {"message": f"{type(error).__name__}: {error}"}}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
