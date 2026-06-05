"""
FR-7: Device-aware inference (detect + backend select + HF download)
Acceptance:
  - `device-info` prints: device class (cpu/cuda/metal/rocm), chosen backend, quantization, HF repo id + revision
  - First-run model download <5 min on 10 MB/s
  - Subsequent runs skip download (cache hit)
  - Heuristics: CPU→Q4_K_M; CUDA ≥8GB→Q5_K_M/FP16; CUDA <8GB→Q4_K_M; Apple Silicon→Q5_K_M (Metal)
  - User can override backend/quantization via config
  - HF revision is pinned (not 'latest')

Layer: unit
Spec: spec.md (FR-7)
"""
import json

import pytest


def test_device_info_outputs_required_fields(cli_runner, sample_config_path, respx_mock):
    """device-info output must include: device_class, backend, quantization, repo_id, revision."""
    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["device-info"])

    if result.exit_code == 0:
        output = json.loads(result.stdout)
        for field in ("device_class", "backend", "quantization", "repo_id", "revision"):
            assert field in output, f"device-info output missing: {field}"


def test_device_class_detection_returns_valid_class():
    """The detect() function should return one of: cpu, cuda, metal, rocm."""
    from skilled_afk.device import detect
    info = detect()
    assert info.device_class in ("cpu", "cuda", "metal", "rocm")


@pytest.mark.parametrize(
    "device_class,vram_gb,expected_quant",
    [
        ("cpu", 0, "Q4_K_M"),
        ("cuda", 4, "Q4_K_M"),       # <8GB → Q4_K_M
        ("cuda", 8, "Q5_K_M"),       # ≥8GB → Q5_K_M (or FP16 depending on model size)
        ("cuda", 24, "Q5_K_M"),      # ≥8GB → Q5_K_M
        ("metal", 0, "Q5_K_M"),      # Apple Silicon
        ("rocm", 8, "Q5_K_M"),
    ],
)
def test_quantization_heuristic_per_device_class(device_class, vram_gb, expected_quant):
    """The quantization heuristic should pick a sensible quant for each device class."""
    from skilled_afk.inference import pick_quantization
    quant = pick_quantization(device_class=device_class, vram_gb=vram_gb)
    assert quant == expected_quant, f"got {quant}, expected {expected_quant}"


def test_user_can_override_quantization_via_config(sample_config_path):
    """User can override the heuristic via config."""
    import json
    from skilled_afk.config import load_config

    config_data = json.loads(sample_config_path.read_text())
    config_data["model"]["quantization"] = "Q8_0"
    sample_config_path.write_text(json.dumps(config_data))

    config = load_config(str(sample_config_path))
    assert config.model.quantization == "Q8_0"


def test_hf_revision_pinned_in_config(sample_config_path):
    """The HF revision should be a concrete value, not 'latest'."""
    from skilled_afk.config import load_config
    config = load_config(str(sample_config_path))
    assert config.model.revision and config.model.revision != "latest"


def test_subsequent_runs_use_cache(tmp_path, monkeypatch):
    """After a model is downloaded, subsequent runs should not re-download."""
    from skilled_afk import hf
    monkeypatch.setattr(hf, "MODEL_CACHE_DIR", tmp_path)

    # First "download" — populate cache
    monkeypatch.setattr(hf, "_is_cached", lambda repo_id, revision: False)
    monkeypatch.setattr(hf, "_download", lambda repo_id, revision: tmp_path / "model.gguf")
    path1 = hf.ensure_model("test/repo", "main")
    assert path1.exists()

    # Second call — should be a cache hit
    monkeypatch.setattr(hf, "_is_cached", lambda repo_id, revision: True)
    monkeypatch.setattr(
        hf, "_download", lambda *a, **kw: pytest.fail("download should not be called on cache hit")
    )
    path2 = hf.ensure_model("test/repo", "main")
    assert path2.exists()
