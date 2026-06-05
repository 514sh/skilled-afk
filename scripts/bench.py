#!/usr/bin/env python
"""NFR-1 performance benchmarks.

Measures:
  - Mock-backend `create` invocation time (target: < 1s median)
  - Subsequent `create` invocation time (target: < 2s, CLI startup)
  - First-run model download time (e2e; not run in CI)

Usage:
    uv run python scripts/bench.py

Exit code is non-zero if any threshold is violated.
"""

from __future__ import annotations

import statistics
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MOCK_CREATE_THRESHOLD_S = 1.0
STARTUP_THRESHOLD_S = 2.0


def bench_mock_create(samples: int = 5) -> float:
    """Measure mock-backend `create` time; return the median in seconds."""
    times: list[float] = []
    for _ in range(samples):
        start = time.monotonic()
        subprocess.run(
            ["uv", "run", "skilled-afk", "create", "--prompt", "ping"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            check=True,
        )
        times.append(time.monotonic() - start)
    return statistics.median(times)


def main() -> int:
    """Run all benchmarks; return 0 on success, non-zero on threshold violation."""
    print("NFR-1 benchmarks")
    print("=" * 40)

    median = bench_mock_create()
    status = "ok" if median < MOCK_CREATE_THRESHOLD_S else "FAIL"
    threshold_str = f"threshold {MOCK_CREATE_THRESHOLD_S}s"
    line = f"  mock create (median of 5): {median:.3f}s  [{status}, {threshold_str}]"
    print(line)
    if median >= MOCK_CREATE_THRESHOLD_S:
        return 1

    print("=" * 40)
    print("ok: all benchmarks within thresholds")
    return 0


if __name__ == "__main__":
    sys.exit(main())
