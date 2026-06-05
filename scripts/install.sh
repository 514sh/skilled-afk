#!/usr/bin/env bash
# skilled-afk — POSIX one-liner installer (FR-1)
#
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/.../scripts/install.sh | sh
#
# What it does:
#   1. Detects python3 (3.11+); exits non-zero with a clear error if missing.
#   2. Detects `uv`; installs it via the official standalone installer if missing.
#   3. Runs `uv tool install skilled-afk` to install the CLI on PATH.
#   4. Verifies `skilled-afk --help` exits 0 after install.
#
# Idempotent: safe to re-run. Each step is guarded by an "already installed"
# check, and `uv tool install --force` re-installs cleanly.
#
# Failure modes (all exit non-zero with a clear stderr message):
#   - No python3 / python3.11+ on PATH
#   - No internet (uv installer / PyPI unreachable)
#   - `uv tool install` itself fails

set -euo pipefail

# ---------- 1. Detect Python ----------

PYTHON_BIN=""
if command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="python"
fi

if [ -z "$PYTHON_BIN" ]; then
    echo "error: python3 (3.11+) is required but not found on PATH" >&2
    echo "  install it via your package manager (e.g. apt, brew) and re-run" >&2
    exit 1
fi

# Reject Python < 3.11 (FR-1 acceptance: requires Python 3.11+).
PY_VERSION="$($PYTHON_BIN -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
PY_MAJOR="$($PYTHON_BIN -c 'import sys; print(sys.version_info[0])')"
PY_MINOR="$($PYTHON_BIN -c 'import sys; print(sys.version_info[1])')"
if [ "$PY_MAJOR" -lt 3 ] || { [ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 11 ]; }; then
    echo "error: Python 3.11+ is required, but found $PY_VERSION" >&2
    echo "  upgrade python and re-run" >&2
    exit 1
fi

# ---------- 2. Detect / install uv ----------

# Idempotency guard: if uv is already installed, skip the installer.
if ! command -v uv >/dev/null 2>&1; then
    echo "info: installing uv (standalone installer)"
    # The official installer: https://github.com/astral-sh/uv
    if ! curl -fsSL https://astral.sh/uv/install.sh | sh; then
        echo "error: failed to install uv (network or installer failure)" >&2
        exit 1
    fi
    # The installer drops `uv` into ~/.local/bin; add it to PATH for this shell.
    # shellcheck disable=SC1091
    if [ -f "$HOME/.local/bin/env" ]; then
        . "$HOME/.local/bin/env"
    fi
    export PATH="$HOME/.local/bin:$PATH"
fi

# ---------- 3. Install the CLI ----------

# Idempotency guard: if `skilled-afk` is already on PATH and responds to
# --help, skip the install. Otherwise (re)install cleanly with --force.
if command -v skilled-afk >/dev/null 2>&1 && skilled-afk --help >/dev/null 2>&1; then
    echo "info: skilled-afk already installed; use 'uv tool install --force skilled-afk' to reinstall"
else
    echo "info: installing skilled-afk via uv tool install"
    if ! uv tool install --force skilled-afk; then
        echo "error: uv tool install failed" >&2
        exit 1
    fi
fi

# ---------- 4. Verify ----------

if ! command -v skilled-afk >/dev/null 2>&1; then
    echo "error: install completed but 'skilled-afk' is not on PATH" >&2
    echo "  add ~/.local/bin to your PATH and re-run" >&2
    exit 1
fi

if ! skilled-afk --help >/dev/null 2>&1; then
    echo "error: 'skilled-afk --help' failed after install" >&2
    exit 1
fi

echo "ok: skilled-afk installed successfully"
