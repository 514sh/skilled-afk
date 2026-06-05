"""
FR-5: `list` and `get` subcommands (integration)
Acceptance: real httpx calls (via respx) against the n8n endpoint with proper auth

Layer: integration
Spec: spec.md (FR-5)
"""
import json

import pytest
from httpx import Response


def test_list_integration_with_pagination(
    cli_runner, sample_config_path, valid_workflow, respx_mock
):
    """List with pagination: cursor is passed through correctly."""
    import respx
    respx_mock.get(
        "http://localhost:5678/api/v1/workflows",
        params={"limit": 100, "cursor": "page-2-token"},
    ).mock(
        return_value=Response(
            200,
            json={"data": [valid_workflow], "nextCursor": "page-3-token"},
        )
    )

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["list", "--cursor", "page-2-token"])

    assert result.exit_code == 0
    output = json.loads(result.stdout)
    assert output["nextCursor"] == "page-3-token"
    assert len(output["data"]) == 1


def test_list_integration_sends_correct_headers(
    cli_runner, sample_config_path, respx_mock
):
    """List sends X-N8N-API-KEY header from config."""
    import respx
    route = respx_mock.get(
        "http://localhost:5678/api/v1/workflows", params={"limit": 100}
    ).mock(return_value=Response(200, json={"data": [], "nextCursor": None}))

    from skilled_afk.cli import app
    cli_runner.invoke(app, ["list"])

    assert route.called
    headers = route.calls.last.request.headers
    assert headers.get("X-N8N-API-KEY") == "test-api-key"
    assert "application/json" in headers.get("accept", "")


def test_get_integration_returns_full_workflow(
    cli_runner, sample_config_path, valid_workflow, respx_mock
):
    """Get returns the full workflow as the n8n API returns it."""
    import respx
    respx_mock.get("http://localhost:5678/api/v1/workflows/wf-xyz").mock(
        return_value=Response(200, json=valid_workflow)
    )

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["get", "wf-xyz"])

    assert result.exit_code == 0
    output = json.loads(result.stdout)
    assert output == valid_workflow
