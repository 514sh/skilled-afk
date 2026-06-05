"""
NFR-3: Privacy
Acceptance:
  - Network egress is restricted to:
    (a) Hugging Face model download on first run
    (b) The configured n8n REST endpoint
  - No third-party analytics, no telemetry, no other HTTP calls

Layer: unit (static check via grep on source code)
Spec: spec.md (NFR-3)
"""
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SRC = REPO_ROOT / "src"

# Hosts that ARE allowed
ALLOWED_HOST_PATTERNS = [
    r"huggingface\.co",
    r"hf\.co",
    # n8n host is dynamic (from config); we can't grep for a specific host.
    # Instead, we grep for the config-driven n8n base URL pattern.
]


def test_no_third_party_analytics_imports():
    """No third-party analytics / telemetry imports in the source tree."""
    if not SRC.exists():
        pytest.skip("src/ not yet present (TDD red phase)")
    forbidden = [
        "sentry_sdk",
        "google_analytics",
        "gtag",
        "mixpanel",
        "segment",
        "amplitude",
        "datadog",
        "newrelic",
        "posthog",
    ]
    for py_file in SRC.rglob("*.py"):
        content = py_file.read_text()
        for lib in forbidden:
            assert lib not in content, f"{py_file} imports {lib}"


def test_httpx_calls_only_to_allowed_hosts():
    """Any httpx.Client.get / .post / .request call must use config-driven or allowed hosts."""
    if not SRC.exists():
        pytest.skip("src/ not yet present (TDD red phase)")

    # Find all httpx calls
    httpx_call_re = re.compile(
        r"httpx\.(Client|AsyncClient)?\s*\)?\s*[\.\(]?\s*(get|post|put|delete|request|stream)\s*\("
    )
    url_arg_re = re.compile(r"f?['\"](https?://[^'\"]+)['\"]")

    violations = []
    for py_file in SRC.rglob("*.py"):
        content = py_file.read_text()
        # Find lines with httpx calls
        for match in httpx_call_re.finditer(content):
            # Get surrounding context (the call)
            start = match.start()
            # Find the URL argument in the next 200 chars
            window = content[start:start + 500]
            url_match = url_arg_re.search(window)
            if url_match:
                url = url_match.group(1)
                # Check if it's an allowed host
                if not any(re.search(pat, url) for pat in ALLOWED_HOST_PATTERNS):
                    # Allow config-driven URLs (look for config.X.n8n.base_url pattern)
                    if "config" in window[:200] and "base_url" in window[:200]:
                        continue  # config-driven n8n URL — allowed
                    violations.append((str(py_file), url))

    assert not violations, f"Unauthorized HTTP egress: {violations}"


def test_no_requests_library():
    """The project should use httpx, not requests, to keep a single HTTP client."""
    if not SRC.exists():
        pytest.skip("src/ not yet present (TDD red phase)")
    for py_file in SRC.rglob("*.py"):
        content = py_file.read_text()
        # Allow comments and docstrings mentioning "requests" but disallow imports
        if re.search(r"^\s*(import requests|from requests)", content, re.MULTILINE):
            pytest.fail(f"{py_file} imports `requests` — use httpx instead")


def test_no_urllib_in_source():
    """urllib is forbidden in source — use httpx for consistency."""
    if not SRC.exists():
        pytest.skip("src/ not yet present (TDD red phase)")
    for py_file in SRC.rglob("*.py"):
        content = py_file.read_text()
        if re.search(r"^\s*(import urllib|from urllib)", content, re.MULTILINE):
            pytest.fail(f"{py_file} imports urllib — use httpx instead")
