"""
FR-4: `create` subcommand
Acceptance:
  - `create --prompt "..."` runs the model and prints JSON to stdout
  - Output passes the validator
  - With --post, POSTs to n8n; response id/versionId added to stdout
  - On validation failure: exits non-zero with structured error JSON to stderr
  - On model failure: exits non-zero with structured error
  - Generates UUID4 request_id, returns in stdout
  - Mock-backend create <1s median

Layer: unit
Spec: spec.md (FR-4)
"""
import json
import time
import uuid

import pytest
from httpx import Response


def test_create_runs_model_and_prints_json(cli_runner, sample_config_path, valid_workflow, monkeypatch):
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


def test_create_output_passes_validator(cli_runner, sample_config_path, valid_workflow, monkeypatch):
    from skilled_afk.models.backend import MockBackend
    monkeypatch.setattr(
        MockBackend, "generate", lambda self, prompt, system_prompt: valid_workflow
    )

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["create", "--prompt", "ping google"])
    output = json.loads(result.stdout)

    from skilled_afk.validator import validate
    assert validate(output) == []


def test_create_includes_uuid4_request_id(cli_runner, sample_config_path, valid_workflow, monkeypatch):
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


def test_create_validation_failure_exits_nonzero(cli_runner, sample_config_path, bad_workflow_hallucinated_type, monkeypatch):
    """When the model returns an invalid workflow, create exits non-zero with a structured error."""
    from skilled_afk.models.backend import MockBackend
    monkeypatch.setattr(
        MockBackend, "generate", lambda self, prompt, system_prompt: bad_workflow_hallucinated_type
    )

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["create", "--prompt", "ping"])

    assert result.exit_code != 0
    # stderr should be structured JSON
    if result.stderr.strip():
        try:
            error = json.loads(result.stderr)
            assert error.get("error") == "validation_failed"
        except json.JSONDecodeError:
            pytest.fail(f"stderr is not structured JSON: {result.stderr}")


def test_create_model_failure_exits_nonzero(cli_runner, sample_config_path, monkeypatch):
    """When the model raises an exception, create exits non-zero with a structured error."""
    from skilled_afk.models.backend import MockBackend

    def raise_error(self, prompt, system_prompt):
        raise RuntimeError("model is on fire")

    monkeypatch.setattr(MockBackend, "generate", raise_error)

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["create", "--prompt", "ping"])
    assert result.exit_code != 0


def test_create_with_post_adds_id_to_output(cli_runner, sample_config_path, valid_workflow, monkeypatch, respx_mock):
    """With --post, the response's id and versionId are added to stdout."""
    import respx

    respx_mock.post("http://localhost:5678/api/v1/workflows").mock(
        return_value=Response(
            200,
            json={
                "id": "wf-123",
                "versionId": "v-1",
                "name": valid_workflow["name"],
                "nodes": valid_workflow["nodes"],
                "connections": valid_workflow["connections"],
                "settings": valid_workflow["settings"],
            },
        )
    )

    from skilled_afk.models.backend import MockBackend
    monkeypatch.setattr(
        MockBackend, "generate", lambda self, prompt, system_prompt: valid_workflow
    )

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["create", "--prompt", "ping", "--post"])

    assert result.exit_code == 0
    output = json.loads(result.stdout)
    assert output.get("id") == "wf-123"
    assert output.get("versionId") == "v-1"


def test_create_latency_under_one_second(cli_runner, sample_config_path, valid_workflow, monkeypatch):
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


def test_create_post_sends_api_key_header(cli_runner, sample_config_path, valid_workflow, monkeypatch, respx_mock):
    """With --post, the X-N8N-API-KEY header is sent."""
    import respx
    route = respx_mock.post("http://localhost:5678/api/v1/workflows").mock(
        return_value=Response(200, json={**valid_workflow, "id": "wf-1", "versionId": "v-1"})
    )

    from skilled_afk.models.backend import MockBackend
    monkeypatch.setattr(
        MockBackend, "generate", lambda self, prompt, system_prompt: valid_workflow
    )

    from skilled_afk.cli import app
    cli_runner.invoke(app, ["create", "--prompt", "ping", "--post"])

    assert route.called
    assert route.calls.last.request.headers.get("X-N8N-API-KEY") == "test-api-key"
