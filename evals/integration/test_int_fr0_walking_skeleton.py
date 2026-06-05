"""
FR-0: Walking Skeleton (integration)
Acceptance: full CLI invocation with mock model — no network, validator passes, feedback works

Layer: integration
Spec: spec.md (FR-0)
"""
import json

import pytest
from httpx import Response


def test_full_skeleton_flow(cli_runner, sample_config_path, valid_workflow, monkeypatch, respx_mock):
    """End-to-end walking skeleton: create → validate → feedback, all in one test."""
    # Mock the model
    from skilled_afk.models.backend import MockBackend
    monkeypatch.setattr(
        MockBackend, "generate", lambda self, prompt, system_prompt: valid_workflow
    )

    from skilled_afk.cli import app

    # 1. Create a workflow
    result = cli_runner.invoke(app, ["create", "--prompt", "ping google every hour"])
    assert result.exit_code == 0, f"create failed: {result.stderr}"
    output = json.loads(result.stdout)
    request_id = output["request_id"]

    # 2. Validate the output (this happens inside create, but we double-check)
    from skilled_afk.validator import validate
    assert validate(output) == []

    # 3. Provide feedback
    result = cli_runner.invoke(app, ["feedback", request_id, "--accept"])
    assert result.exit_code == 0

    # 4. Verify the feedback was written
    from pathlib import Path
    feedback_path = Path.home() / ".local" / "share" / "skilled-afk" / "feedback.jsonl"
    assert feedback_path.exists()
    rows = [json.loads(line) for line in feedback_path.read_text().splitlines() if line]
    assert len(rows) == 1
    assert rows[0]["request_id"] == request_id
    assert rows[0]["user_action"] == "accepted"
    assert rows[0]["generated_workflow_json"] == output


def test_skeleton_with_post_to_mock_n8n(cli_runner, sample_config_path, valid_workflow, monkeypatch, respx_mock):
    """Walking skeleton + --post: mock n8n receives the workflow and returns an id."""
    import respx
    respx_mock.post("http://localhost:5678/api/v1/workflows").mock(
        return_value=Response(
            200,
            json={
                "id": "wf-abc",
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
    assert output["id"] == "wf-abc"
    assert output["versionId"] == "v-1"
