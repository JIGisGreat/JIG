"""Execute a compiled plan (docs/graph/execution/running.md#pipeline, steps 4–5).

A run starts from what the Group Output (or the viewer) takes from and pulls the rest: a node
runs once something running needs it, and a lazy input is pulled only if its node's `needs()`
asks for it, so a switch runs only the route it picks (docs/graph/execution/running.md#lazy-inputs).
Nodes start as soon as what they need has finished, so independent branches run concurrently.
That matters for async AI and network calls. A sync `run()` executes on the event loop and
should stay cheap; long CPU work belongs in an async node that offloads it (for example with
`asyncio.to_thread`).

`schedule.py` keeps the books: what's demanded, ready and waiting, and what can no longer run.

With a result cache, a node whose values match an earlier run reuses that run's outputs and
streamed text instead of running (docs/graph/execution/caching-and-live-runs.md#caching). A live run
never starts a slow or side-effect node: one it can't reuse is held, and the run ends once the rest
has run (docs/graph/execution/caching-and-live-runs.md#live-runs).
"""

from __future__ import annotations

import asyncio
import inspect
import time
from collections.abc import Callable
from collections.abc import Set as AbstractSet
from dataclasses import replace
from typing import Any

from . import fields
from .cache import CacheMode, ResultCache
from .calls import Held, NodeError, asked, items_returned, lazy_inputs
from .compiler import FlatNode, Plan, Probe, Source
from .context import NodeContext, RunEnv
from .event_values import jsonable, node_started
from .messages import quoted
from .passed import asking, typed_only
from .paths import resolve_paths
from .schedule import Schedule
from .settings import Settings
from .types import coerce, convert, spreads
from .zone_runner import run_zone

Emit = Callable[[dict[str, Any]], None]
# Receives each node's activity record (docs/architecture/logging.md#activity-records).
Record = Callable[[dict[str, Any]], None]


