"""
FR-6: `feedback` subcommand + JSONL writer (integration)
Acceptance: full feedback command flow — accept/reject/edit, JSONL file is created with right content

Layer: integration
Spec: spec.md (FR-6)
"""
import json
from pathlib import Path

import pytest


def test_feedback_accept_creates_file_and_writes_row(
    cli_runner, sample_config_path, feedback_file_path
):
    """End-to-end: feedback --accept creates the JSONL file and writes a row."""
    from skilled_afk.cli import app
    request_id = "00000000-0000-4000-8000-000000000aaa"

    result = cli_runner.invoke(app, ["feedback", request_id, "--accept"])
    assert result.exit_code == 0

    assert feedback_file_path.exists()
    rows = [json.loads(line) for line in feedback_file_path.read_text().splitlines() if line]
    assert len(rows) == 1
    assert rows[0]["user_action"] == "accepted"
    assert "timestamp" in rows[0]
    assert "cli_version" in rows[0]


def test_feedback_reject_writes_rejected_row(cli_runner, sample_config_path, feedback_file_path):
    from skilled_afk.cli import app
    request_id = "00000000-0000-4000-8000-000000000bbb"

    result = cli_runner.invoke(app, ["feedback", request_id, "--reject"])
    assert result.exit_code == 0

    rows = [json.loads(line) for line in feedback_file_path.read_text().splitlines() if line]
    assert rows[0]["user_action"] == "rejected"


def test_feedback_edit_reads_file_and_inlines_workflow(
    cli_runner, sample_config_path, feedback_file_path, valid_workflow, tmp_path
):
    """`--edit <file>` reads the edited workflow from disk and inlines it in the row."""
    edit_file = tmp_path / "edited.json"
    edit_file.write_text(json.dumps(valid_workflow))

    from skilled_afk.cli import app
    request_id = "00000000-0000-4000-8000-000000000ccc"

    result = cli_runner.invoke(
        app, ["feedback", request_id, "--edit", str(edit_file)]
    )
    assert result.exit_code == 0

    rows = [json.loads(line) for line in feedback_file_path.read_text().splitlines() if line]
    assert rows[0]["user_action"] == "edited"
    assert rows[0]["edited_workflow_json"] == valid_workflow


def test_multiple_feedback_calls_append_to_same_file(
    cli_runner, sample_config_path, feedback_file_path
):
    """Multiple feedback calls should append to the same JSONL file (not overwrite)."""
    from skilled_afk.cli import app
    for i in range(3):
        rid = f"00000000-0000-4000-8000-00000000000{i}"
        cli_runner.invoke(app, ["feedback", rid, "--accept"])

    rows = [json.loads(line) for line in feedback_file_path.read_text().splitlines() if line]
    assert len(rows) == 3
