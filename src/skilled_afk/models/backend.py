"""Model backends — the abstraction that decouples the CLI from any specific LLM.

`ModelBackend` is a `Protocol` (structural type — no inheritance required).
v0 ships `MockBackend` (always works, deterministic, used in CI + dev) and
a stub `LlamaCppBackend` (raises on instantiation; v0.1 wires the real
GGUF loader). The CLI never references a concrete class — it accepts
anything that satisfies the protocol.
"""

from __future__ import annotations

import copy
from typing import Any, Protocol, runtime_checkable

# A workflow dict as returned by the model. The exact shape is defined by
# n8n; the validator enforces the structural subset we care about.
WorkflowJSON = dict[str, Any]

SYSTEM_PROMPT: str = (
    "You are an expert n8n workflow builder. "
    "Given a user's request, output a valid n8n workflow JSON object. "
    "The object MUST have top-level keys: name (string), nodes (list), "
    "connections (dict), settings (dict). Output JSON only — no commentary."
)


# --- Protocol ---


@runtime_checkable
class ModelBackend(Protocol):
    """Structural interface for any model backend.

    Implementations must accept a user prompt and a system prompt, and
    return a workflow dict (or any value the validator can accept).
    """

    def generate(self, prompt: str, system_prompt: str) -> WorkflowJSON:
        """Generate a workflow for `prompt`, guided by `system_prompt`.

        Args:
            prompt: The user's natural-language request.
            system_prompt: The harness-supplied system message. The backend
                must accept it as a parameter (it must not manage the
                system prompt itself) — the harness is the source of truth.

        Returns:
            A workflow dict. Implementations should return JSON-serializable
            data the local validator can structurally check.
        """
        ...


# --- MockBackend ---


# A minimal, structurally-valid n8n workflow used as the MockBackend's
# deterministic response. Mirrors `evals/fixtures/valid_workflow.json`
# so the mock's output is what tests + the harness expect.
_MOCK_WORKFLOW: WorkflowJSON = {
    "name": "Mock workflow",
    "nodes": [
        {
            "name": "Schedule Trigger",
            "type": "n8n-nodes-base.scheduleTrigger",
            "typeVersion": 1.2,
            "position": [0, 0],
            "parameters": {"rule": {"interval": [{"hours": 1}]}},
        },
        {
            "name": "Set",
            "type": "n8n-nodes-base.set",
            "typeVersion": 3.4,
            "position": [200, 0],
            "parameters": {"assignments": {"assignments": []}},
        },
    ],
    "connections": {
        "Schedule Trigger": {"main": [[{"node": "Set", "type": "main", "index": 0}]]},
    },
    "settings": {"executionOrder": "v1"},
}


class MockBackend:
    """Deterministic, offline backend for v0 + tests.

    Returns a deep-copied, structurally-valid workflow for any input. The
    deep copy matters: callers may mutate the dict (e.g. add `request_id`),
    and the next call must return a clean template.
    """

    def generate(self, prompt: str, system_prompt: str) -> WorkflowJSON:
        """Return a deterministic, valid workflow. `prompt` is currently unused.

        Including `prompt` in the signature (and accepting it without
        branching on it) keeps the interface aligned with the real
        `LlamaCppBackend` and makes the mock drop-in for tests.
        """
        # `prompt` is accepted to keep the signature aligned with the real
        # backend; we do not branch on it.
        del prompt, system_prompt
        return copy.deepcopy(_MOCK_WORKFLOW)


# --- LlamaCppBackend (stub for v0; full implementation in v0.1) ---


class LlamaCppBackend:
    """Stub for the real `llama-cpp-python` backend (v0.1).

    v0 ships only `MockBackend`. This class exists so config can request
    `"backend": "llama-cpp"` without an ImportError, and so unit tests
    for FR-3 (config-driven backend selection) can verify the dispatch
    path. `__init__` succeeds (it just stores the repo_id/revision); the
    `generate` method raises because the real GGUF loader is a v0.1 feature.
    """

    def __init__(self, repo_id: str, revision: str = "main") -> None:
        self.repo_id = repo_id
        self.revision = revision

    def generate(self, prompt: str, system_prompt: str) -> WorkflowJSON:
        """Raise because the real model is a v0.1 feature.

        v0.1 will lazy-load GGUF weights from Hugging Face and run
        `llama-cpp-python`. For now, set `inference.backend: mock` in
        config to use `MockBackend`.
        """
        del prompt, system_prompt
        raise NotImplementedError(
            "LlamaCppBackend.generate is not implemented in v0; "
            "v0.1 will load GGUF and run llama-cpp-python. "
            "Use MockBackend for now (set `inference.backend: mock` in config)."
        )
