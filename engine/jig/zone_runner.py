"""Running a zone's step (docs/graph/zones/how-zones-run.md#running-a-zone): its passes, each its
body's plan run by an executor of its own, with the pass's values as the zone Input's outputs and
what the body takes from outside it as done.

A body's nodes run in every pass, so their events and records are sent for one pass only, the
inspected one, and for a pass that fails; the zone sends `zone_pass` as each pass starts and
records a line for each (docs/graph/zones/inspecting-and-editing.md#events-and-progress). A State
zone's one pass is the zone's: its events are sent as any node's are, with no pass named. Each
pass's nodes use the run's cache, so a pass whose nodes get the same values as before reuses their
results.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import time
from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, Any

from . import made, types
from .calls import Held, NodeError
from .compiler import FlatNode, Source
from .database import DatabaseError
from .event_values import node_started
from .messages import Message
from .zone_state import IN_USE, InUse, when

if TYPE_CHECKING:  # the executor imports this module
    from .executor import Executor


async def run_zone(ex: Executor, node: FlatNode) -> None:
    started = time.perf_counter()
    try:
        if node.spec.id == "logic.repeat_output":
            await _repeat(ex, node)
        elif node.spec.id == "logic.state_output":
            await _state_zone(ex, node)
        else:
            await _for_each(ex, node)
    except NodeError as e:
        if e.path == node.path:  # the zone's own; a pass's node recorded its own
            ex._record(node, {}, None, started, error=e.message)
        raise
    except Held:  # a live run's slow or side-effect node in a pass: the zone waits on it too
        ex.emit({"type": "node_held", "node": node.path})
        raise


async def _repeat(ex: Executor, node: FlatNode) -> None:
    """Iterations passes, or until Continue is off after one, each from what the one before
    gave; Repeat Output gives the last pass's values, or the starting ones if none ran. Up to a
    node in its body (Run to Here), the passes stop at the inspected one."""
    started = time.perf_counter()
    ex.emit(node_started(node))
    items = node.items.get("state", [])
    state = {sid: ex.value(node.inputs[sid]) for sid, _ in items}
    iterations = ex.value(node.inputs["iterations"])
    given = {"iterations": iterations, **{name: state[sid] for sid, name in items}}
    with _Passes(ex, node) as passes:
        n = 0
        while n < iterations:
            out = await passes.run(n, iterations, {"iteration": n, **state})
            state = {sid: out[sid] for sid, _ in items}
            passes.let_go(state.values())  # what earlier passes made that this one dropped
            n += 1
            if not out.get("continue", True) or (passes.upto and n > passes.inspect):
                break
        passes.end(state.values())
    ex.finished(node, state, started, inputs=given)


async def _for_each(ex: Executor, node: FlatNode) -> None:
    """A pass per item of List, up to At Once of them at the same time; For Each Output gives
    each result's values as a list, in the list's order whatever order the passes ended in. Up
    to a node in its body (Run to Here), only the inspected pass runs, its results the lists."""
    started = time.perf_counter()
    ex.emit(node_started(node))
    values, at_once = ex.value(node.inputs["list"]), ex.value(node.inputs["at_once"])
    # Any output links into List: a list goes item by item, anything else is one item.
    values = [] if values is None else values if isinstance(values, list) else [values]
    given = {"list": values, "at_once": at_once}
    assert node.zone is not None
    count = len(values)
    passes = _Passes(ex, node, min(node.zone.inspect, count - 1))  # every pass runs
    gathered: dict[int, dict[str, Any]] = {}
    # Each worker takes the next item when it's free; up to a node, only the inspected one.
    order = iter([passes.inspect] if passes.upto and count else range(count))

    async def worker() -> None:
        for n in order:
            gathered[n] = await passes.run(n, count, {"element": values[n], "index": n})

    with passes:
        try:
            async with asyncio.TaskGroup() as tasks:
                for _ in range(min(max(at_once, 1), count)):
                    tasks.create_task(worker())
        except ExceptionGroup as e:  # the first pass to fail; the others are cancelled
            raise e.exceptions[0] from None
        results = [sid for sid, _ in node.items.get("results", [])]
        done = [gathered[n] for n in sorted(gathered)]
        lists = {sid: [g[sid] for g in done] for sid in results}
        passes.end(lists.values())
    ex.finished(node, lists, started, inputs=given)


async def _state_zone(ex: Executor, node: FlatNode) -> None:
    """One pass, from the state a run before this one kept, else each item's starting value;
    State Output gives what the pass gave, kept for the next run, or with Skip on, the
    state as it came, the body not run and nothing kept (docs/graph/zones/kinds.md#state)."""
    started, now = time.perf_counter(), time.time()
    ex.emit(node_started(node))
    items = node.items.get("state", [])
    state = {sid: ex.value(node.inputs[sid]) for sid, _ in items}
    key, reset = ex.value(node.inputs["key"]), ex.value(node.inputs["reset"])
    given = {"key": key, "reset": reset, **{name: state[sid] for sid, name in items}}
    kept, where = ex.env.state, (ex.workflow or "", ex.plan.zones + node.path, key)
    if kept is None or not ex.workflow:
        kept = None
    # One call of a state at a time in a run too, so two at once (For Each's passes calling
    # one tool) each take up where the other left off (docs/graph/zones/kinds.md#the-state-kept).
    async with kept.using(where) if kept is not None else contextlib.nullcontext():
        last = None
        if kept is not None:
            try:
                last = await kept.read(where)
            except InUse:
                raise NodeError(node.path, IN_USE) from None
            except DatabaseError as e:
                raise NodeError(
                    node.path, "The state couldn't be read: {error}", error=str(e)
                ) from e
        if last is not None and not reset:
            state = {sid: _carried(node, sid, last, state[sid]) for sid in state}
        else:
            last = None
        at = last["at"] if last else None
        passes = _Passes(ex, node, 0, one=True)
        out = await passes.run(
            0,
            1,
            {
                **state,
                "since_last_run": max(0.0, now - at) if at is not None else 0.0,
                "last_run": when(at),
                "run_count": last["count"] if last else 0,
            },
            gate="skip",
        )
        if not out.get("skip"):
            state = {sid: out[sid] for sid, _ in items}
            if kept is not None:
                kept.put(
                    where,
                    {
                        "values": _keepable(node, state),
                        "types": {sid: node.outputs.get(sid, "any") for sid in state},
                        "at": now,
                        "count": (last or {"count": 0})["count"] + 1,
                    },
                )
    ex.finished(node, state, started, inputs=given)


def _carried(node: FlatNode, sid: str, last: dict[str, Any], start: Any) -> Any:
    """An item's kept value as its type is now: converted as a link would if it was kept as
    another, else its starting value; an item added since starts from its starting value."""
    if sid not in last["values"]:
        return start
    value, was = last["values"][sid], last.get("types", {}).get(sid)
    now = node.outputs.get(sid, "any")
    if was is None or was == now:
        return value
    if not types.can_convert(was, now):
        return start
    try:
        return types.coerce(types.convert(value, was, now), now)
    except (TypeError, ValueError, KeyError):
        return start


def _keepable(node: FlatNode, state: dict[str, Any]) -> dict[str, Any]:
    """The state as JSON keeps it, or the item that can't be kept named."""
    names = dict(node.items.get("state", []))
    for sid, value in state.items():
        try:
            json.dumps(value, allow_nan=False)
        except (TypeError, ValueError):
            raise NodeError(
                node.path,
                "{name} can't be kept between runs: a {type} isn't a value JSON holds",
                name=names.get(sid, sid),
                type=type(value).__name__,
            ) from None
    return state


class _Passes:
    """One zone step's passes, and which pass's events and records are sent."""

    def __init__(self, ex: Executor, node: FlatNode, inspect: int | None = None, one: bool = False):
        assert node.zone is not None
        self.ex, self.node, self.zone = ex, node, node.zone
        self.one = one  # a State zone's pass, no more than the zone's step
        self.inspect = node.zone.inspect if inspect is None else inspect
        # Up to a node in the body, in the inspected passes of the zones around this one: the
        # passes stop at the inspected one; in their other passes, it runs whole.
        self.upto = node.zone.upto and ex.upto
        # What the body takes from outside it, which the step waited for.
        outside = {s.node for k, s in node.inputs.items() if k.startswith("@")}
        self.outside = {p: ex.values[p] for p in outside}
        # The last pass before the inspected one, held: shown if no later one runs.
        self.last: list[tuple[Callable[[dict[str, Any]], None], dict[str, Any]]] | None = None
        self.shown = False  # the inspected pass ran, perhaps before others did
        # What the passes made in the cache, let go once nothing names it (`made.py`), and
        # the ids the events sent name; a State zone's one pass is its zone's.
        self.made = None if one else made.Made(made.current())
        self.sent: set[str] = set()

    def __enter__(self) -> _Passes:
        return self

    def __exit__(self, *_: object) -> None:
        if self.made is not None:  # a failed or stopped zone's are the sweep's
            self.made.hand_to(None)

    async def run(
        self, n: int, passes: int, given: dict[str, Any], gate: str | None = None
    ) -> dict[str, Any]:
        """Run pass `n` with the Input's outputs `given`; what the Output takes, by socket id.
        With the Output's input `gate` on, read first, the rest of the body doesn't run."""
        ex, zone = self.ex, self.zone
        if not self.one:
            message = Message("Pass {n} of {passes}", n=n + 1, passes=passes)
            ex.emit(
                {
                    "type": "zone_pass",
                    "node": self.node.path,
                    "pass": n,
                    "passes": passes,
                    "message": str(message),
                    "said": message.said(),
                }
            )
        await asyncio.sleep(0)  # a stopped run stops between passes, however quick they are
        live = n == self.inspect
        held: list[tuple[Callable[[dict[str, Any]], None], dict[str, Any]]] = []

        def send(to: Callable[[dict[str, Any]], None]) -> Callable[[dict[str, Any]], None]:
            def tagged(item: dict[str, Any]) -> None:
                if not self.one:  # a zone's inside this one keeps its own pass
                    item = {"pass": n, **item}
                if live:
                    self._sending([item])
                    to(item)
                else:
                    held.append((to, item))

            return tagged

        record = send(ex.record) if ex.record is not None else None
        body = type(ex)(
            zone.body, send(ex.emit), ex.inputs, ex.env, ex.cache, ex.cache_mode, record,
            ex.workflow,
        )  # fmt: skip
        body.upto = self.upto and live
        body.live = ex.live
        body.values.update(self.outside)
        body.values[zone.input] = given
        body.schedule.done.update(body.values)
        body.observe(zone.input)
        started = time.perf_counter()
        mine = made.Made(self.made) if self.made is not None else None
        try:
            with mine.making() if mine is not None else contextlib.nullcontext():
                if gate is not None and await _gated(body, zone.body.outputs[gate]):
                    return {gate: True}
                await body.run_plan()
            out = {sid: body.value(src) for sid, src in zone.body.outputs.items()}
        except BaseException as e:
            if mine is not None:  # a failed or stopped pass's are the sweep's
                mine.hand_to(None)
            if isinstance(e, (Held, NodeError)):
                _flush(held)  # shown, whichever pass it was
            if isinstance(e, NodeError):
                self._line(n, started, e.message)
                if not self.one:
                    raise e.in_pass(n) from e
            raise
        self._line(n, started)
        if live:
            self.shown, self.last = True, None
        elif n < self.inspect and not self.shown:
            self.last = held
        if mine is not None:
            self.let_go(out.values(), mine)
            mine.hand_to(self.made)
        return out

    def let_go(self, given: Iterable[Any], made_by: made.Made | None = None) -> None:
        """Delete what the passes made (or one pass, `made_by`) that nothing names: not what
        the zone gives on (`given`), the events sent or held to send, or the result cache."""
        held = made_by or self.made
        if held is None or not held.paths:
            return
        mine = {p.name[:16] for p in held.paths}
        keep = made.ids_in(given) | self.sent
        if self.last is not None:
            keep |= made.ids_in(item for _, item in self.last)
        if self.ex.cache is not None:
            keep |= self.ex.cache.naming(mine)
        held.let_go(keep)

    def _sending(self, items: Iterable[dict[str, Any]]) -> None:
        if self.made is not None:
            self.sent |= made.ids_in(items)

    def end(self, given: Iterable[Any]) -> None:
        """The passes are over: if they ended before the inspected one, show the last. What
        they made that the zone's results (`given`) don't name goes, the rest the zone's
        around it."""
        if self.last is not None:
            self._sending(item for _, item in self.last)
            _flush(self.last)
            self.last = None
        self.let_go(given)
        if self.made is not None:
            self.made.hand_to(self.made.parent)

    def _line(self, n: int, started: float, error: str | None = None) -> None:
        """The activity log's line for a pass: its number, how it went and how long it took."""
        if self.ex.record is None or self.one:  # the zone's own record is the pass's
            return
        self.ex.record(
            {
                "node": self.node.path,
                "type": self.node.spec.id,
                "label": self.node.label,
                "pass": n,
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                **({"error": error} if error is not None else {}),
            }
        )


async def _gated(body: Executor, src: Source) -> bool:
    """Whether a pass's gate (State Output's Skip) is on, run first from the body if it's
    from there; if so, the body's other nodes are skipped."""
    if src.kind == "ref" and src.node in body.plan.nodes:
        await body.run_plan([src.node])
    if not body.value(src):
        return False
    if rest := sorted(set(body.plan.nodes) - body.schedule.done):
        through = sorted(c for p in rest for c in body.carriers.get(p, ()))
        body.emit({"type": "nodes_skipped", "nodes": rest, "through": through})
    return True


def _flush(held: list[tuple[Callable[[dict[str, Any]], None], dict[str, Any]]]) -> None:
    for to, item in held:
        to(item)
