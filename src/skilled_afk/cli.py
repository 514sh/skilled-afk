"""skilled-afk CLI — the user-facing surface.

Five subcommands (per FR-2):
  - create      : prompt → model → validate → optional POST to n8n
  - list        : GET /api/v1/workflows?limit=100
  - get         : GET /api/v1/workflows/{id}
  - feedback    : append a row to feedback.jsonl
  - device-info : print detected device class + chosen backend + quantization

Errors are emitted to stderr as structured JSON
`{"error": "<code>", "message": "...", "details": {...}}` per FR-2.

v0 only fully implements `create` and `feedback`; the other subcommands
are minimal stubs that are enough to make `skilled-afk --help` list all
five commands. Each FR hardens its own subcommand.
"""

from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path
from typing import Any, NoReturn

import typer

from skilled_afk import JSONDict
from skilled_afk.config import AppConfig, get_backend, load_config
from skilled_afk.feedback.writer import (
    FeedbackError,
    LocalJSONLWriter,
    build_feedback_row,
    parse_request_id,
    validate_row,
)
from skilled_afk.models.backend import SYSTEM_PROMPT, ModelBackend
from skilled_afk.n8n import N8NClient, N8NError
from skilled_afk.paths import feedback_file
from skilled_afk.request_store import (
    RequestStoreError,
    load_workflow,
    save_workflow,
)
from skilled_afk.validator import ValidationError, validate

app = typer.Typer(
    name="skilled-afk",
    help="Convert natural-language prompts into n8n workflow JSON.",
    no_args_is_help=True,
    add_completion=False,
    # Disable rich so `--help` output is plain text. Rich's box-drawing
    # characters confuse naive test parsers and add no value in a CLI
    # whose primary consumers are humans + JSON tools.
    rich_markup_mode=None,
    pretty_exceptions_enable=False,
)


# ---------- Error reporting ----------


def emit_error(code: str, message: str, details: JSONDict | None = None) -> NoReturn:
    """Print a structured error JSON to stderr and exit with code 1.

    The shape is stable per FR-2:
    `{"error": "<code>", "message": "<human readable>", "details": {...}}`
    """
    payload: dict[str, Any] = {"error": code, "message": message}
    if details is not None:
        payload["details"] = details
    sys.stderr.write(json.dumps(payload, separators=(",", ":")) + "\n")
    raise typer.Exit(code=1)


def emit_validation_errors(errors: list[ValidationError]) -> NoReturn:
    """Specialized error emitter for validator failures (keeps the schema stable)."""
    emit_error(
        code="validation_failed",
        message=f"workflow failed validation ({len(errors)} error(s))",
        details={"reasons": errors},
    )


# ---------- Config loading ----------


def _load_or_die(path: Path | None = None) -> AppConfig:
    """Load config; emit a structured error and exit if it fails."""
    try:
        return load_config(str(path) if path else None)
    except FileNotFoundError as exc:
        emit_error(
            code="config_missing",
            message=f"config file not found at {exc.filename!r}; copy config.example.json",
            details={"path": str(exc.filename)},
        )
    except json.JSONDecodeError as exc:
        emit_error(
            code="config_invalid",
            message=f"config file is not valid JSON: {exc.msg}",
            details={"lineno": exc.lineno, "colno": exc.colno},
        )
    except Exception as exc:  # pydantic.ValidationError + anything else
        emit_error(
            code="config_invalid",
            message=f"config file failed validation: {exc}",
            details={},
        )


# ---------- create ----------


@app.command()
def create(
    prompt: str = typer.Option(
        ...,
        "--prompt",
        help="Natural-language description of the workflow.",
    ),
    post: bool = typer.Option(
        False,
        "--post",
        help="POST the generated workflow to the configured n8n instance.",
    ),
    request_id: str | None = typer.Option(
        None,
        "--request-id",
        help="Override the generated request_id (UUID4 by default).",
    ),
) -> None:
    """Generate a workflow from a prompt, validate it, and print to stdout."""
    config = _load_or_die()
    rid = request_id or str(uuid.uuid4())
    backend: ModelBackend = get_backend(config)
    try:
        workflow = backend.generate(prompt, SYSTEM_PROMPT)
    except Exception as exc:
        emit_error(
            code="model_failed",
            message=f"model backend raised: {exc}",
            details={"backend": config.inference.backend},
        )
    errors = validate(workflow)
    if errors:
        emit_validation_errors(errors)
    # Attach the request_id (and timing metadata) so feedback can reference it.
    workflow["request_id"] = rid
    # Persist the workflow to the sidecar store so the `feedback` command
    # can include it in the row (without forcing the user to pipe it back).
    try:
        save_workflow(rid, workflow)
    except RequestStoreError as exc:
        emit_error(
            code="request_store_write_failed",
            message=str(exc),
            details={"request_id": rid},
        )
    if post:
        try:
            with N8NClient(config.n8n.base_url, config.n8n.api_key) as client:
                response = client.create_workflow(workflow)
        except N8NError as exc:
            emit_error(
                code="n8n_post_failed",
                message=str(exc),
                details={"status_code": exc.status_code, **exc.details},
            )
        # Merge the n8n-assigned id/versionId into the stdout output.
        for key in ("id", "versionId"):
            if key in response:
                workflow[key] = response[key]
    _print_json(workflow)


# ---------- list / get (FR-5 — minimal v0 stub; FR hardens later) ----------


