"""Completion interfaces and child-local llama.cpp inference."""

from dataclasses import dataclass, replace
import hashlib
from importlib.metadata import version
import json
from math import isfinite
from pathlib import Path
from time import monotonic
from typing import Protocol

from .config import (LIMITS, MODELS, RUNTIME, already_checked, base_model, model_folder, variant_settings,
                     verify_file)
from .offline import install_offline_guard
from .schemas import bounded_grammar, grammar_parts, parse_output


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="surrogatepass")).hexdigest()


@dataclass(frozen=True)
class CompletionResult:
    input_sha256: str
    text: str | None = None
    output_sha256: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    wall_seconds: float = 0.0
    prompt_eval_seconds: float | None = None
    generation_eval_seconds: float | None = None
    prompt_eval_tokens: int | None = None
    generation_eval_tokens: int | None = None
    finish_reason: str | None = None
    value: dict | None = None
    error: str | None = None
    error_detail: str | None = None
    settings: dict | None = None


@dataclass(frozen=True)
class LoadResult:
    wall_seconds: float = 0.0
    verification_seconds: float | None = None
    load_seconds: float | None = None
    device: str | None = None
    error: str | None = None
    error_detail: str | None = None


class Backend(Protocol):
    def load(self) -> LoadResult: ...
    def complete(self, prompt: str, *, schema: dict, max_tokens: int,
                 deadline_s: float) -> CompletionResult: ...
    def choice_probs(self, prompt: str, prefix: str, choices: tuple[str, ...], *,
                     deadline_s: float) -> dict[str, float]: ...
    def close(self) -> None: ...


def validate_limits(max_tokens: int, deadline_s: float) -> None:
    if type(max_tokens) is not int or not 0 < max_tokens <= LIMITS["completion_tokens"]:
        raise ValueError("invalid completion token budget")
    if not isfinite(deadline_s):
        raise ValueError("invalid completion deadline")
    if deadline_s <= 0:
        raise TimeoutError("completion deadline expired")


def _validate_result(result: CompletionResult, schema: dict) -> CompletionResult:
    try:
        return replace(result, value=parse_output(result.text, schema))
    except (ValueError, RecursionError) as error:
        return replace(result, error="invalid_output", error_detail=str(error))


class FakeBackend:
    """Deterministic CPU backend with optional scripted raw output."""

    def __init__(self, *, text: str | None = None):
        self.text = text
        self.settings = {"backend": "fake"}

    def load(self) -> LoadResult:
        return LoadResult(load_seconds=0.0)

    def close(self) -> None:
        pass

    def choice_probs(self, prompt: str, prefix: str, choices: tuple[str, ...], *,
                     deadline_s: float = LIMITS["call_seconds"]) -> dict[str, float]:
        validate_limits(1, deadline_s)
        weights = {choice: 1 + int(text_sha256(prompt + prefix + choice)[:8], 16)
                   for choice in choices}
        total = sum(weights.values())
        return {choice: weight / total for choice, weight in weights.items()}

    def complete(self, prompt: str, *, schema: dict, max_tokens: int,
                 deadline_s: float) -> CompletionResult:
        started = monotonic()
        inputs = {"input_sha256": text_sha256(prompt), "settings": self.settings}
        try:
            validate_limits(max_tokens, deadline_s)
        except (ValueError, TimeoutError) as error:
            return CompletionResult(**inputs, error="timeout" if isinstance(error, TimeoutError)
                                    else "invalid_request", error_detail=str(error))
        text = self.text
        if text is None:
            value = {"relation": "unresolved", "quote_start": 0, "quote_end": 0, "level": None}
            properties = schema["properties"]
            if "question_1" in properties:
                value = {key: f"What does implementation step {i} do?"
                         for i, key in enumerate(properties, 1)}
            elif "follow_up_id" in properties:
                value["follow_up_id"] = properties["follow_up_id"]["enum"][0]
            else:
                value.update(assessment="Evidence is unresolved.", follow_up="")
            text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        return _validate_result(CompletionResult(
            **inputs, text=text, output_sha256=text_sha256(text),
            wall_seconds=monotonic() - started, finish_reason="stop",
        ), schema)


