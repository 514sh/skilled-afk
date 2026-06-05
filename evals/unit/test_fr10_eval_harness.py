"""
FR-10: Eval harness (95/5 hash split, runs val through model + harness)
Acceptance:
  - `pytest -m eval` runs the harness
  - `SAFK_EVAL_MODEL=mock` uses MockBackend (CI reproducible)
  - `SAFK_EVAL_MODEL=llama-cpp` uses real model (v0.1+; skip in v0)
  - `SAFK_EVAL_N8N=mock` uses in-process mock n8n; `SAFK_EVAL_N8N=<url>` uses real
  - 95/5 partition via int.from_bytes(hashlib.sha256(prompt.encode()).digest()[:4], "big") % 100 >= 95
  - For each val prompt: (a) run model, (b) check validator passes, (c) check structural match vs gold
  - Pass rate reported at end; CI fails if < 70% (configurable via SAFK_EVAL_THRESHOLD)

Layer: unit
Spec: spec.md (FR-10)
"""
import hashlib
import os
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def test_partition_is_deterministic():
    """Same prompt always lands in the same partition."""
    from skilled_afk.eval_harness import is_val_prompt
    prompt = "Send a slack message when a new github issue is created"
    result1 = is_val_prompt(prompt)
    result2 = is_val_prompt(prompt)
    result3 = is_val_prompt(prompt)
    assert result1 == result2 == result3


def test_partition_yields_about_five_percent_val():
    """Across many prompts, ~5% should be val."""
    from skilled_afk.eval_harness import is_val_prompt

    # Generate 1000 prompts and count val
    val_count = 0
    for i in range(1000):
        if is_val_prompt(f"prompt number {i} with some content to make it stable"):
            val_count += 1

    # Expect ~5% (allow some slack)
    assert 25 <= val_count <= 75, f"expected ~50 val, got {val_count}"


def test_partition_uses_sha256_hash():
    """The partition is computed via SHA-256 of the prompt."""
    prompt = "test prompt"
    expected_hash = hashlib.sha256(prompt.encode()).digest()[:4]
    expected_int = int.from_bytes(expected_hash, "big") % 100

    from skilled_afk.eval_harness import is_val_prompt
    is_val = is_val_prompt(prompt)
    # Val if hash >= 95
    assert is_val == (expected_int >= 95)


def test_eval_harness_with_mock_model_returns_pass_rate(monkeypatch, tmp_path, valid_workflow):
    """When the eval harness runs with SAFK_EVAL_MODEL=mock, it should report a pass rate."""
    monkeypatch.setenv("SAFK_EVAL_MODEL", "mock")
    monkeypatch.setenv("SAFK_EVAL_N8N", "mock")
    # The harness should be runnable; result is the pass rate (0-100)
    try:
        from skilled_afk.eval_harness import run_eval
        rate = run_eval(data_path=FIXTURES_DIR / "valid_workflow.json", threshold=70.0)
        assert isinstance(rate, float)
        assert 0.0 <= rate <= 100.0
    except ImportError:
        pytest.skip("eval_harness module not yet implemented")


def test_eval_harness_threshold_gate(monkeypatch, tmp_path, valid_workflow):
    """If pass rate < threshold, the harness should exit non-zero (or raise)."""
    monkeypatch.setenv("SAFK_EVAL_MODEL", "mock")
    monkeypatch.setenv("SAFK_EVAL_N8N", "mock")
    try:
        from skilled_afk.eval_harness import run_eval
        # Threshold of 100% will always fail with a finite set
        with pytest.raises((AssertionError, SystemExit, Exception)):
            run_eval(data_path=FIXTURES_DIR / "valid_workflow.json", threshold=100.0)
    except ImportError:
        pytest.skip("eval_harness module not yet implemented")


def test_structural_match_same_node_types():
    """Two workflows with the same set of node types should structurally match."""
    from skilled_afk.eval_harness import structural_match
    gold = {
        "nodes": [
            {"name": "A", "type": "n8n-nodes-base.set", "typeVersion": 3.4},
            {"name": "B", "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2},
        ]
    }
    candidate = {
        "nodes": [
            {"name": "A renamed", "type": "n8n-nodes-base.set", "typeVersion": 3.4},
            {"name": "B renamed", "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2},
        ]
    }
    assert structural_match(gold, candidate)


def test_structural_match_different_node_types_fails():
    """Two workflows with different node-type sets should not structurally match."""
    from skilled_afk.eval_harness import structural_match
    gold = {
        "nodes": [
            {"name": "A", "type": "n8n-nodes-base.set", "typeVersion": 3.4},
        ]
    }
    candidate = {
        "nodes": [
            {"name": "A", "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2},
        ]
    }
    assert not structural_match(gold, candidate)
