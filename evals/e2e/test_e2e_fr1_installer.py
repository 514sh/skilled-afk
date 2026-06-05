"""
FR-1: POSIX one-liner installer (e2e)
Acceptance: actual install via the one-liner succeeds; `skilled-afk` is on PATH

Layer: e2e
Spec: spec.md (FR-1)

Note: This is a heavy e2e test. The actual `curl | sh` install is NOT run in CI
(it requires network + system modifications). The unit tests in
`evals/unit/test_fr1_installer.py` cover the script's static properties.
"""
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


def test_skilled_afk_on_path(safk_binary):
    """After install, `skilled-afk` is on PATH."""
    assert safk_binary, "skilled-afk not found on PATH"


def test_skilled_afk_help_shows_subcommands(safk_binary):
    """`skilled-afk --help` lists the 5 subcommands."""
    result = subprocess.run(
        [safk_binary, "--help"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0
    for cmd in ("create", "list", "get", "feedback", "device-info"):
        assert cmd in result.stdout, f"missing subcommand: {cmd}"


@pytest.mark.skip(reason="actual install requires network and system modifications")
def test_curl_pipe_sh_install_actually_runs():
    """Gap: actually running the install one-liner in a clean container."""
    pytest.skip("requires containerized clean environment; CI-incompatible")


@pytest.mark.skip(reason="install time benchmark requires a clean box")
def test_install_completes_under_60_seconds():
    """NFR-1: install completes in < 60s on a clean box."""
    pytest.skip("benchmark only; not run in CI")
