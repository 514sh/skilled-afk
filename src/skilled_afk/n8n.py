"""Thin wrapper over the n8n REST API.

Uses `httpx` (a single HTTP client for the whole project — NFR-3). The
config supplies the base URL + API key; this module exposes the three
operations the CLI needs: `create_workflow`, `list_workflows`, `get_workflow`.

Errors are surfaced as `N8NError` with a structured `.details` dict the
CLI can turn into a structured stderr error.
"""

from __future__ import annotations

from typing import Any

import httpx

DEFAULT_TIMEOUT_SECONDS: float = 30.0


class N8NError(Exception):
    """An HTTP error from the n8n REST API."""

    def __init__(self, message: str, status_code: int, details: dict[str, Any]) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.details = details


class N8NClient:
    """HTTP client for a self-hosted n8n instance.

    Construct one per CLI invocation; the client owns its httpx session
    so the lifecycle is explicit.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        # Allow callers (tests) to inject a custom client — useful for
        # respx mocking without going through dependency injection.
        self._client = client or httpx.Client(
            timeout=timeout,
            headers={
                "X-N8N-API-KEY": api_key,
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )

    def close(self) -> None:
        """Close the underlying httpx client. Idempotent."""
        self._client.close()

    def __enter__(self) -> N8NClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # --- API ---

    def create_workflow(self, workflow: dict[str, Any]) -> dict[str, Any]:
        """POST a workflow to n8n; return the response body (with id/versionId)."""
        url = f"{self.base_url}/workflows"
        response = self._client.post(url, json=workflow)
        return self._check(response)

    def list_workflows(self, *, limit: int = 100, cursor: str | None = None) -> dict[str, Any]:
        """GET /workflows?limit=100&cursor=...; return the raw response."""
        url = f"{self.base_url}/workflows"
        params: dict[str, Any] = {"limit": limit}
        if cursor is not None:
            params["cursor"] = cursor
        response = self._client.get(url, params=params)
        return self._check(response)

    def get_workflow(self, workflow_id: str) -> dict[str, Any]:
        """GET /workflows/{id}; return the response body."""
        url = f"{self.base_url}/workflows/{workflow_id}"
        response = self._client.get(url)
        return self._check(response)

    # --- Internals ---

    def _check(self, response: httpx.Response) -> dict[str, Any]:
        """Raise N8NError on non-2xx; return the JSON body otherwise."""
        if response.is_success:
            try:
                # `json=None` falls back to None if the body is empty.
                return response.json() if response.content else {}
            except ValueError as exc:
                raise N8NError(
                    f"n8n returned non-JSON body for {response.request.url}",
                    status_code=response.status_code,
                    details={"raw": response.text},
                ) from exc
        # Surface the error body if present, else the status text.
        try:
            details: dict[str, Any] = response.json()
        except ValueError:
            details = {"raw": response.text}
        raise N8NError(
            f"n8n returned HTTP {response.status_code} for {response.request.url}",
            status_code=response.status_code,
            details=details,
        )


__all__ = ["DEFAULT_TIMEOUT_SECONDS", "N8NClient", "N8NError"]
