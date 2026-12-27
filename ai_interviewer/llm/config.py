"""Pinned artifacts and inference limits shared by the adapter and experiments."""

import hashlib
from hmac import compare_digest
import json
import os
from pathlib import Path


REGISTRY_PATH = Path(__file__).with_name("models.json")
REGISTRY = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
RUNTIME = REGISTRY["runtime"]
LIMITS = REGISTRY["limits"]
MODELS = REGISTRY["models"]
# M1b settings variants (2026-12-24): each names a registered base model and changes one
# setting. They reuse the base model's verified artifacts, so no weights are duplicated.
VARIANTS = REGISTRY.get("variants", {})
_VARIANT_KEYS = {"model", "load", "prompt", "few_shot", "styles", "note"}
_LOAD_KEYS = {"flash_attn", "type_k", "type_v"}
_PROMPTS = {"current", "after_data", "strict", "skeptic", "after_data_skeptic"}


def base_model(model_id: str) -> str:
    """The registered model whose artifacts a model or settings variant uses."""
    if model_id in MODELS:
        return model_id
    if model_id not in VARIANTS:
        raise ValueError(f"unknown model {model_id!r}")
    variant = VARIANTS[model_id]
    if (set(variant) - _VARIANT_KEYS or variant.get("model") not in MODELS
            or set(variant.get("load", {})) - _LOAD_KEYS
            or variant.get("prompt", "current") not in _PROMPTS
            or variant.get("few_shot", 0) not in {0, 2}
            or not set(variant.get("styles", ["F", "C"])) <= {"F", "C"}):
        raise ValueError(f"invalid settings variant {model_id!r}")
    return variant["model"]


def variant_settings(model_id: str) -> dict:
    """Load overrides, prompt layout, few-shot count and styles; the M1 defaults for a base model."""
    base_model(model_id)
    variant = VARIANTS.get(model_id, {})
    return {"load": dict(variant.get("load", {})), "prompt": variant.get("prompt", "current"),
            "few_shot": variant.get("few_shot", 0), "styles": tuple(variant.get("styles", ("F", "C")))}


def known_models() -> tuple[str, ...]:
    return (*MODELS, *VARIANTS)


def model_folder(artifacts_dir: Path, model_id: str) -> Path:
    return artifacts_dir / "models" / base_model(model_id)


CHECKED_ENV = "AI_INTERVIEWER_CHECKED_MODEL"


def file_state(path: Path, sha256: str) -> str:
    """What must stay the same after a file was checked: its place, size, time and expected content."""
    place = path.resolve()
    stat = place.stat()
    return f"{place}|{stat.st_size}|{stat.st_mtime_ns}|{stat.st_ino}|{sha256}"


def already_checked(path: Path, sha256: str) -> bool:
    """True when the notebook's setup cell checked this very file earlier in the session."""
    checked = os.environ.get(CHECKED_ENV)
    return bool(checked) and checked == file_state(path, sha256)


def verify_file(path: Path, expected_sha256: str, *, size: int | None = None) -> None:
    """Stream artifact integrity checks without materializing weights in RAM."""
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        total = 0
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            total += len(block)
            if size is not None and total > size:
                raise ValueError(f"size mismatch for {path}")
            digest.update(block)
    if size is not None and total != size:
        raise ValueError(f"size mismatch for {path}")
    if not compare_digest(digest.hexdigest(), expected_sha256):
        raise ValueError(f"SHA-256 mismatch for {path}")
