"""
FR-3: ModelBackend protocol (integration)
Acceptance: MockBackend + real validator — round-trip with a known prompt produces a valid workflow

Layer: integration
Spec: spec.md (FR-3)
"""
import pytest


def test_mock_backend_full_round_trip():
    """End-to-end: MockBackend.generate() → validator → no errors."""
    from skilled_afk.models.backend import MockBackend
    from skilled_afk.validator import validate

    backend = MockBackend()
    output = backend.generate("test prompt", "system prompt")

    # Output should be a dict with required top-level fields
    assert "name" in output
    assert "nodes" in output
    assert "connections" in output
    assert "settings" in output

    # Validator should accept it
    errors = validate(output)
    assert errors == []


def test_mock_backend_with_different_prompts_returns_consistent_structure():
    """Different prompts should still return workflows with the same structure (even if content differs)."""
    from skilled_afk.models.backend import MockBackend
    from skilled_afk.validator import validate

    backend = MockBackend()
    prompts = [
        "send a slack message when X",
        "summarize emails daily",
        "post to twitter on github star",
    ]

    for prompt in prompts:
        output = backend.generate(prompt, "system prompt")
        assert "nodes" in output
        assert validate(output) == []


def test_backend_selection_round_trip(sample_config_path):
    """Config → backend selection: changing `inference.backend` swaps the backend."""
    from skilled_afk.config import load_config, get_backend
    from skilled_afk.models.backend import MockBackend, LlamaCppBackend

    # Default: mock
    config = load_config(str(sample_config_path))
    backend = get_backend(config)
    assert isinstance(backend, MockBackend)

    # Change to llama-cpp
    import json
    config_data = json.loads(sample_config_path.read_text())
    config_data["inference"]["backend"] = "llama-cpp"
    sample_config_path.write_text(json.dumps(config_data))

    config = load_config(str(sample_config_path))
    backend = get_backend(config)
    assert isinstance(backend, LlamaCppBackend)
