"""Deadline-bound JSON Lines transport for one isolated model process."""

from argparse import ArgumentParser
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
from math import isfinite
from selectors import DefaultSelector, EVENT_READ, EVENT_WRITE
import subprocess
import sys
from threading import Lock
from time import monotonic
from typing import Callable

from .backend import (Backend, CompletionResult, FakeBackend, LlamaCppBackend, LoadResult,
                      inference_settings, text_sha256, validate_limits)
from .config import LIMITS
from .offline import AUDIT_LOG_ENV, OFFLINE_ENV, install_offline_guard


class WorkerExited(Exception):
    pass


class WorkerFailed(Exception):
    def __init__(self, reason: str, detail: str):
        super().__init__(detail)
        self.reason = reason


def _wire(message: dict) -> bytes:
    return json.dumps(message, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii") + b"\n"


def _failure(error: Exception) -> tuple[str, str]:
    detail = str(error)
    lower = detail.casefold()
    if isinstance(error, WorkerFailed):
        reason = error.reason
    elif isinstance(error, TimeoutError):
        reason = "timeout"
    elif isinstance(error, WorkerExited):
        reason = "worker_crash"
    elif isinstance(error, MemoryError) or any(
        text in lower for text in ("out of memory", "failed to allocate", "cudamalloc failed")
    ):
        reason = "out_of_memory"
    else:
        reason = "backend_error"
    return reason, (detail or type(error).__name__)[:512]


def _remaining(deadline: float) -> float:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError("worker deadline expired")
    return remaining


def _ready(selector, deadline):
    if not selector.select(_remaining(deadline)):
        raise TimeoutError("worker deadline expired")


class WorkerProcess:
    """Own the child and enforce deadlines across spawn, pipe I/O and inference."""

    def __init__(self, model_id: str | None = None, artifacts_dir: Path | None = None, *,
                 grammar_enabled: bool = True, audit_log: Path | None = None,
                 command: list[str] | None = None):
        if (model_id is None) != (artifacts_dir is None) or (command is not None and model_id is not None):
            raise ValueError("supply a model with artifacts, or a backend command")
        self._cwd = Path(__file__).resolve().parents[2] if command is None else None
        self._command = list(command) if command is not None else [
            sys.executable, "-m", "ai_interviewer.llm.worker_process",
        ]
        if model_id is not None:
            self._command.extend(["--model", model_id, "--artifacts", str(artifacts_dir.resolve())])
            if not grammar_enabled:
                self._command.append("--grammar-off")
        self._settings = (inference_settings(model_id, grammar_enabled) if model_id is not None
                          else {"backend": "fake" if command is None else "custom"})
        self._audit_log = audit_log
        self._process = None
        self._retiring = None
        self._load_result = None
        self._lock = Lock()

    @property
    def pid(self) -> int | None:
        process = self._process
        return process.pid if process is not None and process.poll() is None else None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _stop(self) -> None:
        process = self._process
        self._process = None
        self._load_result = None
        if process is not None:
            process.kill()
            process.stdin.close()
            process.stdout.close()
            try:
                process.wait(timeout=0.1)
            except subprocess.TimeoutExpired:
                # SIGKILL can be pending during uninterruptible filesystem or driver I/O.
                # Reap asynchronously so a hung child cannot block a harness reply.
                from threading import Thread
                self._retiring = process
                Thread(target=process.wait, daemon=True).start()

    def close(self) -> None:
        with self._lock:
            self._stop()

    def _exchange(self, message: dict, deadline: float) -> dict:
        process = self._process
        cap = LIMITS["protocol_bytes"]
        request = _wire(message)
        if len(request) > cap:
            raise ValueError("worker request exceeds pipe limit")
        with DefaultSelector() as selector:
            writer = process.stdin.fileno()
            selector.register(writer, EVENT_WRITE)
            pending = memoryview(request)
            while pending:
                _ready(selector, deadline)
                try:
                    pending = pending[os.write(writer, pending):]
                except BlockingIOError:
                    continue
                except BrokenPipeError as error:
                    raise WorkerExited("worker closed its request pipe") from error
            selector.unregister(writer)

            reader = process.stdout.fileno()
            selector.register(reader, EVENT_READ)
            chunks = bytearray()
            while not chunks.endswith(b"\n"):
                if len(chunks) >= cap:
                    raise WorkerExited("oversized worker reply")
                _ready(selector, deadline)
                try:
                    data = os.read(reader, min(65536, cap - len(chunks)))
                except BlockingIOError:
                    continue
                if not data:
                    raise WorkerExited(f"worker closed its response pipe (exit {process.poll()})")
                chunks.extend(data)

        _remaining(deadline)
        try:
            response = json.loads(chunks)
        except ValueError as error:
            raise WorkerExited("malformed worker reply") from error
        if not isinstance(response, dict):
            raise WorkerExited("worker reply is not an object")
        if "failure" in response:
            raise WorkerFailed(response["failure"], response["detail"])
        return response

    def _ensure_loaded(self, deadline: float) -> LoadResult:
        if self._process is not None and self._process.poll() is not None:
            self._stop()
        if self._process is None:
            if self._retiring is not None:
                # A killed CUDA worker can take seconds to release the GPU. Wait for it within
                # this request's own deadline, and never start a second worker beside it.
                try:
                    self._retiring.wait(timeout=_remaining(deadline))
                except subprocess.TimeoutExpired:
                    raise WorkerFailed("worker_busy",
                                       "previous worker has not exited after SIGKILL") from None
                self._retiring = None
            _remaining(deadline)
            started = monotonic()
            env = dict(os.environ, **OFFLINE_ENV)
            if self._audit_log is not None:
                env[AUDIT_LOG_ENV] = str(self._audit_log.resolve())
            process = subprocess.Popen(self._command, env=env, cwd=self._cwd, stdin=subprocess.PIPE,
                                       stdout=subprocess.PIPE, bufsize=0)
            self._process = process
            os.set_blocking(process.stdin.fileno(), False)
            os.set_blocking(process.stdout.fileno(), False)
            payload = self._exchange({"op": "load"}, deadline)
            self._load_result = replace(LoadResult(**payload), wall_seconds=monotonic() - started)
        return self._load_result

    def load(self) -> LoadResult:
        started = monotonic()
        deadline = started + LIMITS["load_seconds"]
        if not self._lock.acquire(timeout=LIMITS["load_seconds"]):
            return LoadResult(wall_seconds=monotonic() - started, error="timeout",
                              error_detail="worker busy")
        try:
            return self._ensure_loaded(deadline)
        except Exception as error:
            reason, detail = _failure(error)
            self._stop()
            return LoadResult(wall_seconds=monotonic() - started, error=reason, error_detail=detail)
        finally:
            self._lock.release()

    def choice_probs(self, prompt: str, prefix: str, choices: tuple[str, ...], *,
                     deadline_s: float = LIMITS["call_seconds"]) -> dict[str, float]:
        validate_limits(1, deadline_s)
        deadline = monotonic() + min(deadline_s, LIMITS["call_seconds"])
        if not self._lock.acquire(timeout=_remaining(deadline)):
            raise TimeoutError("worker busy")
        try:
            loaded = self._ensure_loaded(deadline)
            if loaded.error:
                raise WorkerFailed(loaded.error, loaded.error_detail or "model load failed")
            reply = self._exchange({
                "op": "choice_probs", "prompt": prompt, "prefix": prefix, "choices": choices,
                "deadline_s": _remaining(deadline),
            }, deadline)
            probabilities = reply.get("probabilities")
            if (not isinstance(probabilities, dict) or probabilities.keys() != set(choices)
                    or any(type(p) not in (float, int) or not isfinite(p) or not 0 <= p <= 1
                           for p in probabilities.values())
                    or sum(probabilities.values()) > 1 + 1e-12):
                raise WorkerExited("worker returned an invalid choice distribution")
            return probabilities
        except Exception:
            self._stop()
            raise
        finally:
            self._lock.release()

    def complete(self, prompt: str, *, schema: dict, max_tokens: int,
                 deadline_s: float) -> CompletionResult:
        started = monotonic()
        inputs = {"input_sha256": text_sha256(prompt), "settings": self._settings}
        try:
            validate_limits(max_tokens, deadline_s)
        except (ValueError, TimeoutError) as error:
            return CompletionResult(**inputs, wall_seconds=monotonic() - started,
                                    error="timeout" if isinstance(error, TimeoutError) else "invalid_request",
                                    error_detail=str(error))

        deadline = started + min(deadline_s, LIMITS["call_seconds"])
        locked = False
        try:
            locked = self._lock.acquire(timeout=_remaining(deadline))
            if not locked:
                raise TimeoutError("worker busy")
            load = self._ensure_loaded(deadline)
            if load.error is not None:
                raise WorkerFailed(load.error, load.error_detail or "model load failed")
            reply = self._exchange({
                "op": "complete", "prompt": prompt, "schema": schema, "max_tokens": max_tokens,
                "deadline_s": _remaining(deadline),
            }, deadline)
            result = CompletionResult(**reply)
            if result.input_sha256 != inputs["input_sha256"]:
                raise WorkerExited("worker returned the wrong prompt hash")
            if result.error in {"out_of_memory", "timeout", "worker_crash"}:
                self._stop()
            return replace(result, wall_seconds=monotonic() - started)
        except Exception as error:
            reason, detail = _failure(error)
            if locked:
                self._stop()
            return CompletionResult(**inputs, wall_seconds=monotonic() - started,
                                    error=reason, error_detail=detail)
        finally:
            if locked:
                self._lock.release()


def serve(backend_factory: Callable[[], Backend]) -> None:
    # Retain the original pipe for protocol frames. Redirect fd 1 as well as
    # Python's stdout, so native library output can never write into the pipe.
    sys.stdout.flush()
    with os.fdopen(os.dup(sys.stdout.fileno()), "wb") as reply_stream:
        os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
        install_offline_guard()
        backend = None
        try:
            for line in iter(lambda: sys.stdin.buffer.readline(LIMITS["protocol_bytes"] + 1), b""):
                failed = False
                try:
                    if len(line) > LIMITS["protocol_bytes"] or not line.endswith(b"\n"):
                        raise ValueError("invalid worker request size")
                    request = json.loads(line)
                    operation = request.pop("op")
                    if operation == "load" and backend is None:
                        backend = backend_factory()
                        result = backend.load()
                    elif operation == "complete" and backend is not None:
                        result = backend.complete(**request)
                    elif operation == "choice_probs" and backend is not None:
                        result = {"probabilities": backend.choice_probs(**request)}
                    else:
                        raise ValueError("unexpected worker operation")
                    frame = _wire(result if operation == "choice_probs" else asdict(result))
                    if len(frame) > LIMITS["protocol_bytes"]:
                        raise ValueError("worker output exceeds pipe limit")
                except Exception as error:
                    reason, detail = _failure(error)
                    frame = _wire({"failure": reason, "detail": detail})
                    failed = True
                reply_stream.write(frame)
                reply_stream.flush()
                if failed:
                    return
        finally:
            if backend is not None:
                backend.close()


def _main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--model")
    parser.add_argument("--artifacts", type=Path)
    parser.add_argument("--grammar-off", action="store_true")
    options = parser.parse_args()
    if options.model is None:
        serve(FakeBackend)
    else:
        serve(lambda: LlamaCppBackend(options.model, options.artifacts,
                                     grammar_enabled=not options.grammar_off))


if __name__ == "__main__":
    _main()
