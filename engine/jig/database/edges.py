"""Edges between records (docs/architecture/database/records.md#edges): related, unrelated and
followed. An edge is a record of its own, in a table of edges, from one record (its `in`) to another
(its `out`), with fields of its own; SurrealDB deletes a record's edges with it."""

from __future__ import annotations

from typing import Any

from .connection import _Connection
from .names import (
    USER,
    DatabaseError,
    MissingTable,
    NotFoundError,
    _ident,
    failed,
    table_name,
)
from .values import format_id, parse_id, typed

DIRECTIONS = ("out", "in", "both")
# How far Get Related follows edges, and the most records it gives.
MAX_DEPTH = 10
MAX_RELATED = 1000
# The most edges read from one step's records; past it, what's left is counted as left out.
STEP_EDGES = 10_000


class _Edges(_Connection):
    async def relate(
        self, frm: Any, table: str, to: Any, data: dict[str, Any] | None = None, rid: Any = None
    ) -> dict[str, Any]:
        """An edge from `frm` to `to` in `table` (made a table of edges if it isn't there), with
        `data` as its fields; `rid` gives its whole id instead, to put an unrelated edge back.
        Both records must be there."""
        a, b = parse_id(frm), parse_id(to)
        edge: dict[str, Any] = {
            k: typed(v) for k, v in (data or {}).items() if k not in ("id", "in", "out")
        }
        if rid not in (None, ""):
            edge["id"] = parse_id(rid)
            table = edge["id"].table_name
        table = table_name(table)
        for end in (a, b):
            if not await self._there(end):
                raise NotFoundError("no record {rid}", rid=format_id(end))
        rows = await self.one(
            "writer",
            f"DEFINE TABLE IF NOT EXISTS {_ident(table)} TYPE RELATION SCHEMALESS;"
            f"INSERT RELATION INTO {_ident(table)} $edge",
            {"edge": {**edge, "in": a, "out": b}},
        )
        return rows[0]

    async def unrelate(self, frm: Any, table: str, to: Any) -> list[dict[str, Any]]:
        """Delete `table`'s edges from `frm` to `to`, or every one from `frm` or to `to` when
        the other isn't given; returns them as they were, to put them back."""
        table = table_name(table)
        given = [x not in (None, "") for x in (frm, to)]
        if not any(given):
            raise DatabaseError("give the record the edges are from, the one they're to, or both")
        a, b = (parse_id(x) if g else None for x, g in zip((frm, to), given, strict=True))
        start, arrow, other = (a, "->", "out") if a is not None else (b, "<-", "in")
        match = f" WHERE {other} = $other" if a is not None and b is not None else ""
        try:
            rows = await self.one(
                "writer",
                f"LET $e = array::flatten((SELECT VALUE {arrow}{_ident(table)} FROM [$start]));"
                f"DELETE (SELECT VALUE id FROM $e{match}) RETURN BEFORE",
                {"start": start, "other": b},
            )
        except MissingTable:
            return []
        return rows or []

    async def related(
        self,
        rid: Any,
        direction: str = "out",
        table: str = "",
        depth: int = 1,
        limit: int = 100,
        database: str = USER,
    ) -> dict[str, Any]:
        """The records reached from `rid`, a record's id or a list of them, by their edges
        (`out` from them, `in` to them, or `both`), of `table` or any, out to `depth` steps; the
        edges followed between them; whether `limit` or a step's edges left any out; and how
        many records found `limit` left out (`left`)."""
        if direction not in DIRECTIONS:
            raise DatabaseError(
                "no direction {direction}: it's out, in or both", direction=repr(direction)
            )
        which = self._which(database)
        edge = _ident(table_name(table)) if table else "?"
        depth = max(1, min(int(depth or 1), MAX_DEPTH))
        limit = max(1, min(int(limit or 100), MAX_RELATED))
        starts = [parse_id(x) for x in (rid if isinstance(rid, list) else [rid]) if x]
        if not starts:
            raise DatabaseError("give the id of a record to start from")
        seen: dict[str, Any] = {format_id(s): s for s in starts}
        begun = len(seen)
        left: set[str] = set()
        followed: dict[str, dict[str, Any]] = {}
        frontier, more = list(seen.values()), False
        ways = [w for w in ("out", "in") if direction in (w, "both")]
        steps = "; ".join(
            f"SELECT * FROM array::distinct(array::flatten((SELECT VALUE "
            f"{'->' if w == 'out' else '<-'}{edge} FROM $ids))) LIMIT {STEP_EDGES + 1}"
            for w in ways
        )
        for _ in range(depth):
            if not frontier:
                break
            found = await self._each(which, steps, {"ids": frontier})
            frontier = []
            for way, rows in zip(ways, found, strict=True):
                if len(rows) > STEP_EDGES:
                    more, rows = True, rows[:STEP_EDGES]
                for e in rows:
                    key = format_id(e["id"])
                    if key in followed or not _is_edge(e):
                        continue
                    end = e["out"] if way == "out" else e["in"]
                    if (k := format_id(end)) not in seen:
                        if len(seen) - begun >= limit:
                            more = True
                            left.add(k)
                            continue
                        seen[k] = end
                        frontier.append(end)
                    followed[key] = e
        reached = list(seen.values())[begun:]
        rows = (await self._each(which, "SELECT * FROM $ids", {"ids": reached}))[0]
        by_id = {format_id(r["id"]): r for r in rows}
        there = {*list(seen)[:begun], *by_id}
        return {
            "records": [by_id[k] for k in seen if k in by_id],
            "edges": [
                e
                for e in followed.values()
                if format_id(e["in"]) in there and format_id(e["out"]) in there
            ],
            "more": more,
            "left": len(left),
        }

    async def _there(self, rid: Any) -> bool:
        try:
            return bool(await self.one("writer", "SELECT VALUE id FROM $id", {"id": rid}))
        except MissingTable:
            return False

    async def _each(self, which: str, text: str, variables: dict[str, Any]) -> list[list[Any]]:
        """Each statement's rows, a table never made's none."""
        out = []
        for r in await self.run(which, text, variables):
            if r.get("status") == "ERR":
                error = failed(r.get("result"))
                if not isinstance(error, MissingTable):
                    raise error
            out.append((r.get("result") or []) if r.get("status") == "OK" else [])
        return out


def _is_edge(row: Any) -> bool:
    return isinstance(row, dict) and "in" in row and "out" in row
