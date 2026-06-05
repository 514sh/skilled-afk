"""
Shared pytest fixtures for the skilled-afk eval suite.

Adds `src/` to sys.path so tests can import the `skilled_afk` package
before it is installed. The orchestrator's subagents will set up
`pyproject.toml` and install the package in editable mode.
"""
from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def pytest_configure(config: pytest.Config) -> None:
    """Register custom markers for the eval harness."""
    config.addinivalue_line(
        "markers",
        "eval: marks the eval harness (run with `pytest -m eval`)",
    )
    config.addinivalue_line(
        "markers",
        "integration: marks tests that exercise real dependencies",
    )
    config.addinivalue_line(
        "markers",
        "e2e: marks tests that exercise the full CLI via subprocess",
    )


# ---------- Shared fixtures ----------


@pytest.fixture
def fixtures_dir() -> Path:
    return Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def valid_workflow(fixtures_dir: Path) -> dict:
    return json.loads((fixtures_dir / "valid_workflow.json").read_text())


@pytest.fixture
def bad_workflow_hallucinated_type(fixtures_dir: Path) -> dict:
    return json.loads((fixtures_dir / "bad_workflow_hallucinated_type.json").read_text())


@pytest.fixture
def bad_workflow_missing_fields(fixtures_dir: Path) -> dict:
    return json.loads((fixtures_dir / "bad_workflow_missing_fields.json").read_text())


@pytest.fixture
def bad_workflow_bad_params(fixtures_dir: Path) -> dict:
    return json.loads((fixtures_dir / "bad_workflow_bad_params.json").read_text())


@pytest.fixture
def temp_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A temp HOME for the duration of the test."""
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path


@pytest.fixture
def sample_config_path(temp_home: Path) -> Path:
    """A valid config file at $HOME/.config/skilled-afk/config.json."""
    config = {
        "n8n": {
            "base_url": "http://localhost:5678/api/v1",
            "api_key": "test-api-key",
        },
        "model": {
            "repo_id": "test-org/test-model",
            "revision": "main",
        },
        "inference": {"backend": "mock"},
    }
    config_dir = temp_home / ".config" / "skilled-afk"
    config_dir.mkdir(parents=True, exist_ok=True)
    path = config_dir / "config.json"
    path.write_text(json.dumps(config))
    return path


@pytest.fixture
def feedback_file_path(temp_home: Path) -> Path:
    """A temp path for feedback.jsonl with the parent dirs created."""
    path = (
        temp_home
        / ".local"
        / "share"
        / "skilled-afk"
        / "feedback.jsonl"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@pytest.fixture
def cli_runner() -> "CliRunner":  # type: ignore[name-defined]
    """A typer CliRunner for in-process CLI tests."""
    from typer.testing import CliRunner
    return CliRunner()


@pytest.fixture
def respx_mock() -> Iterator["respx.Router"]:
    """An isolated respx router per test; fails on unmocked httpx calls.

    Tests that need to mock n8n (or any other httpx endpoint) request this
    fixture; it activates respx for the duration of the test and yields the
    router so callers can register route mocks. Any httpx call that doesn't
    match a registered route will raise, surfacing accidental network use.
    """
    import respx

    with respx.mock(assert_all_called=False) as router:
        yield router
