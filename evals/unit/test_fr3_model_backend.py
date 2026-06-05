"""
FR-3: ModelBackend protocol with Mock + LlamaCpp implementations
Acceptance:
  - ModelBackend is a Python Protocol with `generate(prompt, system_prompt) -> WorkflowJSON`
  - MockBackend returns a deterministic, valid workflow for any input
  - LlamaCppBackend has the right interface (loads GGUF, runs llama-cpp-python)
  - The CLI selects backend via config (`inference.backend: mock | llama-cpp`)
  - Swapping backends requires no CLI code changes — only config
  - The system prompt is injected by the harness, not the model

Layer: unit
Spec: spec.md (FR-3)
"""
import inspect

import pytest


def test_model_backend_is_a_protocol():
    """ModelBackend should be a typing.Protocol (or ABC) — a structural type."""
    from skilled_afk.models import backend as backend_module
    cls = getattr(backend_module, "ModelBackend", None)
    assert cls is not None, "ModelBackend not exported from skilled_afk.models.backend"
    # Either Protocol or ABC
    is_protocol = hasattr(cls, "_is_protocol") or "Protocol" in str(cls.__bases__)
    is_abc = hasattr(cls, "abstract_methods") or any(
        hasattr(getattr(cls, name, None), "__isabstractmethod__")
        for name in dir(cls)
    )
    assert is_protocol or is_abc, "ModelBackend should be a Protocol or ABC"


def test_mock_backend_has_generate_method():
    from skilled_afk.models.backend import MockBackend
    assert hasattr(MockBackend, "generate")
    sig = inspect.signature(MockBackend.generate)
    assert "prompt" in sig.parameters
    assert "system_prompt" in sig.parameters


def test_mock_backend_is_deterministic(valid_workflow):
    """MockBackend should return a deterministic workflow for the same input."""
    from skilled_afk.models.backend import MockBackend
    backend = MockBackend()
    out1 = backend.generate("test prompt", "system prompt")
    out2 = backend.generate("test prompt", "system prompt")
    # Should be equal (deterministic)
    assert out1 == out2


def test_mock_backend_returns_valid_workflow(valid_workflow):
    """MockBackend's output should pass the validator (assuming it returns a known-good workflow)."""
    from skilled_afk.models.backend import MockBackend
    from skilled_afk.validator import validate

    backend = MockBackend()
    output = backend.generate("test prompt", "system prompt")
    errors = validate(output)
    assert errors == [], f"MockBackend output failed validation: {errors}"


def test_llama_cpp_backend_exists_with_generate_method():
    from skilled_afk.models.backend import LlamaCppBackend
    assert hasattr(LlamaCppBackend, "generate")
    sig = inspect.signature(LlamaCppBackend.generate)
    assert "prompt" in sig.parameters
    assert "system_prompt" in sig.parameters


def test_backend_selected_via_config(sample_config_path):
    """The CLI should select the backend based on `inference.backend` in config."""
    from skilled_afk.config import load_config, get_backend
    config = load_config(str(sample_config_path))
    backend = get_backend(config)
    # Default test config has `inference.backend: mock`
    from skilled_afk.models.backend import MockBackend
    assert isinstance(backend, MockBackend)


def test_swapping_backend_via_config_no_code_change(sample_config_path):
    """Changing config from mock to llama-cpp should swap backends without CLI changes."""
    import json
    from skilled_afk.config import load_config, get_backend

    # Read and modify config
    config_data = json.loads(sample_config_path.read_text())
    config_data["inference"]["backend"] = "llama-cpp"
    sample_config_path.write_text(json.dumps(config_data))

    config = load_config(str(sample_config_path))
    backend = get_backend(config)
    from skilled_afk.models.backend import LlamaCppBackend
    assert isinstance(backend, LlamaCppBackend)


def test_system_prompt_injected_by_harness():
    """The system prompt should be passed as a parameter to generate(), not managed by the model."""
    from skilled_afk.models.backend import MockBackend
    import inspect
    sig = inspect.signature(MockBackend.generate)
    # system_prompt must be a parameter (not a class attribute)
    assert "system_prompt" in sig.parameters
    assert "self" in sig.parameters
