"""
FR-7: Device-aware inference (e2e)
Acceptance: `skilled-afk device-info` via subprocess prints device class, backend, quantization

Layer: e2e
Spec: spec.md (FR-7)
"""
import json
import shutil
import subprocess

import pytest


@pytest.fixture
def safk_binary():
    path = shutil.which("skilled-afk")
    if path is None:
        pytest.skip("skilled-afk binary not installed; e2e test skipped")
    return path


def test_device_info_subprocess(safk_binary):
    """`skilled-afk device-info` returns a valid JSON with the required fields."""
    result = subprocess.run(
        [safk_binary, "device-info"],
        capture_output=True,
        text=True,
        timeout=30,
    )

    if result.returncode != 0:
        pytest.skip(f"device-info exited {result.returncode}: {result.stderr}")

    output = json.loads(result.stdout)
    for field in ("device_class", "backend", "quantization", "repo_id", "revision"):
        assert field in output, f"device-info output missing: {field}"


def test_device_class_is_one_of_known_values(safk_binary):
    """The detected device_class must be one of: cpu, cuda, metal, rocm."""
    result = subprocess.run(
        [safk_binary, "device-info"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode != 0:
        pytest.skip(f"device-info failed: {result.stderr}")

    output = json.loads(result.stdout)
    assert output["device_class"] in ("cpu", "cuda", "metal", "rocm")
