"""Zone state, kept between runs (docs/graph/zones/kinds.md#state): listed and reset,
kept by runs, dropped with its workflow, and at start-up for workflows deleted while it couldn't
be."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Iterator
from typing import Any

from .. import database
from ..compiler.zones import STATE_OUTPUT
from ..database import DatabaseError
from ..document import Workflow
from ..zone_state import Where, when
from .base import Cause, Invalid, OperationsBase, Unavailable, describe, user


class ZoneStateOps(OperationsBase):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._state_loop: asyncio.AbstractEventLoop | None = None
        # Workflows deleted while this engine runs: a run holding one's state keeps nothing.
        self._state_deleted: set[str] = set()

    async def list_zone_state(
        self, workflow: str, zone: str | None = None, limit: int | None = None, start: int = 0
    ) -> dict[str, Any]:
        """A workflow's kept states, or one zone's (its State Output's path), by zone and
        key: `limit` of them (None: all) after the first `start`, each one's values by item id,
        Last Run and Run Count, and how many there are in all (`total`)."""
        if limit is not None and limit < 1:
            raise Invalid("Give a limit of 1 or more")
        if start < 0:
            raise Invalid("Give a start of 0 or more")
        with _db():
            rows, total = await self.zone_state.states(_workflow(workflow), zone, limit, start)
        states = [
            {
                "zone": r["zone"],
                "key": r["key"],
                "values": r["values"],
                "last_run": when(r["at"]),
                "run_count": r["count"],
            }
            for r in rows
        ]
        return {"states": states, "total": total}

    async def reset_zone_state(
        self,
        workflow: str,
        zone: str | None = None,
        key: str | None = None,
        cause: Cause | None = None,
    ) -> int:
        """Forget a workflow's kept states, a zone's (None: every zone's) or one key's (None:
        every key's), so their next run starts from the starting values. How many there were."""
        wf = _workflow(workflow)
        with _db():
            gone = await self.zone_state.reset(wf, zone, key)
        if gone:
            name = (self.store.get(wf) or {}).get("name") or wf
            self._done(f"Reset the zone state of “{name}”", cause, workflow=wf)
            self._changed(
                "zone_state",
                workflow=wf,
                action="reset",
                **({"zone": zone} if zone is not None else {}),
                **({"key": key} if key is not None else {}),
                by=describe(cause or user()),
            )
        return gone

    def zones_apart(self, wf: Workflow) -> str:
        """What a plan of `wf` puts before its State zones' paths (`Plan.zones`): `<group>>`
        when it runs a group on its own, not its saved root."""
        saved = self.library.load(wf.id)
        return f"{wf.root}>" if saved is not None and saved.root != wf.root else ""

    async def save_zone_state(
        self, states: dict[Where, dict[str, Any]], cause: Cause | None = None
    ) -> None:
        """Keep what a run's zones gave, once it has finished (`RunState.save`), and say so. Not
        logged: a run's record says it ran."""
        # A workflow deleted as the run went keeps nothing, as its states were dropped with it.
        states = {
            w: s
            for w, s in states.items()
            if w[0] not in self._state_deleted or self.store.get(w[0]) is not None
        }
        if not states:
            return
        await self.zone_state.put(states)
        by = describe(cause or {"kind": "jig"})
        for wf in sorted({w for w, _, _ in states}):
            kept = [{"zone": z, "key": k} for w, z, k in states if w == wf]
            self._changed("zone_state", workflow=wf, action="saved", states=kept, by=by)

    async def sweep_zone_state(self) -> None:
        """Drop the states of workflows that are gone; from now, each as its workflow goes."""
        self._state_loop = asyncio.get_running_loop()
        with contextlib.suppress(DatabaseError):
            gone = [w for w in await self.zone_state.workflows() if self.store.get(w) is None]
            if gone:
                await self.zone_state.drop(gone)

    def _drop_state_soon(self, workflow: str) -> None:
        """Drop a deleted workflow's states, from whichever thread deleted it."""
        self._state_deleted.add(workflow)
        loop = self._state_loop
        if loop is not None and not loop.is_closed():
            loop.call_soon_threadsafe(self._drop_state, workflow)

    def _drop_state(self, workflow: str) -> None:
        async def drop() -> None:
            with contextlib.suppress(DatabaseError):  # swept at the next start
                await self.zone_state.drop([workflow])

        self._in_background(drop())

    def _prune_state_soon(self, wf: Workflow) -> None:
        """Drop the states of a saved workflow's zones that are gone (a State Output deleted, a
        group moved out), from whichever thread saved it."""
        loop = self._state_loop
        if loop is not None and not loop.is_closed():
            loop.call_soon_threadsafe(self._prune_state, wf)

    def _prune_state(self, wf: Workflow) -> None:
        async def prune() -> None:
            with contextlib.suppress(DatabaseError):  # pruned at the next save
                kept = await self.zone_state.zones(wf.id)
                if not kept:
                    return
                resolved, missing = self.library.resolve_workflow(wf)
                zones, unknown = zone_paths(resolved, set(missing))
                gone = sorted(
                    z for z in kept if z not in zones and not z.startswith(tuple(unknown))
                )
                for zone in gone:
                    await self.zone_state.reset(wf.id, zone, None)
                if gone:
                    self._changed(
                        "zone_state", workflow=wf.id, action="reset", by=describe({"kind": "jig"})
                    )

        self._in_background(prune())


def zone_paths(wf: Workflow, missing: set[str]) -> tuple[set[str], set[str]]:
    """The paths a workflow's State zones keep their states at
    (docs/graph/zones/kinds.md#the-state-kept), its linked groups resolved: through each instance,
    and `<group>>` before those of a local group run on its own; and the paths before the zones in
    groups that are missing, whose states can't be told gone. A loop over a stack: nesting has no
    limit, and a group already on the way down (a cycle, which can't run) isn't entered again."""
    zones: set[str] = set()
    unknown: set[str] = set()
    alone = [g for g, d in wf.groups.items() if g != wf.root and d.link is None]
    stack = [(wf.root, "", frozenset[str]())] + [(g, f"{g}>", frozenset[str]()) for g in alone]
    while stack:
        gid, prefix, above = stack.pop()
        group = wf.groups.get(gid)
        if group is None or gid in missing:
            unknown.add(prefix)
            continue
        for n in group.nodes:
            if n.type == STATE_OUTPUT:
                zones.add(prefix + n.id)
            elif n.group and n.group not in above:
                stack.append((n.group, f"{prefix}{n.id}/", above | {gid}))
    return zones, unknown


def _workflow(workflow: str) -> str:
    wf = workflow.strip()
    if not wf:
        raise Invalid("Give the workflow's id")
    return wf


@contextlib.contextmanager
def _db() -> Iterator[None]:
    try:
        yield
    except database.Unavailable as e:
        raise Unavailable(str(e)) from e
    except DatabaseError as e:
        raise Invalid(str(e)) from e
