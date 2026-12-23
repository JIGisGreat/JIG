"""Values as a run's events carry them (docs/graph/execution/running.md#pipeline): JSON, long text
cut."""

from __future__ import annotations

import json
import math
from typing import Any

PREVIEW_TEXT_LIMIT = 20_000


def node_started(node: Any) -> dict[str, Any]:
    """A node's start as an event: its path, its type's id (for the label's context in the editor)
    and the label the editor shows."""
    return {
        "type": "node_started",
        "node": node.path,
        "node_type": node.spec.id,
        "label": node.label,
    }


def jsonable(value: Any, limit: int | None = PREVIEW_TEXT_LIMIT) -> Any:
    """A JSON-safe form of a value for events. Long text is cut to `limit` characters, so cut
    only what's shown (events, previews, records) and pass `limit=None` for a value that's kept
    or returned: a reply, a run's results. Non-finite floats, integers too large for JavaScript
    and unknown objects are sent as text."""
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, int) and not isinstance(value, bool) and abs(value) > 2**53:
        return _truncate(str(value), limit)
    if isinstance(value, str):
        return _truncate(value, limit)
    try:
        json.dumps(value, allow_nan=False)
        return value
    except (TypeError, ValueError):
        return _truncate(repr(value), limit)


def _truncate(text: str, limit: int | None) -> str:
    return text if limit is None or len(text) <= limit else text[:limit] + "…"
