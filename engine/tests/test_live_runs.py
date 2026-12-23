"""Live runs (docs/graph/execution/caching-and-live-runs.md#live-runs): they reuse a slow or
side-effect node's cached result or stop there, the newest of an area's replacing the rest, and
leave no records."""

import asyncio
import threading
from types import SimpleNamespace

from fastapi.testclient import TestClient
from helpers import OUT, group, link, node, sock, workflow
from test_queue import GATES, Gate
from test_zones import for_each, repeat, root

from jig import Input, Node, Output, Registry, stopping
from jig import node as node_decorator
from jig.app import create_app
from jig.cache import ResultCache
from jig.compiler import compile_workflow
from jig.geometry.model import Geometry
from jig.log import EngineLog
from jig.nodes import BUILTIN_MODULES
from jig.nodes.geometry.common import kept
from jig.paths import Paths
from jig.runs import RunManager, outcome
from jig.seeds import TYPE

CALLS: list[str] = []
# Threaded work's steps, as (name, step), and the gate each step waits at.
STEPS: list[tuple[str, int]] = []
STEP_GATE = threading.Event()


@node_decorator("test.slow_double", slow=True)
class SlowDouble(Node):
    """Stands for a model: slow, and cached."""

    x = Input(float)
    value = Output(float)

    def run(self, x):
        CALLS.append("slow")
        return {"value": x * 2}


@node_decorator("test.write", side_effects="Writes nothing, but says it does")
class Write(Node):
    x = Input(float)
    value = Output(float)

    def run(self, x):
        CALLS.append("write")
        return {"value": x}


@node_decorator("test.threaded_steps")
class ThreadedSteps(Node):
    """Stands for a boolean or a realize: work in a thread, in steps it may stop between."""

    name = Input(str)
    value = Output(float)

    async def run(self, name):
        def work() -> float:
            for i in range(3):
                STEPS.append((name, i))
                assert STEP_GATE.wait(5)
                stopping.check()
            return 1.0

        return {"value": await stopping.threaded(work)}


def registry() -> Registry:
    reg = Registry()
    for m in BUILTIN_MODULES:
        reg.register_module(m)
    for cls in (SlowDouble, Write, Gate, ThreadedSteps):
        reg.register(cls)
    return reg


def two_branches(kind: str):
    """`kind` on one branch into the Group Output, Math on the other."""
    wf = workflow(
        {
            "root": group(
                [
                    node("s", kind, values={"x": 2.0}),
                    node("m", "math.math", values={"a": 1.0, "b": 2.0}),
                    OUT,
                ],
                [link("s", "value", "out", "a"), link("m", "result", "out", "b")],
                outputs=[sock("a", "float"), sock("b", "float")],
            )
        }
    )
    plan = compile_workflow(wf, registry())
    assert plan.ok, plan.issues
    return plan


def gated(name: str):
    wf = workflow(
        {
            "root": group(
                [node("g", "test.gate", values={"name": name}), OUT],
                [link("g", "value", "out", "r")],
                outputs=[sock("r", "float")],
            )
        }
    )
    return compile_workflow(wf, registry())


