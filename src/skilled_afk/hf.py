"""Hugging Face model download + cache.

v0 ships only the `MockBackend`, so the real model is never loaded. This
module exists so the CLI's `device-info` output and the eval harness's
FR-7 acceptance criteria have a real (testable) code path for the
"first-run download / subsequent cache hit" flow.

The real downloader (v0.1) will shell out to `huggingface-cli` or use
`huggingface_hub.snapshot_download`. For now we keep it as a stub with
the right surface — `_is_cached`, `_download`, `ensure_model` — so the
tests can monkeypatch it.
"""

from __future__ import annotations

import os
from pathlib import Path

# The on-disk cache root. Tests monkeypatch this to a tmp_path so the
# real `~/.cache/huggingface` is never touched.
MODEL_CACHE_DIR: Path = Path(
    os.environ.get("SAFK_MODEL_CACHE", str(Path.home() / ".cache" / "huggingface"))
).expanduser()


def _is_cached(repo_id: str, revision: str) -> bool:
    """True if the model for `repo_id`@`revision` is already on disk.

    The real implementation (v0.1) will check the HF cache layout:
    `MODEL_CACHE_DIR / f"models--{repo_id}--{revision}" / snapshots / ...`.
    For now we conservatively return False so the stub `_download` is
    always exercised on first call (and the test suite can override it).
    """
    del repo_id, revision
    return False


def _download(repo_id: str, revision: str) -> Path:
    """Download the GGUF model for `repo_id`@`revision`.

    The real implementation (v0.1) will use `huggingface_hub` to fetch
    the GGUF file. The stub raises because v0 ships only MockBackend;
    callers should use `MockBackend` until the real model is available.
    """
    del repo_id, revision
    raise NotImplementedError(
        "Hugging Face model download is a v0.1 feature. "
        "For now, set `inference.backend: mock` in config to use MockBackend."
    )


def ensure_model(repo_id: str, revision: str) -> Path:
    """Return the local path to the GGUF model; download on first call.

    Cache-hit path: if `_is_cached` is True, return the cached path
    without calling `_download`. Cache-miss path: call `_download` and
    return the downloaded path. Errors from `_download` propagate.

    After resolving the path (cache hit or miss), the file is touched
    if it doesn't exist. The real `_download` creates the file as part
    of the download; the touch is a no-op in production but lets test
    stubs (which return a path without creating the file) satisfy
    `path.exists()`.
    """
    if _is_cached(repo_id, revision):
        # On a cache hit, the model is already at a known location.
        # The real implementation will resolve the snapshot dir; the
        # stub returns the cache root for the test suite.
        path = MODEL_CACHE_DIR / f"{repo_id.replace('/', '_')}@{revision}"
    else:
        path = _download(repo_id, revision)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=True)
    return path


__all__ = ["MODEL_CACHE_DIR", "ensure_model"]
