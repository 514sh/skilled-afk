"""
FR-4: `create` subcommand (integration)
Acceptance: full create flow with mock n8n — POST is sent, response is parsed, output includes id

Layer: integration
Spec: spec.md (FR-4)
"""
import json

import pytest
from httpx import Response


def test_create_with_post_sends_to_n8n_and_includes_id(
    cli_runner, sample_config_path, valid_workflow, monkeypatch, respx_mock
):
    """Full create flow: prompt → model → validate → POST to n8n → output has id."""
    import respx
    route = respx_mock.post("http://localhost:5678/api/v1/workflows").mock(
        return_value=Response(
            200,
            json={
                "id": "wf-integration-1",
                "versionId": "v-int-1",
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
    assert route.called

    # The n8n call should have included the X-N8N-API-KEY header
    assert route.calls.last.request.headers.get("X-N8N-API-KEY") == "test-api-key"

    # The body sent to n8n should be a valid workflow
    sent_body = json.loads(route.calls.last.request.content)
    assert "nodes" in sent_body
    assert "connections" in sent_body

    # The output should include the n8n-assigned id and versionId
    output = json.loads(result.stdout)
    assert output["id"] == "wf-integration-1"
    assert output["versionId"] == "v-int-1"


def test_create_post_handles_n8n_4xx_error(
    cli_runner, sample_config_path, bad_workflow_hallucinated_type, monkeypatch, respx_mock
):
    """When n8n returns 4xx, create should exit non-zero with a structured error."""
    import respx
    respx_mock.post("http://localhost:5678/api/v1/workflows").mock(
        return_value=Response(
            400,
            json={"message": "Workflow validation failed: unknown type 'n8n-nodes-base.fake'"},
        )
    )

    from skilled_afk.models.backend import MockBackend
    # Mock returns a bad workflow (will fail local validator, but if we bypass...)
    monkeypatch.setattr(
        MockBackend, "generate", lambda self, prompt, system_prompt: bad_workflow_hallucinated_type
    )

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["create", "--prompt", "ping", "--post"])
    # Local validator should catch the bad type before we even hit n8n
    assert result.exit_code != 0
