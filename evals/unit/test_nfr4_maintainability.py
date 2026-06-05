"""
NFR-4: Maintainability
Acceptance:
  - `mypy --strict` passes with zero errors
  - `ruff check` and `ruff format --check` pass
  - All public functions have docstrings
  - Code is fully type-hinted (Python 3.11+ syntax)

Layer: unit (static check via subprocess)
Spec: spec.md (NFR-4)
"""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SRC = REPO_ROOT / "src"


@pytest.mark.skipif(not shutil.which("mypy"), reason="mypy not installed")
def test_mypy_strict_passes():
    """`mypy --strict` on src/ must pass with zero errors."""
    if not SRC.exists():
        pytest.skip("src/ not yet present (TDD red phase)")
    result = subprocess.run(
        ["mypy", "--strict", str(SRC)],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0, f"mypy --strict failed:\n{result.stdout}\n{result.stderr}"


@pytest.mark.skipif(not shutil.which("ruff"), reason="ruff not installed")
def test_ruff_check_passes():
    """`ruff check` on src/ must pass."""
    if not SRC.exists():
        pytest.skip("src/ not yet present (TDD red phase)")
    result = subprocess.run(
        ["ruff", "check", str(SRC)],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0, f"ruff check failed:\n{result.stdout}\n{result.stderr}"


@pytest.mark.skipif(not shutil.which("ruff"), reason="ruff not installed")
def test_ruff_format_check_passes():
    """`ruff format --check` on src/ must pass."""
    if not SRC.exists():
        pytest.skip("src/ not yet present (TDD red phase)")
    result = subprocess.run(
        ["ruff", "format", "--check", str(SRC)],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0, f"ruff format --check failed:\n{result.stdout}\n{result.stderr}"


def test_all_public_functions_have_docstrings():
    """Every public function (not starting with _) in src/ should have a docstring."""
    if not SRC.exists():
        pytest.skip("src/ not yet present (TDD red phase)")

    func_re = re.compile(r"^(def|async def)\s+([a-zA-Z_]\w*)\s*\(", re.MULTILINE)
    violations = []
    for py_file in SRC.rglob("*.py"):
        content = py_file.read_text()
        # Skip __init__.py and tests
        if py_file.name == "__init__.py":
            continue
        for match in func_re.finditer(content):
            name = match.group(2)
            if name.startswith("_"):
                continue
            # Get the function body — look for a docstring in the next 500 chars
            window = content[match.end(): match.end() + 500]
            # Docstring patterns. Use re.MULTILINE so `^` matches at the
            # start of every line in the window — the docstring is on its
            # own line after the (possibly multi-line) signature.
            has_docstring = bool(re.search(r'^\s*("""|\'\'\')', window, re.MULTILINE))
            if not has_docstring:
                violations.append((str(py_file), name))

    assert not violations, f"Missing docstrings: {violations}"


def test_all_functions_type_hinted():
    """Every public function should have parameter and return type hints."""
    if not SRC.exists():
        pytest.skip("src/ not yet present (TDD red phase)")

    func_re = re.compile(
        r"^(async\s+)?def\s+([a-zA-Z_]\w*)\s*\(([^)]*)\)(\s*->\s*[^:]+)?\s*:",
        re.MULTILINE,
    )
    violations = []
    for py_file in SRC.rglob("*.py"):
        if py_file.name == "__init__.py":
            continue
        content = py_file.read_text()
        for match in func_re.finditer(content):
            name = match.group(2)
            params = match.group(3)
            return_hint = match.group(4)
            if name.startswith("_") and name != "__init__":
                continue
            # `self` and `cls` don't need hints
            param_list = [p.strip() for p in params.split(",") if p.strip()]
            untyped_params = [
                p for p in param_list
                if p not in ("self", "cls") and ":" not in p
            ]
            if untyped_params or not return_hint:
                violations.append((str(py_file), name, untyped_params, return_hint))

    assert not violations, f"Missing type hints: {violations}"