def test_a_live_run_holds_a_slow_node_until_a_run_caches_it():
    async def go():
        CALLS.clear()
        log = EngineLog()
        runs = RunManager(cache=ResultCache(), log=log)
        live = runs.submit(two_branches("test.slow_double"), cache_mode="reuse", live="w:area")
        assert live.light and not live.slow
        await runs.idle()
        assert live.status == "held" and CALLS == []
        held = [e["node"] for e in live.events if e["type"] == "node_held"]
        finished = [e["node"] for e in live.events if e["type"] == "node_finished"]
        assert held == ["s"] and finished == ["m"]  # the other branch ran
        # Run by hand, its result is cached, and the next live run reuses it.
        runs.submit(two_branches("test.slow_double"), cache_mode="reuse")
        await runs.idle()
        again = runs.submit(two_branches("test.slow_double"), cache_mode="reuse", live="w:area")
        await runs.idle()
        assert again.status == "succeeded" and again.outputs == {"a": 4.0, "b": 3.0}
        assert CALLS == ["slow"]
        assert any(e["type"] == "node_finished" and e.get("cached") for e in again.events)
        # Neither live run is in the queue's list or the activity records, and the log has
        # only the one line the finished one left (the held one says nothing).
        assert [s["id"] for s in runs.summaries()] == [r.id for r in runs.runs.values()]
        assert live.id not in runs.runs and runs.get(live.id) is live
        assert not [e for e in log.entries if e.get("run") == live.id]
        await asyncio.sleep(outcome.QUIET * 2)
        assert len([e for e in log.entries if e.get("run") == again.id]) == 1
        assert not [e for e in log.entries if e.get("type") == "run"]

    asyncio.run(go())


def test_a_live_run_never_starts_a_side_effect_node():
    async def go():
        CALLS.clear()
        runs = RunManager(cache=ResultCache())
        live = runs.submit(two_branches("test.write"), cache_mode="reuse", live="w:area")
        await runs.idle()
        assert live.status == "held" and CALLS == []

    asyncio.run(go())


def test_a_live_run_holds_play_sound_and_notify():
    """They change nothing outside the run, so agents needn't ask, but an edit with Live on
    mustn't play a sound or add a notification."""

    async def go():
        wf = workflow(
            {
                "root": group(
                    [node("p", "system.play_sound"), node("n", "system.notify"), OUT],
                    [link("p", "sound", "out", "a"), link("n", "id", "out", "b")],
                    outputs=[sock("a", "string"), sock("b", "string")],
                )
            }
        )
        plan = compile_workflow(wf, registry())
        assert plan.ok, plan.issues
        runs = RunManager(cache=ResultCache())
        live = runs.submit(plan, cache_mode="reuse", live="w:area")
        await runs.idle()
        assert live.status == "held"
        held = {e["node"] for e in live.events if e["type"] == "node_held"}
        assert held == {"p", "n"}
        assert not [e for e in live.events if e["type"] == "node_started"]
        # Held without side effects, so agents still use them without asking.
        specs = registry().nodes
        assert not specs["system.play_sound"].side_effects
        assert not specs["system.notify"].side_effects

    asyncio.run(go())


def test_a_zone_waits_on_a_node_held_in_its_body():
    def zoned(kind: str, zone: str):
        if zone == "repeat":
            nodes = [*repeat(values={"iterations": 2, "s": 1.0}), node("w", kind)]
            links = [link("ri", "s", "w", "x"), link("w", "value", "ro", "s")]
            return root(nodes, links)
        nodes = [*for_each(), node("w", kind)]
        nodes[0]["values"] = {"list": [1.0, 2.0]}
        links = [link("fi", "element", "w", "x"), link("w", "value", "fo", "r")]
        return root(nodes, links, out="fo", output="r", t="any")

    async def go(kind: str, zone: str):
        CALLS.clear()
        plan = compile_workflow(workflow(zoned(kind, zone)), registry())
        assert plan.ok, plan.issues
        runs = RunManager(cache=ResultCache())
        live = runs.submit(plan, cache_mode="reuse", live="w:area")
        await runs.idle()
        assert live.status == "held" and CALLS == []
        held = {e["node"] for e in live.events if e["type"] == "node_held"}
        started = {e["node"] for e in live.events if e["type"] == "node_started"}
        # The zone started is held too, so it isn't left looking as if it's running.
        assert held == {"w", "ro" if zone == "repeat" else "fo"} and started <= held

    for kind in ("test.write", "test.slow_double"):
        for zone in ("repeat", "for_each"):
            asyncio.run(go(kind, zone))


