"""
NFR-1: Performance
Acceptance:
  - Cold install (POSIX one-liner) < 60s
  - First-run download < 5 min
  - Subsequent `create` invocations start in < 2s
  - Mock-backend `create` < 1s median

Layer: unit (benchmark) + e2e (install is gap)
Spec: spec.md (NFR-1)
"""
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BENCH_SCRIPT = REPO_ROOT / "scripts" / "bench.py"


def test_mock_create_under_one_second(cli_runner, sample_config_path, valid_workflow, monkeypatch):
    """NFR-1: mock-backend `create` returns in < 1s median."""
    from skilled_afk.models.backend import MockBackend
    monkeypatch.setattr(
        MockBackend, "generate", lambda self, prompt, system_prompt: valid_workflow
    )

    from skilled_afk.cli import app
    samples = []
    for _ in range(5):
        start = time.monotonic()
        result = cli_runner.invoke(app, ["create", "--prompt", "ping"])
        elapsed = time.monotonic() - start
        assert result.exit_code == 0
        samples.append(elapsed)

    median = sorted(samples)[len(samples) // 2]
    assert median < 1.0, f"median create time: {median:.3f}s, expected < 1s"


def test_subsequent_create_under_two_seconds(cli_runner, sample_config_path, valid_workflow, monkeypatch):
    """NFR-1: subsequent `create` invocations start in < 2s (CLI startup overhead)."""
    from skilled_afk.models.backend import MockBackend
    monkeypatch.setattr(
        MockBackend, "generate", lambda self, prompt, system_prompt: valid_workflow
    )

    from skilled_afk.cli import app
    start = time.monotonic()
    result = cli_runner.invoke(app, ["create", "--prompt", "ping"])
    elapsed = time.monotonic() - start

    assert result.exit_code == 0
    # Mock create is fast; < 2s is generous
    assert elapsed < 2.0, f"create took {elapsed:.3f}s, expected < 2s"


@pytest.mark.skip(reason="install is e2e; not testable in unit/CI")
def test_cold_install_under_60_seconds():
    """NFR-1: cold install completes in < 60s. E2E only — not run in unit tests."""
    pytest.skip("install is e2e; see evals/e2e/test_fr1_installer.py")


@pytest.mark.skip(reason="first-run download requires network; e2e only")
def test_first_run_download_under_5_minutes():
    """NFR-1: first-run model download < 5 min. E2E only."""
    pytest.skip("download is e2e; not testable in unit")