def load_settings(model_id: str) -> dict:
    """The pinned llama.cpp load settings with any M1b variant override applied."""
    load = {**RUNTIME["load"], **variant_settings(model_id)["load"]}
    for key in ("type_k", "type_v"):
        if key in load:
            # The binding takes ggml type numbers; the registry names them.
            load[key] = {"f16": 1, "q8_0": 8}[load[key]]
    if load.get("type_v", 1) != 1 and not load["flash_attn"]:
        raise ValueError("a quantized V cache needs flash attention in llama.cpp")
    return load


def inference_settings(model_id: str, grammar_enabled: bool) -> dict:
    variant = variant_settings(model_id)
    return {
        "backend": "llama.cpp",
        "model": model_id,
        "base_model": base_model(model_id),
        "grammar": grammar_enabled,
        "enable_thinking": MODELS[base_model(model_id)]["enable_thinking"],
        **RUNTIME,
        "load": load_settings(model_id),
        "prompt": variant["prompt"],
        "few_shot": variant["few_shot"],
    }


def visible_t4() -> str:
    """Check CUDA visibility without importing torch into the inference process."""
    import ctypes

    cuda = ctypes.CDLL("libcuda.so.1")
    count = ctypes.c_int()
    device = ctypes.c_int()
    name = ctypes.create_string_buffer(128)
    if cuda.cuInit(0) or cuda.cuDeviceGetCount(ctypes.byref(count)):
        raise RuntimeError("CUDA driver initialization failed")
    if count.value != 1:
        raise RuntimeError(f"expected one visible CUDA GPU, got {count.value}")
    if cuda.cuDeviceGet(ctypes.byref(device), 0) or cuda.cuDeviceGetName(name, len(name), device):
        raise RuntimeError("could not identify visible CUDA device")
    device_name = name.value.decode("ascii")
    if device_name not in {"Tesla T4", "NVIDIA T4", "T4"}:
        raise RuntimeError(f"expected one T4, got {device_name!r}")
    return device_name


def _choice_token_ids(llama, prefix: str, choices: tuple[str, ...]) -> dict[str, list[int]]:
    """Find plain and space-prefixed first tokens, including split words."""
    def encode(text):
        return llama.tokenize(text, add_bos=False, special=False)

    anchor = prefix.encode("utf-8")
    anchor_ids = encode(anchor)
    groups = {}
    assigned = set()
    for choice in choices:
        word = choice.encode("utf-8")
        ids = set()
        for spelling in (word, b" " + word):
            joined = encode(anchor + spelling)
            # Use both the standalone first piece and the in-context first piece.
            candidates = encode(spelling)[:1]
            if joined[:len(anchor_ids)] == anchor_ids:
                candidates += joined[len(anchor_ids):len(anchor_ids) + 1]
            for token in candidates:
                piece = llama.detokenize([token]).lstrip(b" ")
                if piece and word.startswith(piece):
                    ids.add(token)
        if not ids or assigned.intersection(ids):
            raise ValueError("choices must have distinct, identifiable first tokens")
        assigned.update(ids)
        groups[choice] = sorted(ids)
    return groups


