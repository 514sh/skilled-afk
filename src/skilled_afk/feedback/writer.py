"""JSONL feedback writer.

`FeedbackWriter` is the abstract surface; `LocalJSONLWriter` is the v0
default. Each `write(row)` call appends one JSON line to the configured
path. Rows are validated for the minimum required fields before write —
missing required fields produce a `FeedbackError` (a non-zero CLI exit
maps to a structured error JSON on stderr).
"""

from __future__ import annotations

import json
import os
import socket
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from skilled_afk import JSONDict

REQUIRED_ROW_FIELDS: tuple[str, ...] = (
    "timestamp",
    "agent_id",
    "cli_version",
    "n8n_target",
    "command",
    "prompt",
    "model_endpoint",
    "generated_workflow_json",
    "duration_ms",
    "retry_count",
    "success",
    "user_action",
    "request_id",
)


def _detect_agent_id() -> str:
    """Pick a stable identifier for the agent invoking the CLI.

    Order:
    1. `SAFK_AGENT_ID` env var (explicit override)
    2. hostname (stable per-machine, anonymous)
    3. `unknown` (last resort)
    """
    override = os.environ.get("SAFK_AGENT_ID")
    if override:
        return override
    try:
        return socket.gethostname()
    except OSError:  # pragma: no cover — extremely unlikely
        return "unknown"


def _now_iso() -> str:
    """Return the current UTC time as an ISO-8601 string with `Z` suffix."""
    return datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _cli_version() -> str:
    """Resolve the running CLI version (kept lazy to avoid an import cycle)."""
    # Importing here avoids a circular import at package-load time.
    from skilled_afk import __version__

    return __version__


def build_feedback_row(
    request_id: str,
    user_action: str,
    command: str,
    prompt: str = "",
    n8n_target: str = "",
    model_endpoint: str = "",
    generated_workflow_json: JSONDict | None = None,
    edited_workflow_json: JSONDict | None = None,
    duration_ms: int = 0,
    retry_count: int = 0,
    success: bool = True,
    timestamp: str | None = None,
) -> JSONDict:
    """Construct a feedback row matching the FR-6 schema.

    All required FR-6 fields are filled in (with sensible defaults if the
    caller did not supply them). The result is a plain dict ready to be
    JSON-serialized by any writer.
    """
    row: dict[str, Any] = {
        "timestamp": timestamp or _now_iso(),
        "agent_id": _detect_agent_id(),
        "cli_version": _cli_version(),
        "n8n_target": n8n_target,
        "command": command,
        "prompt": prompt,
        "model_endpoint": model_endpoint,
        "generated_workflow_json": generated_workflow_json or {},
        "duration_ms": duration_ms,
        "retry_count": retry_count,
        "success": success,
        "user_action": user_action,
        "request_id": request_id,
    }
    if edited_workflow_json is not None:
        row["edited_workflow_json"] = edited_workflow_json
    return row


def validate_row(row: JSONDict) -> list[str]:
    """Return a list of human-readable problems with `row`; empty = OK."""
    problems: list[str] = []
    for field in REQUIRED_ROW_FIELDS:
        if field not in row:
            problems.append(f"missing required field: {field!r}")
    user_action = row.get("user_action")
    if user_action not in {"accepted", "rejected", "edited"}:
        problems.append(f"user_action must be one of accepted/rejected/edited, got {user_action!r}")
    return problems


# --- Writer interface ---


@runtime_checkable
class FeedbackWriter(Protocol):
    """Pluggable feedback sink. The CLI uses whatever is configured."""

    def write(self, row: dict[str, Any]) -> None:
        """Persist a single feedback row."""
        ...


# --- Local JSONL writer ---


class LocalJSONLWriter:
    """Appends one JSON object per line to a file on disk.

    The file is opened in append mode for every write (small, simple, and
    safe under concurrent invocations from the same user). The writer
    intentionally does **not** validate the row — that's the CLI's job
    (via `build_feedback_row`). On any I/O error the underlying `OSError`
    propagates — the CLI catches it and exits non-zero with a structured
    error.
    """

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)

    def write(self, row: dict[str, Any]) -> None:
        """Append `row` to the JSONL file as a single line.

        The row must be JSON-serializable. If it isn't, the `TypeError`
        from `json.dumps` propagates — that's the right behavior, since
        a non-serializable row is a programming error in the CLI.
        """
        line = json.dumps(row, separators=(",", ":"), ensure_ascii=False)
        # `newline=""` is the recommended mode for line-based writes on
        # all platforms — it disables universal newlines, so we get
        # exactly the bytes we write.
        with self.path.open("a", encoding="utf-8", newline="") as fh:
            fh.write(line + "\n")


# --- No-op writer (tests) ---


class NoOpWriter:
    """A writer that accepts rows but writes nothing.

    Useful in tests that want to exercise the feedback command's
    validation paths without touching the filesystem.
    """

    def write(self, row: dict[str, Any]) -> None:
        # We deliberately do not call `validate_row` here — NoOp is for
        # tests that may pass partial rows on purpose.
        del row


# --- Errors ---


class FeedbackError(Exception):
    """Raised when a feedback row cannot be written."""


# --- CLI helpers (imported from cli.py to keep public surface narrow) ---


def parse_request_id(raw: str) -> str:
    """Validate and normalize a request_id supplied to the `feedback` command.

    Accepts a canonical UUID4 string. Returns the same string on success;
    raises `FeedbackError` on anything that doesn't parse as a UUID.
    """
    try:
        parsed = uuid.UUID(raw)
    except (ValueError, AttributeError) as exc:
        raise FeedbackError(
            f"request_id must be a UUID, got {raw!r}",
        ) from exc
    return str(parsed)
