"""Zone state, kept between runs (docs/graph/zones/kinds.md#state).

`ZoneStateStore` keeps it in `system`'s `zone_state` table, JIG's own: a record per
workflow, zone (its Output's path in the flattened plan, after `<group>>` for a group run on
its own) and key, its values by item id as JSON text and their types (`types`, so a value kept
as another type is converted), when the run that kept it ran the zone (`at`, seconds since the
epoch) and how many runs have kept it (`count`). It's dropped with its workflow, never copied
with one, and a zone's when a save leaves the zone out.

`RunState` is one run's part: what its zones read and what they'll keep, saved once the run has
finished without failing, not by a viewer run (Run to Here, Ctrl+Shift+click). A run holds a
state's turn from reading it until it has saved or failed, so a second run of the same state
waits for the first, lending its turn in the queue as it waits. Tools run inside the run share
its part, so a zone run twice in one run takes up where it left off, two at once one after the
other (`using`).
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator
from contextvars import ContextVar
from datetime import datetime
from typing import TYPE_CHECKING, Any

from . import references
from .database import Database, plain
from .messages import msg

if TYPE_CHECKING:
    from .operations import Operations

DEFINE = """
DEFINE TABLE IF NOT EXISTS zone_state SCHEMALESS;
DEFINE INDEX IF NOT EXISTS zone_state_workflow ON zone_state FIELDS workflow;
"""

# A state: its workflow, zone and key.
Where = tuple[str, str, str]

# The states the calls this one is inside are using, so a call inside one (a tool its body's
# agent calls) uses it as they do rather than waiting for them.
_USING: ContextVar[frozenset[Where]] = ContextVar("zone_state_using", default=frozenset())


class ZoneStateStore:
    def __init__(self, db: Database):
        self.db = db
        self._defined = -1
        # Each state's turn while a run holds or waits for it, how many do, and the run
        # holding it.
        self._turns: dict[Where, asyncio.Lock] = {}
        self._wanted: dict[Where, int] = {}
        self.holders: dict[Where, str | None] = {}

    def forget_tables(self) -> None:
        """Its table was removed (Delete Everything): define it again on the next call. The
        turns stay with the runs holding them, and go as they end."""
        self._defined = -1

    async def _run(self, text: str, variables: dict[str, Any] | None = None) -> Any:
        if self._defined != self.db.generation or self.db.generation == 0:
            await self.db.one("root", DEFINE)
            self._defined = self.db.generation
        return plain(await self.db.one("root", text, variables))

    async def get(self, where: Where) -> dict[str, Any] | None:
        """A state as kept: {"values", "at", "count"}, or None if no run has kept it."""
        rows = await self._run(
            "SELECT values, types, at, count FROM type::record('zone_state', $id)",
            {"id": list(where)},
        )
        if not rows:
            return None
        row = rows[0]
        return {
            "values": json.loads(row["values"]),
            "types": row.get("types") or {},
            "at": row["at"],
            "count": row["count"],
        }

    async def put(self, states: dict[Where, dict[str, Any]]) -> None:
        """Keep states, in one call."""
        rows = [
            {
                "id": list(where),
                "workflow": where[0],
                "zone": where[1],
                "key": where[2],
                "values": json.dumps(s["values"]),
                "types": s.get("types") or {},
                "at": s["at"],
                "count": s["count"],
            }
            for where, s in states.items()
        ]
        await self._run(
            "FOR $r IN $rows { UPSERT type::record('zone_state', $r.id) SET "
            "workflow = $r.workflow, zone = $r.zone, key = $r.key, values = $r.values, "
            "types = $r.types, at = $r.at, count = $r.count RETURN NONE; };",
            {"rows": rows},
        )

    async def drop(self, workflows: list[str]) -> None:
        """Forget workflows' states."""
        await self._run(
            "DELETE zone_state WHERE workflow IN $workflows RETURN NONE",
            {"workflows": workflows},
        )

    async def states(
        self, workflow: str, zone: str | None = None, limit: int | None = None, start: int = 0
    ) -> tuple[list[dict[str, Any]], int]:
        """A workflow's states, or one zone's, by zone and key: `limit` of them (None: all)
        after the first `start`, and how many there are."""
        where = "WHERE workflow = $workflow" + (" AND zone = $zone" if zone is not None else "")
        variables = {"workflow": workflow, "zone": zone, "limit": limit, "start": start}
        rows = await self._run(
            f"SELECT zone, key, values, at, count FROM zone_state {where} ORDER BY zone, key"
            + (" LIMIT $limit" if limit is not None else "")
            + (" START $start" if start else ""),
            variables,
        )
        found = [{**r, "values": json.loads(r["values"])} for r in rows or []]
        if (limit is None or len(found) < limit) and (found or not start):
            return found, start + len(found)
        counted = await self._run(f"SELECT count() FROM zone_state {where} GROUP ALL", variables)
        return found, counted[0].get("count", 0) if counted else 0

    async def zones(self, workflow: str) -> set[str]:
        """The zones a workflow keeps states for, without their values."""
        rows = await self._run(
            "SELECT zone FROM zone_state WHERE workflow = $workflow GROUP BY zone",
            {"workflow": workflow},
        )
        return {r["zone"] for r in rows or []}

    async def reset(self, workflow: str, zone: str | None, key: str | None) -> int:
        """Forget a workflow's states, a zone's, or one key's; how many there were."""
        rows = await self._run(
            "DELETE zone_state WHERE workflow = $workflow"
            + (" AND zone = $zone" if zone is not None else "")
            + (" AND key = $key" if key is not None else "")
            + " RETURN BEFORE",
            {"workflow": workflow, "zone": zone, "key": key},
        )
        return len(rows or [])

    async def naming(self, prefix: str) -> set[str]:
        """The ids of the references with `prefix` (`image:`, `media:`) the states' values name,
        which the cache's sweep keeps (docs/graph/images/image-values.md#kept-while-used)."""
        rows = await self._run(
            "SELECT VALUE values FROM zone_state WHERE string::contains(values, $prefix)",
            {"prefix": prefix},
        )
        return set().union(*(references.ids_in(text, prefix) for text in rows or []))

    async def workflows(self) -> set[str]:
        """The workflows that have states kept."""
        rows = await self._run("SELECT workflow FROM zone_state GROUP BY workflow")
        return {r["workflow"] for r in rows or []}

    def want(self, where: Where) -> asyncio.Lock:
        """A state's turn, for a run to wait for or take; `unwant` once it's done with it."""
        self._wanted[where] = self._wanted.get(where, 0) + 1
        return self._turns.setdefault(where, asyncio.Lock())

    def give_back(self, where: Where) -> None:
        """The run holding a state's turn is done with it: the next waiting takes it."""
        self._turns[where].release()
        self.unwant(where)

    def unwant(self, where: Where) -> None:
        """A run is done with a state's turn: forgotten once no run holds or waits for it, so
        a key used once (a request's id) isn't kept in memory for good."""
        left = self._wanted.get(where, 1) - 1
        if left > 0:
            self._wanted[where] = left
        else:
            self._wanted.pop(where, None)
            self._turns.pop(where, None)


