"""
FR-10: Eval harness (integration)
Acceptance: full eval with mock model + mock n8n — pass rate reported, threshold gate works

Layer: integration
Spec: spec.md (FR-10)
"""
import json
import os
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def test_eval_harness_runs_with_mock_model(monkeypatch, tmp_path, valid_workflow):
    """The eval harness should be runnable with SAFK_EVAL_MODEL=mock."""
    monkeypatch.setenv("SAFK_EVAL_MODEL", "mock")
    monkeypatch.setenv("SAFK_EVAL_N8N", "mock")

    try:
        from skilled_afk.eval_harness import run_eval
    except ImportError:
        pytest.skip("eval_harness module not yet implemented")

    # Create a small eval data file (one prompt, one gold workflow)
    data_path = tmp_path / "eval_data.jsonl"
    data_path.write_text(
        json.dumps({
            "conversations": [
                {"role": "system", "content": "you are an n8n workflow builder"},
                {"role": "user", "content": "send a slack message every hour"},
                {"role": "assistant", "content": json.dumps(valid_workflow)},
            ]
        })
        + "\n"
    )

    # The harness should return a pass rate
    rate = run_eval(data_path=data_path, threshold=0.0)  # 0% threshold to ensure it doesn't fail
    assert isinstance(rate, (int, float))
    assert 0.0 <= rate <= 100.0


def test_eval_harness_threshold_gate(monkeypatch, tmp_path, valid_workflow):
    """If pass rate < threshold, the harness should fail."""
    monkeypatch.setenv("SAFK_EVAL_MODEL", "mock")
    monkeypatch.setenv("SAFK_EVAL_N8N", "mock")

    try:
        from skilled_afk.eval_harness import run_eval
    except ImportError:
        pytest.skip("eval_harness module not yet implemented")

    data_path = tmp_path / "eval_data.jsonl"
    data_path.write_text(
        json.dumps({
            "conversations": [
                {"role": "system", "content": "you are an n8n workflow builder"},
                {"role": "user", "content": "send a slack message every hour"},
                {"role": "assistant", "content": json.dumps(valid_workflow)},
            ]
        })
        + "\n"
    )

    # With 100% threshold, the harness should fail (no real model is perfect)
    with pytest.raises((AssertionError, SystemExit, Exception)):
        run_eval(data_path=data_path, threshold=100.0)
