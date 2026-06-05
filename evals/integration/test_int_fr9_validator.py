"""
FR-9: Validator (integration)
Acceptance: validator + n8n mock roundtrip — a generated workflow passes both the local validator
            and a successful n8n import

Layer: integration
Spec: spec.md (FR-9)
"""
import pytest
from httpx import Response


def test_valid_workflow_passes_validator_and_imports_to_n8n(
    cli_runner, sample_config_path, valid_workflow, monkeypatch, respx_mock
):
    """A generated workflow should pass the validator AND successfully POST to n8n."""
    import respx
    respx_mock.post("http://localhost:5678/api/v1/workflows").mock(
        return_value=Response(
            200,
            json={
                "id": "wf-1",
                "versionId": "v-1",
                **valid_workflow,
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


def test_invalid_workflow_rejected_locally_before_n8n_call(
    cli_runner, sample_config_path, bad_workflow_hallucinated_type, monkeypatch, respx_mock
):
    """A hallucinated workflow should be rejected locally; n8n should not be called."""
    import respx
    n8n_route = respx_mock.post("http://localhost:5678/api/v1/workflows").mock(
        return_value=Response(200, json={})
    )

    from skilled_afk.models.backend import MockBackend
    monkeypatch.setattr(
        MockBackend, "generate", lambda self, prompt, system_prompt: bad_workflow_hallucinated_type
    )

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["create", "--prompt", "ping", "--post"])

    assert result.exit_code != 0
    assert not n8n_route.called, "n8n should not be called for an invalid workflow"
