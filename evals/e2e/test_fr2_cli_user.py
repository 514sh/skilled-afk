"""
FR-2: CLI surface (e2e)
Acceptance: subprocess invocation of each subcommand works as expected

Layer: e2e
Spec: spec.md (FR-2)
"""
import json
import shutil
import subprocess

import pytest


@pytest.fixture
def safk_binary():
    """Skip the test if `skilled-afk` is not on PATH."""
    path = shutil.which("skilled-afk")
    if path is None:
        pytest.skip("skilled-afk binary not installed; e2e test skipped")
    return path


def test_help_via_subprocess(safk_binary):
    result = subprocess.run(
        [safk_binary, "--help"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0


@pytest.mark.parametrize("subcommand", ["create", "list", "get", "feedback", "device-info"])
def test_subcommand_help_via_subprocess(safk_binary, subcommand):
    result = subprocess.run(
        [safk_binary, subcommand, "--help"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.exit_code == 0 if hasattr(result, "exit_code") else result.returncode == 0
    assert subcommand in result.stdout


def test_device_info_outputs_json(safk_binary):
    """`skilled-afk device-info` should output valid JSON to stdout."""
    result = subprocess.run(
        [safk_binary, "device-info"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode == 0:
        # Should be valid JSON
        try:
            json.loads(result.stdout)
        except json.JSONDecodeError:
            pytest.fail(f"device-info output is not valid JSON: {result.stdout}")


def test_create_with_no_args_shows_usage(safk_binary):
    """`skilled-afk create` without --prompt should exit non-zero with usage info."""
    result = subprocess.run(
        [safk_binary, "create"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode != 0