class Executor:
    def __init__(
        self,
        plan: Plan,
        emit: Emit,
        inputs: dict[str, Any] | None = None,
        env: RunEnv | None = None,
        cache: ResultCache | None = None,
        cache_mode: CacheMode = "reuse",
        record: Record | None = None,
        workflow: str | None = None,
        live: bool = False,
    ):
        self.plan = plan
        # A live run: slow and side-effect nodes are reused or held, never run.
        self.live = live
        # The nodes it held, in the order it reached them.
        self.held: list[str] = []
        self.emit = emit
        self.record = record
        self.inputs = inputs or {}
        # Only node editor runs use the cache
        # (docs/graph/execution/caching-and-live-runs.md#caching).
        self.cache = cache if cache_mode != "off" else None
        self.cache_mode: CacheMode = cache_mode
        # The workflow's id, so its entries can be cleared by workflow or node.
        self.workflow = workflow
        self.env = env or RunEnv(files=resolve_paths().files, settings=Settings.from_env())
        self.values: dict[str, dict[str, Any]] = {}
        # producer path -> previews observing it
        self.watchers: dict[str, list[str]] = {}
        for path, src in plan.previews.items():
            if src is not None and src.kind == "ref":
                self.watchers.setdefault(src.node, []).append(path)
        # producer path -> the reroutes, previews and instances' outputs its value passes through,
        # which are skipped with it (docs/graph/execution/running.md#lazy-inputs)
        self.carriers = {p: list(v) for p, v in self.watchers.items()}
        for path, producer in plan.passed.items():
            self.carriers.setdefault(producer, []).append(path)
        self.schedule = Schedule(plan)
        # Watched nodes whose outputs haven't been sent yet
        # (docs/graph/execution/running.md#run-to-here).
        self.unsent = dict(plan.watched)
        # Whether a zone up to a node (Run to Here) stops at its inspected pass here: the run's
        # plan, and the inspected passes of the zones around it (zone_runner.py).
        self.upto = True

    def value(self, src: Source) -> Any:
        if src.kind == "ref":
            v = self.values[src.node][src.output]
        elif src.kind == "root_input":
            v = self.inputs.get(src.socket)
            if v is None:  # not given: the socket's default, as for a group instance's input
                v = src.value
        else:
            v = src.value
        # A field between JIG's sockets is converted as a calculation (docs/graph/fields.md#the-
        # value); a shader value into MaterialX's sockets as `types.py` has it.
        field = fields.is_field(v)
        for a, b in zip(src.chain, src.chain[1:], strict=False):
            calculated = field and a in fields.TYPES and b in fields.TYPES
            v = fields.converted(v, a, b) if calculated else convert(v, a, b)
        if field:
            return v
        if src.chain and src.chain[-1] == "tools" and src.chain[0] != "tools":
            v = asking(v)
        return coerce(v, src.chain[-1]) if src.chain else v

    def joined(self, src: Source) -> list[Any]:
        """A multi-input slot's values: a list straight into a socket of text gives its items
        (`spreads`, docs/graph/nodes/special-sockets.md#multi-input-sockets)."""
        *before, to = src.chain or ("any",)
        spread = bool(before) and spreads(before[-1], to)
        items = self.value(replace(src, chain=tuple(before))) if spread else None
        if not isinstance(items, list):
            return [self.value(src)]
        return [coerce(convert(v, "json", to), to) for v in items]

    def arguments(self, node: FlatNode, unpulled: AbstractSet[str] = frozenset()) -> dict[str, Any]:
        """What `run` (or `needs`) is called with; a lazy input not pulled is None."""
        skip = {*unpulled, *(k for keys in node.multi.values() for k in keys)}
        values = {k: None if k in skip else self.value(s) for k, s in node.inputs.items()}
        kwargs = {
            **node.properties,
            **{
                i.id: [
                    v
                    for k in node.multi[i.id]
                    for v in ([None] if k in unpulled else self.joined(node.inputs[k]))
                ]
                if i.multi
                else values[i.id]
                for i in node.spec.inputs
            },
            # Item lists arrive as name -> value, in item order (docs/graph/nodes/item-lists.md).
            **{lid: {name: values[sid] for sid, name in its} for lid, its in node.items.items()},
            # Output lists as name -> type id, which `run` returns values for by name
            # (docs/graph/nodes/item-lists.md#output-items).
            **{lid: {name: t for _, name, t in its} for lid, its in node.output_items.items()},
        }
        typed_only(node, kwargs)
        for inp in node.spec.inputs:  # menus fed through links or workflow inputs
            if inp.id in unpulled:  # None until it's pulled, and checked then
                continue
            options = {o["value"] for o in inp.options or []}
            if lst := next((x for x in node.spec.items if x.menu == inp.id), None):
                # A menu of the node's items is saved as an item's id, or given its name by a
                # model or by hand; the run gets the name (docs/graph/nodes/item-lists.md).
                its = node.items.get(lst.id, [])
                names = {**{name: name for _, name in its}, **dict(its)}
                options = set(names)
                if isinstance(v := kwargs.get(inp.id), str) and v in names:
                    kwargs[inp.id] = names[v]
            if options and kwargs.get(inp.id) not in options:
                raise NodeError(
                    node.path,
                    "{name}: {value} is not one of its options",
                    name=inp.name,
                    value=quoted(kwargs.get(inp.id)),
                )
        return kwargs

    def pull(self, node: FlatNode, pulled: AbstractSet[str] = frozenset()) -> set[str]:
        """The keys of `node.inputs` its `needs()` asks for, of its lazy ones, given the values of
        those `pulled` already."""
        lazy = lazy_inputs(node)
        if not lazy:
            return set()
        started = time.perf_counter()
        kwargs: dict[str, Any] = {}
        try:
            kwargs = self.arguments(node, set(lazy) - pulled)
            return asked(node, lazy, kwargs, frozenset(lazy[k] for k in pulled))
        except NodeError as e:  # logged, as an error in run() is
            self._record(node, kwargs, None, started, error=e.message)
            raise

    async def run_node(self, node: FlatNode, pulled: AbstractSet[str] = frozenset()) -> None:
        if node.zone is not None:  # its passes (docs/graph/zones/how-zones-run.md#running-a-zone)
            await run_zone(self, node)
            return
        started = time.perf_counter()
        try:
            kwargs = self.arguments(node, set(lazy_inputs(node)) - pulled)
        except NodeError as e:
            self._record(node, {}, None, started, error=e.message)
            raise
        required = self.schedule.required(node.path)
        on_demand = [o.id for o in node.spec.outputs if o.on_demand]
        cache = self.cache if node.spec.cache else None
        keyed = dict(kwargs)
        # A result made without an on-demand output can't stand in for one with it.
        if on_demand:
            keyed["__outputs__"] = sorted(required & set(on_demand))
        with_ = getattr(node.spec.cls, "cached_with", None)
        if cache is not None and with_ is not None and (also := with_(self.env.ops, kwargs)):
            keyed["__with__"] = also
        key = cache.key(node.spec, keyed) if cache is not None else None
        hit = cache.get(key) if cache is not None and key and self.cache_mode == "reuse" else None
        if hit is not None:
            # A reused node goes straight to finished, so it doesn't look as if it ran again.
            self._tag(key, node)
            result, streams = hit
            if ops := self.env.ops:  # what it read is in this run too (untrusted.py)
                at = NodeContext(node.path, self.env, self.emit)
                ops.note_outside(node.spec, kwargs, result, at)
            for channel, text in streams.items():
                self.emit(dict(type="node_stream", node=node.path, channel=channel, text=text))
            self.finished(node, result, started, cached=True, inputs=kwargs)
            return
        if self.live and (node.spec.slow or node.spec.side_effects or not node.spec.live):
            self.emit({"type": "node_held", "node": node.path})
            raise Held([node.path])
        self.emit(node_started(node))
        try:
            try:
                instance = node.spec.cls()
                instance.ctx = NodeContext(
                    node.path, self.env, self.emit, node.label, required, self.record
                )
                if ops := self.env.ops:  # what it reads from outside noted: untrusted.py
                    result = await ops.run_noted(instance, node.spec, kwargs)
                elif inspect.isawaitable(result := instance.run(**kwargs)):
                    result = await result
            except asyncio.CancelledError:
                raise
            except Exception as e:  # node code is user code: report, don't crash the engine
                raise NodeError.of(node.path, e) from e
            if not isinstance(result, dict):
                raise NodeError(
                    node.path, "run() returned {type}, expected dict", type=type(result).__name__
                )
            for o in on_demand:
                result.setdefault(o, None)
            result = items_returned(node, result)
            if missing := [o for o in node.outputs if o not in result]:
                raise NodeError(
                    node.path, "run() did not return outputs {missing}", missing=missing
                )
        except NodeError as e:
            self._record(node, kwargs, None, started, error=e.message)
            raise
        stored = cache is not None and bool(key) and cache.put(key, result, instance.ctx.streams)
        if stored:
            self._tag(key, node)
        self.finished(node, result, started, inputs=kwargs, stored=stored)

    def _tag(self, key: str | None, node: FlatNode) -> None:
        if key and self.cache is not None and self.workflow:
            self.cache.tag(key, self.workflow, node.path)

    def _record(
        self,
        node: FlatNode,
        inputs: dict[str, Any],
        outputs: dict[str, Any] | None,
        started: float,
        cached: bool = False,
        error: str | None = None,
    ) -> None:
        """Report what a node did, with secret values hidden
        (docs/architecture/logging.md#values)."""
        if self.record is None:
            return
        from .activity import SECRET, summarize  # activity imports this module

        spec = node.spec
        hidden_in = {i.id for i in spec.inputs if i.secret} | {
            it.id for it in spec.items if it.secret
        }
        hidden_out = {o.id for o in spec.outputs if o.secret} | {
            sid
            for lst in spec.items
            if lst.output and lst.secret
            for sid, *_ in node.output_items[lst.id]
        }
        rec: dict[str, Any] = {
            "node": node.path,
            "type": spec.id,
            "label": node.label,
            "inputs": {k: SECRET if k in hidden_in else summarize(v) for k, v in inputs.items()},
            "duration_ms": round((time.perf_counter() - started) * 1000, 2),
        }
        if outputs is not None:
            rec["outputs"] = {
                k: SECRET if k in hidden_out else summarize(v) for k, v in outputs.items()
            }
        if cached:
            rec["cached"] = True
        if spec.side_effects:
            rec["side_effects"] = spec.side_effects
        if error is not None:
            rec["error"] = error
        self.record(rec)

    def finished(
        self,
        node: FlatNode,
        result: dict[str, Any],
        started: float,
        cached: bool = False,
        inputs: dict[str, Any] | None = None,
        stored: bool = False,
    ) -> None:
        """`cached`: the result was reused from the cache; `stored`: it was put there, so the
        next run with the same inputs reuses it."""
        self.values[node.path] = result
        self._record(node, inputs or {}, result, started, cached=cached)
        self.emit(
            {
                "type": "node_finished",
                "node": node.path,
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                **({"cached": True} if cached else {}),
                **({"stored": True} if stored else {}),
            }
        )
        self.observe(node.path)

    def observe(self, path: str) -> None:
        """The node at `path` has its values: send the previews and watched nodes they show."""
        for preview in self.watchers.get(path, []):
            self.emit_preview(preview)
        for watched, probes in list(self.unsent.items()):
            if self.holds(probes):
                del self.unsent[watched]
                self.emit_outputs(watched, probes)

    def holds(self, probes: list[Probe]) -> bool:
        return all(p.source.kind != "ref" or p.source.node in self.values for p in probes)

    def emit_outputs(self, path: str, probes: list[Probe]) -> None:
        outputs = {p.id: jsonable(self.value(p.source)) for p in probes}
        self.emit({"type": "node_outputs", "node": path, "outputs": outputs})

    def emit_preview(self, path: str) -> None:
        src = self.plan.previews[path]
        if src is not None:  # a Preview with nothing linked shows nothing
            self.emit({"type": "preview", "node": path, "value": jsonable(self.value(src))})

    async def run(self) -> dict[str, Any]:
        """Run what the plan's roots need. Returns the root Group Output values."""
        for path, src in self.plan.previews.items():
            if src is not None and src.kind != "ref":
                self.emit_preview(path)
        await self.run_plan()
        values = {sid: self.value(src) for sid, src in self.plan.outputs.items()}
        # Run to Here: the node's outputs, unless a zone's inspected pass sent them.
        if self.plan.probes and self.plan.viewer and self.holds(self.plan.probes):
            self.emit_outputs(self.plan.viewer, self.plan.probes)
        if self.plan.viewer is None:  # a viewer run doesn't reach the Group Output
            self.emit({"type": "result", "outputs": {k: jsonable(v) for k, v in values.items()}})
        return {k: jsonable(v, None) for k, v in values.items()}  # whole: a reply is saved from it

    async def run_plan(self, roots: list[str] | None = None) -> None:
        """Run what the plan's roots need, the run's or a zone's pass's, or what `roots` do."""
        nodes, schedule = self.plan.nodes, self.schedule
        running: dict[asyncio.Task, str] = {}

        def decided(p: str) -> bool:
            """Ask `needs()` until it's decided (True: run it) or waits (False)."""
            again = getattr(nodes[p].spec.cls, "needs_again", False)
            while p not in schedule.decided:
                pulled = schedule.pulled.get(p, set())
                if schedule.decide(p, self.pull(nodes[p], pulled), again):
                    return False
            return True

        def start_ready() -> None:
            while (p := schedule.pop()) is not None:
                # What it waits for is done: what else does it need, now it has those values?
                if not decided(p):
                    continue
                running[asyncio.create_task(self.run_node(nodes[p], schedule.pulled[p]))] = p
            # What the round's decisions didn't pull is skipped once nothing else can pull it,
            # in one event however many switches decided.
            if skipped := schedule.newly_skipped():
                through = sorted(c for n in skipped for c in self.carriers.get(n, ()))
                self.emit({"type": "nodes_skipped", "nodes": skipped, "through": through})

        schedule.demand(self.plan.roots if roots is None else roots)
        try:
            start_ready()
            while running:
                finished, _ = await asyncio.wait(running, return_when=asyncio.FIRST_COMPLETED)
                for task in finished:
                    path = running.pop(task)
                    try:
                        task.result()  # re-raises NodeError
                    except Held as e:  # what needs it waits for good; the rest goes on
                        self.held += [p for p in e.paths if p not in self.held]
                        continue
                    schedule.finish(path)
                start_ready()
            if self.held:
                raise Held(self.held)
        finally:
            for task in running:
                task.cancel()
            if running:
                await asyncio.gather(*running, return_exceptions=True)


async def execute(
    plan: Plan,
    emit: Emit,
    inputs: dict[str, Any] | None = None,
    env: RunEnv | None = None,
    cache: ResultCache | None = None,
) -> dict[str, Any]:
    return await Executor(plan, emit, inputs, env, cache).run()