def when(at: float | None) -> str:
    """A time kept as ISO 8601 in the engine's time zone, as Current Time gives; empty if none."""
    if at is None:
        return ""
    return datetime.fromtimestamp(at).astimezone().isoformat(timespec="seconds")


class RunState:
    """What one run's State zones read and keep; `keep` is false for a viewer run, and
    `cause` the run, for the announcement of what it kept."""

    def __init__(
        self, ops: Operations, run: str | None, keep: bool, cause: dict[str, Any] | None = None
    ):
        self.ops, self.run, self.keep, self.cause = ops, run, keep, cause
        self.store: ZoneStateStore = ops.zone_state
        self.pending: dict[Where, dict[str, Any]] = {}
        self.held: list[Where] = []
        self._using: dict[Where, asyncio.Lock] = {}

    @contextlib.asynccontextmanager
    async def using(self, where: Where) -> AsyncIterator[None]:
        """A call of a state from its read until its put, one at a time in the run: two calls
        at once would both read what was kept before and one's change would be lost."""
        inside = _USING.get()
        if where in inside:
            yield
            return
        async with self._using.setdefault(where, asyncio.Lock()):
            token = _USING.set(inside | {where})
            try:
                yield
            finally:
                _USING.reset(token)

    async def read(self, where: Where) -> dict[str, Any] | None:
        """A state as this run finds it: what it has kept already, or what was kept before,
        once it's this run's turn."""
        if where in self.pending:
            return self.pending[where]
        if self.keep and where not in self.held:
            await self._take(where)
        return await self.store.get(where)

    def put(self, where: Where, state: dict[str, Any]) -> None:
        """A state for the run to keep once it has finished."""
        self.pending[where] = state

    async def save(self) -> None:
        if self.keep and self.pending:
            await self.ops.save_zone_state(self.pending, self.cause)

    def release(self) -> None:
        """The run has ended, saved or not: its turns go to the runs waiting."""
        for where in self.held:
            self.store.holders.pop(where, None)
            self.store.give_back(where)
        self.held.clear()

    async def _take(self, where: Where) -> None:
        turn = self.store.want(where)
        taken = False

        async def acquire() -> None:
            nonlocal taken
            await turn.acquire()
            taken = True
            self.held.append(where)  # at once, so a run stopped as it takes its turn back frees it
            self.store.holders[where] = self.run

        try:
            if not turn.locked():
                await acquire()
                return
            holder = self.store.holders.get(where)
            runs = self.ops.runs
            # The run holding it is waiting for this one: neither would ever go on.
            if runs is not None and any(
                r.id == holder and r.waiting for r in runs.ancestry(self.run)
            ):
                raise InUse()
            # Waiting for the run holding it, which the queue names, as a Run Workflow's wait.
            await self.ops.wait_aside(acquire(), holder or "state", {"run": self.run})
        finally:
            if not taken:  # refused, failed or stopped while waiting: `release` won't see it
                self.store.unwant(where)


IN_USE = msg("This zone state is held by the run that started this one, which is waiting for it")


class InUse(Exception):
    """The run holding a state's turn is waiting for the one asking for it."""
