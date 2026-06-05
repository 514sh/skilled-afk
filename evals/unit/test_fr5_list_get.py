"""
FR-5: `list` and `get` subcommands
Acceptance:
  - `list` returns the first 100 workflows from configured n8n (GET /workflows?limit=100)
  - `list --cursor` continues from a previous response's nextCursor
  - `get <id>` returns the workflow matching the id (GET /workflows/{id})
  - Auth: X-N8N-API-KEY header
  - Output is the raw n8n response
  - On HTTP error: exits non-zero with structured error

Layer: unit
Spec: spec.md (FR-5)
"""
import json

import pytest
from httpx import Response


def test_list_calls_workflows_endpoint_with_limit_100(cli_runner, sample_config_path, respx_mock):
    respx_mock.get("http://localhost:5678/api/v1/workflows", params={"limit": 100}).mock(
        return_value=Response(200, json={"data": [], "nextCursor": None})
    )

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["list"])

    assert result.exit_code == 0
    output = json.loads(result.stdout)
    assert "data" in output


def test_list_uses_cursor_when_provided(cli_runner, sample_config_path, respx_mock):
    respx_mock.get(
        "http://localhost:5678/api/v1/workflows", params={"limit": 100, "cursor": "abc123"}
    ).mock(return_value=Response(200, json={"data": [], "nextCursor": None}))

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["list", "--cursor", "abc123"])

    assert result.exit_code == 0


def test_list_sends_api_key_header(cli_runner, sample_config_path, respx_mock):
    route = respx_mock.get(
        "http://localhost:5678/api/v1/workflows", params={"limit": 100}
    ).mock(return_value=Response(200, json={"data": [], "nextCursor": None}))

    from skilled_afk.cli import app
    cli_runner.invoke(app, ["list"])

    assert route.called
    assert route.calls.last.request.headers.get("X-N8N-API-KEY") == "test-api-key"


def test_list_returns_raw_n8n_response(cli_runner, sample_config_path, respx_mock, valid_workflow):
    n8n_response = {
        "data": [valid_workflow, valid_workflow],
        "nextCursor": "next-page-token",
    }
    respx_mock.get(
        "http://localhost:5678/api/v1/workflows", params={"limit": 100}
    ).mock(return_value=Response(200, json=n8n_response))

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["list"])

    output = json.loads(result.stdout)
    assert output == n8n_response, "list should return the raw n8n response shape"


def test_get_returns_workflow_by_id(cli_runner, sample_config_path, valid_workflow, respx_mock):
    respx_mock.get("http://localhost:5678/api/v1/workflows/wf-123").mock(
        return_value=Response(200, json=valid_workflow)
    )

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["get", "wf-123"])

    assert result.exit_code == 0
    output = json.loads(result.stdout)
    assert output["name"] == valid_workflow["name"]


def test_get_404_exits_nonzero(cli_runner, sample_config_path, respx_mock):
    respx_mock.get("http://localhost:5678/api/v1/workflows/nonexistent").mock(
        return_value=Response(404, json={"message": "not found"})
    )

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["get", "nonexistent"])
    assert result.exit_code != 0


def test_list_401_exits_nonzero(cli_runner, sample_config_path, respx_mock):
    respx_mock.get(
        "http://localhost:5678/api/v1/workflows", params={"limit": 100}
    ).mock(return_value=Response(401, json={"message": "unauthorized"}))

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["list"])
    assert result.exit_code != 0


def test_list_5xx_exits_nonzero(cli_runner, sample_config_path, respx_mock):
    respx_mock.get(
        "http://localhost:5678/api/v1/workflows", params={"limit": 100}
    ).mock(return_value=Response(500, json={"message": "internal error"}))

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["list"])
    assert result.exit_code != 0
