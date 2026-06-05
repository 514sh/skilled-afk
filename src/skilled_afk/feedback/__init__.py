"""Feedback writer — turns user actions on a generated workflow into JSONL rows.

The writer is pluggable (FR-6): v0 ships `LocalJSONLWriter` (default) and
`NoOpWriter` (tests). Future versions may add a central-API writer.
"""

from __future__ import annotations

from skilled_afk.feedback.writer import FeedbackWriter, LocalJSONLWriter, NoOpWriter

__all__ = ["FeedbackWriter", "LocalJSONLWriter", "NoOpWriter"]
