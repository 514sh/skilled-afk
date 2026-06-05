"""Local workflow validator.

FR-0 ships a minimal validator: top-level required fields and a couple of
well-formedness rules for each node. FR-9 hardens this with a JSON-Schema
set for the top ~30 (type, typeVersion) pairs.

The contract: `validate(workflow) -> list[ValidationError]`. An empty list
means "valid"; a non-empty list is a structured error report. The CLI
turns non-empty results into a structured stderr error.
"""

from __future__ import annotations

from typing import Final, TypedDict

# --- Public types ---


class ValidationError(TypedDict):
    """A single validation failure.

    Attributes:
        node: Name of the offending node, or "<workflow>" for top-level issues.
        field: Dotted path to the field (e.g. "nodes[2].parameters").
        message: Human-readable explanation.
    """

    node: str
    field: str
    message: str


# Required top-level fields on every n8n workflow.
TOP_LEVEL_REQUIRED_FIELDS: Final[tuple[str, ...]] = (
    "name",
    "nodes",
    "connections",
    "settings",
)

# Required per-node fields (minimal structural check).
NODE_REQUIRED_FIELDS: Final[tuple[str, ...]] = (
    "name",
    "type",
    "typeVersion",
    "position",
    "parameters",
)


# --- Public API ---


def validate(workflow: object) -> list[ValidationError]:
    """Return an empty list if `workflow` is structurally valid; else structured errors.

    Args:
        workflow: The workflow dict to validate. Anything that is not a dict
            produces a single top-level error.

    Returns:
        A list of `ValidationError` dicts. Empty list = valid.
    """
    if not isinstance(workflow, dict):
        return [
            ValidationError(
                node="<workflow>",
                field=".",
                message=f"workflow must be a dict, got {type(workflow).__name__}",
            )
        ]

    errors: list[ValidationError] = []
    errors.extend(_check_top_level(workflow))
    # Only per-node checks if the top-level shape is OK enough to inspect `nodes`.
    nodes = workflow.get("nodes")
    if isinstance(nodes, list):
        for index, node in enumerate(nodes):
            errors.extend(_check_node(index, node))
    return errors


def validate_or_raise(workflow: object) -> None:
    """Validate `workflow`; raise `ValidationFailure` on any errors.

    Convenience for callers that prefer exception flow over error-list flow.
    """
    errors = validate(workflow)
    if errors:
        raise ValidationFailure(errors)


# --- Internals ---


def _check_top_level(workflow: dict[str, object]) -> list[ValidationError]:
    errors: list[ValidationError] = []
    for field in TOP_LEVEL_REQUIRED_FIELDS:
        if field not in workflow:
            errors.append(
                ValidationError(
                    node="<workflow>",
                    field=field,
                    message=f"missing required top-level field: {field!r}",
                )
            )
    # Type-and-shape checks for fields that *are* present.
    name = workflow.get("name")
    if "name" in workflow and (not isinstance(name, str) or not name):
        errors.append(
            ValidationError(
                node="<workflow>",
                field="name",
                message="name must be a non-empty string",
            )
        )
    nodes = workflow.get("nodes")
    if "nodes" in workflow and not isinstance(nodes, list):
        errors.append(
            ValidationError(
                node="<workflow>",
                field="nodes",
                message=f"nodes must be a list, got {type(nodes).__name__}",
            )
        )
    elif isinstance(nodes, list) and len(nodes) == 0:
        # A workflow with zero nodes is degenerate; n8n will reject it.
        errors.append(
            ValidationError(
                node="<workflow>",
                field="nodes",
                message="nodes must be a non-empty list",
            )
        )
    connections = workflow.get("connections")
    if "connections" in workflow and not isinstance(connections, dict):
        errors.append(
            ValidationError(
                node="<workflow>",
                field="connections",
                message=f"connections must be a dict, got {type(connections).__name__}",
            )
        )
    settings = workflow.get("settings")
    if "settings" in workflow and not isinstance(settings, dict):
        errors.append(
            ValidationError(
                node="<workflow>",
                field="settings",
                message=f"settings must be a dict, got {type(settings).__name__}",
            )
        )
    return errors


def _check_node(index: int, node: object) -> list[ValidationError]:
    errors: list[ValidationError] = []
    if not isinstance(node, dict):
        errors.append(
            ValidationError(
                node=f"nodes[{index}]",
                field=".",
                message=f"node must be a dict, got {type(node).__name__}",
            )
        )
        return errors

    name_value: object = node.get("name") if isinstance(node, dict) else None
    node_label = name_value if isinstance(name_value, str) else f"nodes[{index}]"

    for field in NODE_REQUIRED_FIELDS:
        if field not in node:
            errors.append(
                ValidationError(
                    node=node_label,
                    field=field,
                    message=f"missing required field: {field!r}",
                )
            )
    # `parameters` must be a dict (n8n will reject other shapes).
    params = node.get("parameters")
    if "parameters" in node and not isinstance(params, dict):
        errors.append(
            ValidationError(
                node=node_label,
                field="parameters",
                message=f"parameters must be a dict, got {type(params).__name__}",
            )
        )
    return errors


# --- Exceptions ---


class ValidationFailure(Exception):
    """Raised by `validate_or_raise` when a workflow fails validation."""

    def __init__(self, errors: list[ValidationError]) -> None:
        self.errors = errors
        super().__init__(f"workflow failed validation: {len(errors)} error(s)")