@app.command(name="list")
def list_workflows(
    cursor: str | None = typer.Option(
        None, "--cursor", help="Pagination cursor returned in a prior list response."
    ),
    limit: int = typer.Option(100, "--limit", help="Maximum number of workflows to return."),
) -> None:
    """List workflows from the configured n8n instance."""
    config = _load_or_die()
    try:
        with N8NClient(config.n8n.base_url, config.n8n.api_key) as client:
            response = client.list_workflows(limit=limit, cursor=cursor)
    except N8NError as exc:
        emit_error(
            code="n8n_list_failed",
            message=str(exc),
            details={"status_code": exc.status_code, **exc.details},
        )
    _print_json(response)


@app.command()
def get(
    workflow_id: str = typer.Argument(..., help="The n8n workflow id."),
) -> None:
    """Fetch a single workflow by id from the configured n8n instance."""
    config = _load_or_die()
    try:
        with N8NClient(config.n8n.base_url, config.n8n.api_key) as client:
            response = client.get_workflow(workflow_id)
    except N8NError as exc:
        emit_error(
            code="n8n_get_failed",
            message=str(exc),
            details={"status_code": exc.status_code, **exc.details},
        )
    _print_json(response)


# ---------- feedback ----------


@app.command()
def feedback(
    request_id_arg: str = typer.Argument(..., help="UUID of the prior create request."),
    accept: bool = typer.Option(False, "--accept", help="Mark the generated workflow as accepted."),
    reject: bool = typer.Option(False, "--reject", help="Mark the generated workflow as rejected."),
    edit: Path | None = typer.Option(
        None, "--edit", help="Path to an edited workflow JSON file to inline in the row."
    ),
) -> None:
    """Append a feedback row to the local JSONL dataset."""
    # Exactly one action flag is required.
    actions = [flag for flag in (accept, reject, edit is not None) if flag]
    if len(actions) != 1:
        emit_error(
            code="invalid_args",
            message="feedback requires exactly one of --accept, --reject, or --edit <file>",
        )
    try:
        rid = parse_request_id(request_id_arg)
    except FeedbackError as exc:
        emit_error(code="invalid_request_id", message=str(exc))
    user_action = "accepted" if accept else "rejected" if reject else "edited"
    edited_workflow_json: dict[str, Any] | None = None
    if edit is not None:
        try:
            edited_workflow_json = json.loads(edit.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            emit_error(
                code="edit_file_unreadable",
                message=f"could not read edited workflow from {edit}: {exc}",
            )
    # Look up the original generated workflow in the sidecar store.
    # Missing sidecar is OK: the FR-6 spec says feedback doesn't verify
    # that request_id was actually generated by create — agents may
    # construct feedback programmatically without a prior create.
    try:
        generated_workflow_json = load_workflow(rid) or {}
    except RequestStoreError as exc:
        emit_error(
            code="request_store_read_failed",
            message=str(exc),
            details={"request_id": rid},
        )
    row = build_feedback_row(
        request_id=rid,
        user_action=user_action,
        command="feedback",
        generated_workflow_json=generated_workflow_json,
        edited_workflow_json=edited_workflow_json,
    )
    # Row validation is the CLI's responsibility (the writer is dumb on
    # purpose — it just appends whatever it's given).
    problems = validate_row(row)
    if problems:
        emit_error(
            code="feedback_invalid",
            message="feedback row failed validation: " + "; ".join(problems),
        )
    try:
        LocalJSONLWriter(feedback_file()).write(row)
    except FeedbackError as exc:
        emit_error(code="feedback_invalid", message=str(exc))
    except OSError as exc:
        emit_error(
            code="feedback_write_failed",
            message=f"failed to write feedback row: {exc}",
            details={"path": str(feedback_file())},
        )


# ---------- device-info (FR-7 — minimal v0 stub) ----------


@app.command(name="device-info")
def device_info() -> None:
    """Print detected device class + chosen backend + quantization as JSON."""
    # v0 ships only MockBackend; FR-7 will add real device detection +
    # backend selection. The stub is good enough to make `device-info`
    # listable in `skilled-afk --help` and produce a parseable JSON blob.
    config = _load_or_die()
    info = {
        "device_class": _detect_device_class(),
        "backend": config.inference.backend,
        "quantization": config.model.quantization,
        "repo_id": config.model.repo_id,
        "revision": config.model.revision,
    }
    _print_json(info)


# ---------- Helpers ----------


def _print_json(payload: dict[str, Any]) -> None:
    """Write `payload` as a single JSON line to stdout. No trailing newline juggling."""
    sys.stdout.write(json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + "\n")


def _detect_device_class() -> str:
    """Best-effort device class detection for the `device-info` stub.

    v0 always returns "cpu" — MockBackend doesn't need real hardware info.
    FR-7 will replace this with actual detection (cuda/rocm/metal probes).
    """
    return "cpu"


# ---------- Entry point ----------


def main() -> None:
    """Console-script entry point declared in pyproject.toml.

    Delegates to the Typer app, which inspects `sys.argv` to choose the
    subcommand. Any uncaught exception is rendered as a structured stderr
    error (FR-2) and the process exits with a non-zero status.
    """
    try:
        app()
    except SystemExit:
        raise
    except Exception as exc:  # last-resort safety net
        emit_error(code="internal_error", message=str(exc))


if __name__ == "__main__":  # pragma: no cover
    main()
