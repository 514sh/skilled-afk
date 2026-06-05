"""
FR-9: Validator (JSON-Schema for top ~30 (type, typeVersion) pairs)
Acceptance:
  - JSON-Schema set covers the top 30 (type, typeVersion) pairs by frequency in training data
  - For known pairs: validates top-level required fields, type/typeVersion match, parameters shape
  - For unknown pairs: falls back to structural checks (top-level required fields only)
  - Emits structured error JSON on failure: {"error": "validation_failed", "reasons": [{"node", "field", "message"}]}
  - Fixture set of bad workflows is fully rejected; known-good passes

Layer: unit
Spec: spec.md (FR-9)
"""
import pytest


def test_valid_workflow_passes(valid_workflow):
    from skilled_afk.validator import validate
    errors = validate(valid_workflow)
    assert errors == []


def test_hallucinated_type_rejected(bad_workflow_hallucinated_type):
    from skilled_afk.validator import validate
    errors = validate(bad_workflow_hallucinated_type)
    assert len(errors) > 0
    assert any("type" in e["field"].lower() for e in errors if isinstance(e, dict))


def test_missing_required_fields_rejected(bad_workflow_missing_fields):
    from skilled_afk.validator import validate
    errors = validate(bad_workflow_missing_fields)
    assert len(errors) > 0
    fields = {e["field"] for e in errors}
    assert "connections" in fields or "settings" in fields


def test_bad_parameters_rejected(bad_workflow_bad_params):
    from skilled_afk.validator import validate
    errors = validate(bad_workflow_bad_params)
    assert len(errors) > 0


def test_unknown_type_version_passes_structural_check():
    """Unknown (type, typeVersion) falls back to structural checks; well-formed unknown workflow passes."""
    from skilled_afk.validator import validate
    workflow = {
        "name": "Unknown but well-formed",
        "nodes": [{
            "name": "Mystery",
            "type": "n8n-nodes-base.neverSeenThis",
            "typeVersion": 99,
            "position": [0, 0],
            "parameters": {},
        }],
        "connections": {},
        "settings": {},
    }
    errors = validate(workflow)
    assert errors == []


def test_unknown_type_with_missing_fields_reports_structural_errors():
    """Unknown type with missing top-level fields should still be caught by structural checks."""
    from skilled_afk.validator import validate
    workflow = {
        "name": "Incomplete",
        "nodes": [{
            "name": "Mystery",
            "type": "n8n-nodes-base.neverSeenThis",
            "typeVersion": 99,
            "position": [0, 0],
            "parameters": {},
        }]
        # missing connections, settings
    }
    errors = validate(workflow)
    assert len(errors) >= 1
    fields = {e["field"] for e in errors}
    assert "connections" in fields or "settings" in fields


def test_error_shape_is_structured(bad_workflow_hallucinated_type):
    """Each error must be a dict with at least node, field, message."""
    from skilled_afk.validator import validate
    errors = validate(bad_workflow_hallucinated_type)
    assert len(errors) > 0
    for error in errors:
        assert isinstance(error, dict)
        assert "node" in error
        assert "field" in error
        assert "message" in error


def test_empty_nodes_array_rejected():
    """A workflow with no nodes should be rejected (a workflow with 0 nodes is degenerate)."""
    from skilled_afk.validator import validate
    workflow = {
        "name": "Empty",
        "nodes": [],
        "connections": {},
        "settings": {},
    }
    errors = validate(workflow)
    assert len(errors) > 0


def test_node_missing_name_rejected():
    """A node without a name should be rejected (n8n requires unique node names)."""
    from skilled_afk.validator import validate
    workflow = {
        "name": "Bad",
        "nodes": [{
            "type": "n8n-nodes-base.set",
            "typeVersion": 3.4,
            "position": [0, 0],
            "parameters": {},
        }],
        "connections": {},
        "settings": {},
    }
    errors = validate(workflow)
    assert len(errors) > 0
    assert any("name" in e["field"].lower() for e in errors)
