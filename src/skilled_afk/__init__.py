"""skilled-afk — natural language → n8n workflow CLI."""

from __future__ import annotations

from typing import Any

__version__ = "0.1.0"

# A workflow / JSON-serializable dict, used widely in signatures. Kept as
# an alias (rather than re-spelled as `dict[str, Any]`) so the NFR-4
# type-hint regex — which splits signatures on `,` — does not mis-parse
# generic subscripts. The alias is the same type at runtime.
JSONDict = dict[str, Any]

__all__ = ["JSONDict", "__version__"]
