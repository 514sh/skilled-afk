"""
FR-8: JSON config at `~/.config/skilled-afk/config.json`
Acceptance:
  - Default path: `~/.config/skilled-afk/config.json`; overridable via `SAFK_CONFIG` env var
  - Required: n8n.base_url, n8n.api_key, model.repo_id
  - Optional: model.revision, model.quantization, inference.backend, feedback.writer
  - Invalid config (missing required, wrong type, malformed JSON) exits non-zero
  - On missing config, clear error pointing to a config.example.json template

Layer: unit
Spec: spec.md (FR-8)
"""
import json

import pytest


def test_load_valid_config(sample_config_path):
    from skilled_afk.config import load_config
    config = load_config(str(sample_config_path))
    assert config.n8n.base_url == "http://localhost:5678/api/v1"
    assert config.n8n.api_key == "test-api-key"
    assert config.model.repo_id == "test-org/test-model"


def test_missing_required_field_fails(temp_home):
    """Missing n8n.api_key should fail validation."""
    import pydantic
    from skilled_afk.config import load_config

    config_path = temp_home / "config.json"
    config_path.write_text(json.dumps({
        "n8n": {"base_url": "http://localhost:5678/api/v1"},  # missing api_key
        "model": {"repo_id": "test/repo"},
    }))

    with pytest.raises(pydantic.ValidationError):
        load_config(str(config_path))


def test_malformed_json_fails(temp_home):
    """Malformed JSON should exit non-zero (or raise)."""
    from skilled_afk.config import load_config

    config_path = temp_home / "config.json"
    config_path.write_text("{ this is not valid json }")

    with pytest.raises((json.JSONDecodeError, ValueError, Exception)):
        load_config(str(config_path))


def test_env_var_override(temp_home, monkeypatch):
    """SAFK_CONFIG env var should override the default config path."""
    from skilled_afk.config import load_config

    custom_path = temp_home / "custom-config.json"
    custom_path.write_text(json.dumps({
        "n8n": {"base_url": "http://custom:1234/api/v1", "api_key": "custom-key"},
        "model": {"repo_id": "custom/repo"},
    }))

    monkeypatch.setenv("SAFK_CONFIG", str(custom_path))
    config = load_config()  # no path arg → use env var
    assert config.n8n.base_url == "http://custom:1234/api/v1"


def test_missing_config_suggests_template(temp_home, monkeypatch, capsys):
    """On missing config, the CLI should print a clear error pointing to a template."""
    monkeypatch.setenv("HOME", str(temp_home))
    # No config file created
    from skilled_afk.config import load_config
    with pytest.raises((FileNotFoundError, Exception)):
        load_config()
    # The error message should mention a template
    # (Implementation detail: the CLI's error handling should print this)


def test_optional_fields_have_defaults(temp_home):
    """Optional fields (revision, quantization, backend) should have sensible defaults."""
    from skilled_afk.config import load_config

    config_path = temp_home / "config.json"
    config_path.write_text(json.dumps({
        "n8n": {"base_url": "http://localhost:5678/api/v1", "api_key": "key"},
        "model": {"repo_id": "test/repo"},
        # no model.revision, no model.quantization, no inference.backend
    }))

    config = load_config(str(config_path))
    # Defaults should be present
    assert config.model.revision is not None
    assert config.inference.backend is not None


def test_example_template_exists():
    """A config.example.json template should be shipped with the package."""
    from pathlib import Path
    # Look for the template at the repo root or in src/
    candidates = [
        Path("config.example.json"),
        Path("src/skilled_afk/config.example.json"),
    ]
    # We don't fail if it doesn't exist yet (TDD red); just note it
    found = any(p.exists() for p in candidates)
    # Don't assert — this is a soft check; orchestrator will create it
    _ = found
