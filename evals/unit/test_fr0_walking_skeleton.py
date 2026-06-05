"""
FR-0: Walking Skeleton — end-to-end with mock model
Acceptance:
  - CLI binary is invokable from PATH
  - `skilled-afk create --prompt "..."` returns a JSON workflow on stdout, exits 0
  - Output passes the local validator
  - `skilled-afk feedback <request_id> --accept` appends a row to feedback.jsonl
  - No network calls in this path

Layer: unit
Spec: spec.md (FR-0)
"""
import json
import time
import uuid

import pytest


def test_create_with_mock_returns_valid_json(cli_runner, sample_config_path, valid_workflow, monkeypatch):
    """Walking Skeleton: create with mock backend returns a valid workflow JSON on stdout."""
    from skilled_afk.models.backend import MockBackend
    monkeypatch.setattr(
        MockBackend, "generate", lambda self, prompt, system_prompt: valid_workflow
    )

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["create", "--prompt", "ping google"])

    assert result.exit_code == 0, f"stderr: {result.stderr}"
    output = json.loads(result.stdout)
    assert "nodes" in output
    assert "connections" in output
    assert "settings" in output


def test_create_output_passes_validator(cli_runner, sample_config_path, valid_workflow, monkeypatch):
    from skilled_afk.models.backend import MockBackend
    monkeypatch.setattr(
        MockBackend, "generate", lambda self, prompt, system_prompt: valid_workflow
    )

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["create", "--prompt", "ping google"])

    assert result.exit_code == 0
    output = json.loads(result.stdout)

    from skilled_afk.validator import validate
    assert validate(output) == []


def test_feedback_accept_appends_row(cli_runner, sample_config_path, feedback_file_path):
    """feedback <id> --accept appends a row to feedback.jsonl."""
    from skilled_afk.cli import app
    request_id = "00000000-0000-4000-8000-000000000001"

    result = cli_runner.invoke(app, ["feedback", request_id, "--accept"])

    assert result.exit_code == 0
    assert feedback_file_path.exists()
    rows = [json.loads(line) for line in feedback_file_path.read_text().splitlines() if line]
    assert len(rows) == 1
    assert rows[0]["user_action"] == "accepted"


def test_create_generates_uuid4_request_id(cli_runner, sample_config_path, valid_workflow, monkeypatch):
    from skilled_afk.models.backend import MockBackend
    monkeypatch.setattr(
        MockBackend, "generate", lambda self, prompt, system_prompt: valid_workflow
    )

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["create", "--prompt", "ping"])

    output = json.loads(result.stdout)
    assert "request_id" in output
    parsed = uuid.UUID(output["request_id"])
    assert parsed.version == 4


def test_no_network_in_walking_skeleton(cli_runner, sample_config_path, valid_workflow, monkeypatch):
    """FR-0 acceptance: no network calls in the mock-backend create path."""
    import httpx

    def fail_on_network(*args, **kwargs):
        raise AssertionError("Network call attempted in walking skeleton path")

    monkeypatch.setattr(httpx.Client, "get", fail_on_network)
    monkeypatch.setattr(httpx.Client, "post", fail_on_network)

    from skilled_afk.models.backend import MockBackend
    monkeypatch.setattr(
        MockBackend, "generate", lambda self, prompt, system_prompt: valid_workflow
    )

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["create", "--prompt", "ping"])
    assert result.exit_code == 0


def test_walking_skeleton_completes_quickly(cli_runner, sample_config_path, valid_workflow, monkeypatch):
    """NFR-1: mock-backend create returns in <1s median."""
    from skilled_afk.models.backend import MockBackend
    monkeypatch.setattr(
        MockBackend, "generate", lambda self, prompt, system_prompt: valid_workflow
    )

    from skilled_afk.cli import app
    start = time.monotonic()
    result = cli_runner.invoke(app, ["create", "--prompt", "ping"])
    elapsed = time.monotonic() - start

    assert result.exit_code == 0
    assert elapsed < 1.0, f"create took {elapsed:.3f}s, expected <1s"
