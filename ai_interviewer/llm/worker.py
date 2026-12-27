"""Opt-in translation from model completions to adapter proposals."""

from time import monotonic
from typing import Callable

from ..interviewer import Proposal, Request
from .backend import Backend
from .config import LIMITS
from .prompts import PromptRenderer
from .schemas import output_schema, quote_grounded, quote_is_valid


class LLMWorker:
    def __init__(self, backend: Backend, renderer: PromptRenderer, *, style: str = "F",
                 follow_up_ids: tuple[str, ...] = (),
                 source_text: Callable[[Request], str | None] | None = None):
        self.backend = backend
        self.renderer = renderer
        self.style = style
        self.follow_up_ids = follow_up_ids
        self.schema = output_schema(style, follow_up_ids)
        self.source_text = source_text or (lambda request: getattr(request.source, "text", None))

    def propose(self, request: Request) -> Proposal:
        deadline = monotonic() + LIMITS["call_seconds"]

        def proposal(relation, start=0, end=0):
            return Proposal(request.turn, request.criterion, relation, request.source, (start, end))

        try:
            evidence = self.source_text(request)
            if not evidence:
                return proposal("unresolved")
            rendered = self.renderer.render(request.question, (evidence,), request.answer,
                                            style=self.style, follow_up_ids=self.follow_up_ids)
            result = self.backend.complete(rendered.text, schema=self.schema,
                                           max_tokens=LIMITS["completion_tokens"],
                                           deadline_s=deadline - monotonic())
            if result.error or result.value is None:
                return proposal("unresolved")
            value = result.value
            start, end = value["quote_start"], value["quote_end"]
            if value["relation"] == "unresolved":
                return proposal("unresolved")
            # A quote must actually have been present in the prompt, with its
            # original content intact. The adapter also validates its scope.
            if quote_is_valid(value, request.answer) and (
                end > len(rendered.answer) or rendered.answer[start:end] != request.answer[start:end]
            ):
                return proposal("unresolved")
            # A verdict counts only if its quote names something in the shown code.
            if not quote_grounded(request.answer[start:end], evidence):
                return proposal("unresolved")
            return proposal(value["relation"], start, end)
        except Exception:
            return proposal("unresolved")
