"""JSON config loader.

The config file (default `~/.config/skilled-afk/config.json`, overridable
via `SAFK_CONFIG`) describes the n8n target, the model to use, and the
inference backend. `load_config` returns a fully-typed `AppConfig` pydantic
model; `get_backend` maps the `inference.backend` field to a concrete
`ModelBackend` instance.

This is the v0 minimum needed to make FR-0 / FR-3 / FR-4 work; FR-8 will
harden validation messages, add `config.example.json` shipping, and pin
all default values.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from skilled_afk.models.backend import LlamaCppBackend, MockBackend

# --- Public config model ---


class N8NConfig(BaseModel):
    """n8n REST target settings."""

    model_config = ConfigDict(extra="ignore")

    base_url: str = Field(..., description="Full base URL, e.g. http://localhost:5678/api/v1")
    api_key: str = Field(..., description="X-N8N-API-KEY header value")


class ModelConfig(BaseModel):
    """Hugging Face model settings."""

    model_config = ConfigDict(extra="ignore")

    repo_id: str = Field(..., description="HF repo id, e.g. 'skilled-afk/qwen2.5-coder-1.5b-gguf'")
    # Pin a concrete revision by default (FR-7 acceptance: not 'latest').
    revision: str = Field(default="main", description="HF revision (git ref); pinned, not 'latest'")
    quantization: str = Field(default="Q4_K_M", description="GGUF quantization tag")


class InferenceConfig(BaseModel):
    """Backend selection for the model layer."""

    model_config = ConfigDict(extra="ignore")

    backend: Literal["mock", "llama-cpp"] = Field(
        default="mock",
        description="Which ModelBackend implementation to use",
    )


class FeedbackConfig(BaseModel):
    """Feedback writer selection (FR-6)."""

    model_config = ConfigDict(extra="ignore")

    writer: Literal["local", "noop"] = Field(
        default="local",
        description="Which FeedbackWriter to use (local JSONL vs in-memory no-op)",
    )


class AppConfig(BaseModel):
    """Top-level config — the root document loaded from JSON."""

    model_config = ConfigDict(extra="ignore")

    n8n: N8NConfig
    model: ModelConfig
    inference: InferenceConfig = Field(default_factory=InferenceConfig)
    feedback: FeedbackConfig = Field(default_factory=FeedbackConfig)


# --- Public API ---


def load_config(path: str | os.PathLike[str] | None = None) -> AppConfig:
    """Load + validate a config file.

    Args:
        path: Optional explicit path. When omitted, honors `SAFK_CONFIG`
            (per FR-8) and falls back to `~/.config/skilled-afk/config.json`.

    Raises:
        FileNotFoundError: When the resolved path does not exist.
        pydantic.ValidationError: When the file is parseable as JSON but
            does not satisfy the schema (missing required field, wrong
            type, etc.).
        json.JSONDecodeError: When the file is not valid JSON.
    """
    resolved = Path(path) if path is not None else _default_config_path()
    raw: str = resolved.read_text(encoding="utf-8")
    data: Any = json.loads(raw)
    return AppConfig.model_validate(data)


def get_backend(config: AppConfig) -> MockBackend | LlamaCppBackend:
    """Return a ModelBackend instance matching `config.inference.backend`.

    Adding a new backend is a one-line change here.
    """
    if config.inference.backend == "llama-cpp":
        return LlamaCppBackend(
            repo_id=config.model.repo_id,
            revision=config.model.revision,
        )
    return MockBackend()


# --- Internals ---


def _default_config_path() -> Path:
    """Resolve the default config path; honors `SAFK_CONFIG` env var."""
    override = os.environ.get("SAFK_CONFIG")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".config" / "skilled-afk" / "config.json"


__all__ = [
    "AppConfig",
    "FeedbackConfig",
    "InferenceConfig",
    "ModelConfig",
    "N8NConfig",
    "get_backend",
    "load_config",
]