class LlamaCppBackend:
    """Load one verified GGUF in the subprocess, without any chat-handler call."""

    def __init__(self, model_id: str, artifacts_dir: Path, *, grammar_enabled: bool = True):
        self.pin = MODELS[base_model(model_id)]
        self.settings = inference_settings(model_id, grammar_enabled)
        self.path = model_folder(artifacts_dir, model_id) / self.pin["gguf"]
        self._llama = None
        self._api = None
        self._load_result = None
        self._choice_tokens = {}

    def load(self) -> LoadResult:
        if self._llama is not None:
            return self._load_result
        install_offline_guard()
        if version(RUNTIME["distribution"]) != RUNTIME["version"]:
            raise ValueError("unexpected llama-cpp-python version")
        started = monotonic()
        # Hashing 6 GB takes 17 s. The setup cell has done it for every attached file, so do it here only without that.
        if not already_checked(self.path, self.pin["gguf_sha256"]):
            verify_file(self.path, self.pin["gguf_sha256"], size=self.pin["gguf_bytes"])
        verified = monotonic()
        device = visible_t4()
        import llama_cpp

        if not llama_cpp.llama_supports_gpu_offload():
            raise RuntimeError("llama.cpp reports no GPU offload support")
        self._llama = llama_cpp.Llama(
            model_path=str(self.path), seed=RUNTIME["sampling"]["seed"], draft_model=None,
            verbose=False, **self.settings["load"],
        )
        from llama_cpp.llama_grammar import json_schema_to_gbnf

        from . import greedy

        greedy.install(self._llama, llama_cpp)   # the same text in less time
        self._api = llama_cpp
        self._json_schema_to_gbnf = json_schema_to_gbnf
        ended = monotonic()
        self._load_result = LoadResult(ended - started, verified - started, ended - verified, device)
        return self._load_result

    def choice_probs(self, prompt: str, prefix: str, choices: tuple[str, ...], *,
                     deadline_s: float = LIMITS["call_seconds"]) -> dict[str, float]:
        import numpy as np

        started = monotonic()
        validate_limits(1, deadline_s)
        llama = self._llama
        if llama is None:
            raise RuntimeError("model is not loaded")
        tokens = llama.tokenize((prompt + prefix).encode("utf-8"), add_bos=False, special=True)
        if not tokens or len(tokens) > LIMITS["prompt_tokens"] or len(tokens) >= llama.n_ctx():
            raise ValueError("choice prompt exceeds context limit or is empty")
        key = (prefix, tuple(choices))
        if key not in self._choice_tokens:
            self._choice_tokens[key] = _choice_token_ids(llama, *key)
        llama.reset()
        llama.eval(tokens)
        # With logits_all=False, eval does not populate Llama.scores in 0.3.37.
        pointer = self._api.llama_get_logits_ith(llama.ctx, -1)
        if not pointer:
            raise RuntimeError("llama.cpp returned no next-token logits")
        logits = np.ctypeslib.as_array(pointer, shape=(llama.n_vocab(),)).astype(np.float64)
        weights = np.exp(logits - logits.max())
        total = weights.sum()
        if not isfinite(total) or total <= 0:
            raise ValueError("invalid next-token distribution")
        validate_limits(1, deadline_s - (monotonic() - started))
        return {choice: float(weights[ids].sum() / total)
                for choice, ids in self._choice_tokens[key].items()}

    def complete(self, prompt: str, *, schema: dict, max_tokens: int,
                 deadline_s: float) -> CompletionResult:
        started = monotonic()
        validate_limits(max_tokens, deadline_s)
        llama = self._llama
        if llama is None:
            raise RuntimeError("model is not loaded")
        # A rendered Qwen chat has its own special markers. Pass their exact tokenization
        # to create_completion, avoiding an implicit BOS or EOS around the chat template.
        tokens = llama.tokenize(prompt.encode("utf-8"), add_bos=False, special=True)
        if len(tokens) > LIMITS["prompt_tokens"] or len(tokens) + max_tokens > RUNTIME["load"]["n_ctx"]:
            return CompletionResult(text_sha256(prompt), prompt_tokens=len(tokens),
                                    wall_seconds=monotonic() - started, error="context_limit",
                                    settings=self.settings)
        grammar = None
        if self.settings["grammar"]:
            converter_schema, bounds = grammar_parts(schema)
            gbnf = bounded_grammar(self._json_schema_to_gbnf(json.dumps(converter_schema)), bounds)
            grammar = self._api.LlamaGrammar.from_string(gbnf, verbose=False)
        llama.set_cache(None)
        llama.reset()
        # The Python binding exposes per-context timings through its pinned C API.
        context = llama._ctx.ctx
        self._api.llama_perf_context_reset(context)
        completion = llama.create_completion(
            tokens, grammar=grammar, max_tokens=max_tokens, **RUNTIME["sampling"]
        )
        perf = self._api.llama_perf_context(context)
        choice = completion["choices"][0]
        text = choice["text"]
        return _validate_result(CompletionResult(
            text_sha256(prompt), text=text, output_sha256=text_sha256(text),
            prompt_tokens=completion["usage"]["prompt_tokens"],
            completion_tokens=completion["usage"]["completion_tokens"],
            wall_seconds=monotonic() - started, prompt_eval_seconds=perf.t_p_eval_ms / 1000,
            generation_eval_seconds=perf.t_eval_ms / 1000, prompt_eval_tokens=perf.n_p_eval,
            generation_eval_tokens=perf.n_eval, finish_reason=choice["finish_reason"],
            settings=self.settings,
        ), schema)

    def close(self) -> None:
        if self._llama is not None:
            self._llama.close()
            self._llama = None
