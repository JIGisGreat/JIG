"""The first-start notice (docs/architecture/safeguards/image-safety-check.md#the-notice): what JIG
is for, shown the first time the editor opens, before setup or signing in, until it's answered with
I Understand. When it was answered is kept in the data folder (`notice.json`), first answer kept.
Only the person answers it, from the editor: it has no node and no operation, and Delete
Everything keeps it, as it keeps the account."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from .storage import read_json, write_json


def understood(path: Path) -> str | None:
    """When the notice was answered, as an ISO time; None before."""
    at = read_json(path).get("understood")
    return at if isinstance(at, str) and at else None


def understand(path: Path) -> str:
    """Keep that the notice was answered now, unless it was before; when it was."""
    if at := understood(path):
        return at
    at = datetime.now(UTC).isoformat(timespec="seconds")
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, {"understood": at})
    return at
