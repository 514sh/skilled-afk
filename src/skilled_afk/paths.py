"""Filesystem locations for skilled-afk state.

Centralizes XDG-style path resolution so tests, the CLI, and the feedback
writer all agree on where things live. Honors `SAFK_HOME` for the package
root (used in tests + by the installer) and falls back to `$HOME/.local/share/skilled-afk`.
"""

from __future__ import annotations

import os
from pathlib import Path


def safk_home() -> Path:
    """Return the package's data directory root.

    Resolution order:
    1. `SAFK_HOME` env var (if set and non-empty)
    2. `$HOME/.local/share/skilled-afk` (XDG_DATA_HOME convention)
    """
    override = os.environ.get("SAFK_HOME")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".local" / "share" / "skilled-afk"


def feedback_file() -> Path:
    """Return the path to `feedback.jsonl`, creating the parent dir on demand."""
    path = safk_home() / "feedback.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def requests_dir() -> Path:
    """Return the directory where generated workflows are cached by request_id.

    `create` writes one JSON file per request (`<uuid>.json`); `feedback`
    reads it back to fill the row's `generated_workflow_json` field. The
    directory lives under `safk_home()` so the test fixture's `SAFK_HOME`
    override points at both.
    """
    path = safk_home() / "requests"
    path.mkdir(parents=True, exist_ok=True)
    return path


def request_file(request_id: str) -> Path:
    """Return the sidecar file path for a given request_id.

    The id is expected to be a UUID string; we accept whatever the caller
    passes and let the file write raise if it contains path separators.
    """
    return requests_dir() / f"{request_id}.json"


def config_dir() -> Path:
    """Return the path to the config directory (XDG config)."""
    return Path.home() / ".config" / "skilled-afk"


def config_file() -> Path:
    """Return the path to the JSON config file.

    Honors `SAFK_CONFIG` env var (per FR-8) and falls back to
    `~/.config/skilled-afk/config.json`.
    """
    override = os.environ.get("SAFK_CONFIG")
    if override:
        return Path(override).expanduser()
    return config_dir() / "config.json"