def test_the_newest_live_run_of_an_area_replaces_the_others():
    async def go():
        GATES.update(first=asyncio.Event(), second=asyncio.Event(), other=asyncio.Event())
        runs = RunManager()
        first = runs.submit(gated("first"), live="w:area")
        await asyncio.sleep(0.01)
        assert first.status == "running"
        other = runs.submit(gated("other"), live="w:another")  # another area's waits its turn
        second = runs.submit(gated("second"), live="w:area")
        await asyncio.sleep(0.01)
        assert first.status == "cancelled" and other.status == "running"
        assert second.status == "queued"
        GATES["other"].set()
        GATES["second"].set()
        await runs.idle()
        assert (other.status, second.status) == ("succeeded", "succeeded")

    asyncio.run(go())


def test_a_live_run_from_the_api_moves_no_seeds_and_is_not_listed(tmp_path):
    client = TestClient(create_app(static_dir=tmp_path / "none", paths=Paths.under(tmp_path)))
    wf = workflow(
        {
            "root": group(
                [node("seed", TYPE, values={"seed": 5, "control": "increment"}), OUT],
                [link("seed", "seed", "out", "r")],
                outputs=[sock("r", "int")],
            )
        }
    ).dump()
    res = client.post(
        "/api/run", json={"workflow": wf, "live": "area", "move_seeds": True, "count": 3}
    ).json()
    assert res.get("ok"), res
    assert res["seeds"] == [] and len(res["runs"]) == 1
    with client.websocket_connect(f"/api/runs/{res['run']}") as ws:
        events = []
        while not events or events[-1]["type"] != "done":
            events.append(ws.receive_json())
    assert events[-1]["status"] == "succeeded"
    assert next(e for e in events if e["type"] == "result")["outputs"] == {"r": 5}
    assert client.get("/api/queue").json()["runs"] == []


def test_a_replaced_live_run_stops_its_thread_before_the_next_starts():
    def stepped(name: str):
        wf = workflow(
            {
                "root": group(
                    [node("t", "test.threaded_steps", values={"name": name}), OUT],
                    [link("t", "value", "out", "r")],
                    outputs=[sock("r", "float")],
                )
            }
        )
        return compile_workflow(wf, registry())

    async def go():
        STEPS.clear()
        STEP_GATE.clear()
        runs = RunManager()
        first = runs.submit(stepped("first"), live="w:area")
        while not STEPS:
            await asyncio.sleep(0.01)
        # Typed values, quickly: each replaces the last, and none starts beside the first.
        others = [runs.submit(stepped(f"next{i}"), live="w:area") for i in range(3)]
        await asyncio.sleep(0.05)
        assert first.status == "running"  # until its thread is done with its step
        assert STEPS == [("first", 0)]
        STEP_GATE.set()
        await runs.idle()
        assert first.status == "cancelled" and others[-1].status == "succeeded"
        assert [o.status for o in others[:-1]] == ["cancelled", "cancelled"]
        # The first stopped at its next step; the replaced waiting runs never started.
        assert STEPS == [("first", 0), ("next2", 0), ("next2", 1), ("next2", 2)]

    asyncio.run(go())


def test_a_cancelled_geometry_is_made_but_never_kept():
    making, made = threading.Event(), threading.Event()
    kept_ones: list[Geometry] = []
    ops = SimpleNamespace(
        read_geometry=lambda ref: Geometry(),
        image_file=lambda value, cause=None: value,
        keep_geometry=lambda g: kept_ones.append(g) or {},
    )
    owner = SimpleNamespace(ctx=SimpleNamespace(ops=ops, cause=None))

    def make() -> Geometry:
        making.set()
        assert made.wait(5)
        return Geometry()

    async def go():
        task = asyncio.create_task(kept(owner, make))  # type: ignore[arg-type]
        while not making.is_set():
            await asyncio.sleep(0.01)
        task.cancel()
        await asyncio.sleep(0.05)
        assert not task.done()  # it waits for its thread
        made.set()
        await asyncio.gather(task, return_exceptions=True)
        assert task.cancelled() and kept_ones == []

    asyncio.run(go())
