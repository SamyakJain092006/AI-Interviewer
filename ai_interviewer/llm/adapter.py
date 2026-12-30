"""Model-backed adapter: the reviewed rules decide first; the claim check covers the rest.

Approved by Samyak on 2026-12-25 after the ClaimWorker measurement
(`doc/AI_INTERVIEWER_CLAIM_WORKER_RESULTS.md`): Granite4.2-3B with the sentence-level claim
check credited 2 of 23 wrong Test 2b answers (18 before) and passed the T4 gates.
A model verdict is never final on its own: `Interviewer.record` keeps a model "supported"
unconfirmed until a linked follow-up answer is also supported.
"""

import json
import os
from pathlib import Path

from ..interviewer import Interviewer, RuleWorker
from .claim import CLAIM_CONFIG, ClaimWorker
from .notes_judge import SCORING, THRESHOLDS, NotesJudge

DEFAULT_MODEL = CLAIM_CONFIG["model"]


class HybridWorker:
    """Use the rule proposal when the rules decide; otherwise ask the claim check."""

    def __init__(self, claim, rules=None):
        self.rules = rules or RuleWorker()
        self.claim = claim
        self.model_verdict = False
        self.checks_the_question = getattr(claim, "checks_the_question", False)

    def prepare(self, request):
        """Let the model write its notes for a question the rules will not decide."""
        prepare = getattr(self.claim, "prepare", None)
        if prepare is not None:
            prepare(request.purpose, request.question, request.source)

    @property
    def choose_code(self):
        return getattr(self.claim, "choose_code", None)

    @property
    def decisions(self):
        """What the model decided beside the scores of each turn, with raw value and mark, for the report."""
        return getattr(self.claim, "decisions", [])

    def shows_claim(self, claim, code):
        check = getattr(self.claim, "shows_claim", None)
        return check is not None and check(claim, code)

    def propose(self, request):
        proposal = self.rules.propose(request)
        self.model_verdict = proposal is None
        if proposal is None and self.claim is not None:
            proposal = self.claim.propose(request)
        return proposal


def claim_worker_from_artifacts(artifacts: Path, model_id: str = DEFAULT_MODEL, judge: str = "claims"):
    """Load the pinned model in its offline worker process. Raises if anything is missing."""
    from .prompts import PromptRenderer
    from .worker_process import WorkerProcess
    from .config import base_model

    manifest = json.loads((artifacts / "ARTIFACTS.json").read_bytes())
    prefix = f"models/{base_model(model_id)}/tokenizer/"
    hashes = {record["name"][len(prefix):]: record["sha256"] for record in manifest["files"]
              if record["name"].startswith(prefix)}
    renderer = PromptRenderer.from_artifacts(artifacts, model_id, tokenizer_hashes=hashes)
    process = WorkerProcess(model_id, artifacts)
    loaded = process.load()
    if loaded.error:
        process.close()
        raise RuntimeError(f"model load failed: {loaded.error}")
    if judge == "notes":
        return NotesJudge(process, renderer, THRESHOLDS, **SCORING.get(model_id, {})), process
    return ClaimWorker(process, renderer), process


class ModelInterviewer(Interviewer):
    """Interviewer with the hybrid worker. Falls back to rules alone if the model cannot load."""

    def __init__(self, artifacts: str | None = None, model_id: str | None = None):
        path = artifacts or os.environ.get("AI_INTERVIEWER_ARTIFACTS")
        claim, self.process, self.model_error = None, None, None
        if path:
            try:
                claim, self.process = claim_worker_from_artifacts(
                    Path(path), model_id or os.environ.get("AI_INTERVIEWER_MODEL", DEFAULT_MODEL),
                    os.environ.get("AI_INTERVIEWER_JUDGE_DESIGN", "notes"))
            except Exception as error:   # the interview must still run on rules alone
                self.model_error = f"{type(error).__name__}: {error}"
        super().__init__(HybridWorker(claim))
