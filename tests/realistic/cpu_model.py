"""The pinned judge on a CPU, for development only. Scores can differ slightly from the T4.

Setup: a venv with llama-cpp-python 0.3.37 and transformers 5.20.2, and a folder that holds
models/glm4-9b-0414/ with the pinned GGUF (SHA-256 checked) and tokenizer files.
"""

import hashlib
import os
from pathlib import Path

from ai_interviewer.llm.backend import FakeBackend, LlamaCppBackend, LoadResult, _choice_token_ids
from ai_interviewer.llm.claim import ClaimWorker
from ai_interviewer.llm.prompts import PromptRenderer

MODEL = "glm4-9b-0414"


class CpuBackend(LlamaCppBackend):
    def load(self):
        import llama_cpp
        self._api = llama_cpp
        from llama_cpp.llama_grammar import json_schema_to_gbnf
        self._json_schema_to_gbnf = json_schema_to_gbnf
        settings = {**self.settings["load"], "n_gpu_layers": 0, "n_threads": int(os.environ.get("CPU_THREADS", "6")),
                    "n_threads_batch": int(os.environ.get("CPU_THREADS_BATCH", "10"))}
        self._llama = llama_cpp.Llama(model_path=str(self.path), seed=42, verbose=False, **settings)
        self._seen = []
        return LoadResult(0.0)

    def complete(self, prompt, *, schema, max_tokens, deadline_s):
        self._seen = []
        return super().complete(prompt, schema=schema, max_tokens=max_tokens, deadline_s=19)

    def choice_probs(self, prompt, prefix, choices, *, deadline_s=0):
        """Reuse the cached start that consecutive prompts share. The T4 path always starts clean."""
        import numpy as np
        llama = self._llama
        tokens = llama.tokenize((prompt + prefix).encode(), add_bos=False, special=True)
        key = (prefix, tuple(choices))
        if key not in self._choice_tokens:
            self._choice_tokens[key] = _choice_token_ids(llama, *key)
        shared = 0
        while shared < min(len(self._seen), len(tokens) - 1) and self._seen[shared] == tokens[shared]:
            shared += 1
        llama._ctx.kv_cache_seq_rm(-1, shared, -1)
        llama.n_tokens = shared
        llama.eval(tokens[shared:])
        self._seen = tokens
        logits = np.ctypeslib.as_array(self._api.llama_get_logits_ith(llama.ctx, -1), shape=(llama.n_vocab(),)).astype(float)
        weights = np.exp(logits - logits.max())
        return {choice: float(weights[ids].sum() / weights.sum()) for choice, ids in self._choice_tokens[key].items()}


def cpu_claim_worker(folder):
    folder = Path(folder)
    files = (folder / "models" / MODEL / "tokenizer").iterdir()
    renderer = PromptRenderer.from_artifacts(folder, MODEL, tokenizer_hashes={
        path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in files})
    backend = CpuBackend(MODEL, folder)
    backend.load()
    return ClaimWorker(backend, renderer)


def model(cpu):
    """The judge for a test script: on the T4 for "-", on the CPU for a model folder."""
    if cpu != "-":
        return cpu_claim_worker(cpu), None
    if os.environ.get("AI_INTERVIEWER_NO_MODEL"):   # rehearsal: random but repeatable probabilities
        return ClaimWorker(FakeBackend(text='{"answer":"notes"}'), PromptRenderer(lambda system, user: system + user, len)), None
    from ai_interviewer.llm.adapter import claim_worker_from_artifacts
    return claim_worker_from_artifacts(Path(os.environ["AI_INTERVIEWER_ARTIFACTS"]), os.environ.get("AI_INTERVIEWER_MODEL", MODEL))
