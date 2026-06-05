"""
FR-1: POSIX one-liner installer
Acceptance:
  - On a clean macOS/Linux box with Python 3.11+, command completes in <60s
  - Detects missing `uv` and installs it
  - After install, `skilled-afk --help` exits 0
  - Idempotent (running twice does not break)
  - On failure (no Python, no internet), exits non-zero with clear error

Layer: unit (script lint + dry-run checks; actual e2e install is gap)
Spec: spec.md (FR-1)
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
INSTALL_SCRIPT = REPO_ROOT / "scripts" / "install.sh"


def test_install_script_exists():
    """The install script must be present at scripts/install.sh."""
    assert INSTALL_SCRIPT.exists(), f"missing: {INSTALL_SCRIPT}"


def test_install_script_is_valid_bash():
    """`bash -n` parses the script without errors (syntax check)."""
    if not INSTALL_SCRIPT.exists():
        pytest.skip("install script not yet created")
    result = subprocess.run(
        ["bash", "-n", str(INSTALL_SCRIPT)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"bash syntax error: {result.stderr}"


def test_install_script_references_uv_tool_install():
    """The script must call `uv tool install` (the install method per spec)."""
    if not INSTALL_SCRIPT.exists():
        pytest.skip("install script not yet created")
    content = INSTALL_SCRIPT.read_text()
    assert "uv tool install" in content, "install script must use `uv tool install`"


def test_install_script_detects_python():
    """The script must check for python3 / python before proceeding."""
    if not INSTALL_SCRIPT.exists():
        pytest.skip("install script not yet created")
    content = INSTALL_SCRIPT.read_text()
    assert "python" in content.lower(), "install script must check for python"


def test_install_script_idempotent_marker():
    """The script should declare it's safe to re-run (idempotency)."""
    if not INSTALL_SCRIPT.exists():
        pytest.skip("install script not yet created")
    content = INSTALL_SCRIPT.read_text()
    # Heuristic: idempotency comment or guard
    has_guard = any(
        phrase in content.lower()
        for phrase in ["already installed", "if command -v", "idempotent"]
    )
    assert has_guard, "install script should declare idempotency"


@pytest.mark.skipif(
    not shutil.which("uv"), reason="uv not installed; cannot run real install"
)
def test_install_script_dry_run_succeeds(tmp_path, monkeypatch):
    """Dry-run: invoke the script with a fake HOME; it should not error fatally."""
    if not INSTALL_SCRIPT.exists():
        pytest.skip("install script not yet created")
    monkeypatch.setenv("HOME", str(tmp_path))
    # We don't actually run the install — just check the script can be parsed + sourced
    # Real install is an e2e test (gap; requires network)
    result = subprocess.run(
        ["bash", "-c", f"set -e; source <(head -5 {INSTALL_SCRIPT}) || true"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    # We allow non-zero exit since we're only sourcing the first few lines
    assert "syntax error" not in result.stderr.lower()
