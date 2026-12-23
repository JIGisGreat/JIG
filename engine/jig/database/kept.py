"""What a store reads whole from its table for Find Anything (`operations/finding.py`), chats'
titles, events' and contacts' names, kept between the store's own changes rather than read
again for every search."""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from typing import Any

from .connection import _Connection

Rows = list[dict[str, Any]]

# A call that reads only: one SELECT. Anything else may change the table.
_READ = re.compile(r"\s*SELECT\b[^;]*;?\s*", re.IGNORECASE)


def writes(text: str) -> bool:
    """Whether SurrealQL may change something: anything but a single SELECT."""
    return _READ.fullmatch(text) is None


class Kept:
    """A store's rows, read again after it changes its table (`changed`, which its every call
    that `writes` makes once the call ends), on a new connection, or while the database isn't
    open, so a search that can't reach it says so rather than answering from what's kept.
    Nothing else writes JIG's own tables: the writer and reader can't reach `system`."""

    def __init__(self, db: _Connection):
        self.db = db
        self._changes = 0
        self._rows: Rows | None = None
        self._read_at: tuple[int, int] = (-1, -1)

    def changed(self) -> None:
        self._changes += 1

    async def rows(self, read: Callable[[], Awaitable[Rows]]) -> Rows:
        """What `read` gives, kept; not to be changed by the caller."""
        # Taken before reading, so a change that ends while it reads is read again next time.
        at = (self.db.generation, self._changes)
        if self._rows is not None and self._read_at == at and self.db.ready:
            return self._rows
        rows = await read()
        self._rows, self._read_at = rows, at
        return rows
