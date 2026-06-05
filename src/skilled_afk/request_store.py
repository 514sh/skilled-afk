"""Sidecar store: persists each generated workflow by request_id.

`create` writes one JSON file per request (`<request_id>.json`) to
`$SAFK_HOME/requests/` (or `~/.local/share/skilled-afk/requests/`). The
`feedback` command reads it back to populate the row's
`generated_workflow_json` field, so the training-data row contains the
workflow the user actually saw.

The store is intentionally tiny: write a JSON file, read it back. Future
versions can add a TTL / cache eviction policy.
"""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from skilled_afk import JSONDict
from skilled_afk.paths import request_file


class RequestStoreError(Exception):
    """Raised when a sidecar read/write fails."""


def save_workflow(request_id: str, workflow: JSONDict) -> Path:
    """Persist `workflow` to the sidecar file for `request_id`.

    Writes are atomic: write to a temp file in the same directory, then
    `os.replace` over the destination. This avoids leaving a half-written
    file if the process is killed mid-write.
    """
    target = request_file(request_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(workflow, separators=(",", ":"), ensure_ascii=False)
    try:
        # `dirs=True` keeps the temp file in the same directory so the
        # `os.replace` is atomic (cross-device `rename` is not).
        fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=target.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp_path, target)
        except Exception:
            # Best-effort cleanup of the temp file on failure.
            with contextlib.suppress(OSError):
                os.unlink(tmp_path)
            raise
    except OSError as exc:
        raise RequestStoreError(
            f"failed to save workflow sidecar to {target}: {exc}",
        ) from exc
    return target


def load_workflow(request_id: str) -> JSONDict | None:
    """Load the sidecar workflow for `request_id`; return `None` if missing."""
    path = request_file(request_id)
    if not path.exists():
        return None
    try:
        raw = path.read_text(encoding="utf-8")
        result: dict[str, Any] = json.loads(raw)
        return result
    except (OSError, json.JSONDecodeError) as exc:
        raise RequestStoreError(
            f"failed to load workflow sidecar from {path}: {exc}",
        ) from exc


__all__ = ["RequestStoreError", "load_workflow", "save_workflow"]
