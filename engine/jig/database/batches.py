"""Deleting many of JIG's records a batch at a time: one statement over tens of thousands, its
answer every deleted row, outlasts the socket to the database."""

from __future__ import annotations

import contextlib
from collections.abc import Awaitable, Callable
from typing import Any

# Records deleted in one call.
DELETED = 2000


async def delete_all(
    run: Callable[[str, dict[str, Any]], Awaitable[Any]],
    table: str,
    field: str,
    value: str,
    put_back: Callable[[list[dict[str, Any]]], Awaitable[Any]],
    kept: list[dict[str, Any]] | None = None,
) -> int:
    """Delete the records of `table` whose `field` is `value`, each keyed by its `ref`; how
    many. With `kept`, they're added to it as they were. If a batch fails, those already gone
    are put back (`put_back`), so it's all or none."""
    gone: list[dict[str, Any]] = []
    try:
        while refs := await run(
            f"SELECT VALUE ref FROM {table} WHERE {field} = $value LIMIT {DELETED}",
            {"value": value},
        ):
            batch = await run(
                f"DELETE array::map($keys, |$k| type::record('{table}', $k)) RETURN BEFORE",
                {"keys": refs},
            )
            if not batch:
                break
            gone += batch
    except Exception:
        with contextlib.suppress(Exception):
            await put_back([{k: v for k, v in r.items() if k != "id"} for r in gone])
        raise
    if kept is not None:
        kept += gone
    return len(gone)
