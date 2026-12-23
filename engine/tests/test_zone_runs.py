"""Zones run: the Repeat zone's passes (docs/graph/zones/how-zones-run.md#running-a-zone)."""

import asyncio
import time

import pytest
from helpers import OUT, group, link, node, sock, workflow
from test_evaluation import compile_, registry, run
from test_zones import for_each, repeat, root

from jig import Input, Node, Output
from jig import node as node_decorator
from jig.cache import ResultCache
from jig.executor import Executor, NodeError

CALLS: list[float] = []


@node_decorator("test.tally")
class Tally(Node):
    x = Input(float)
    y = Output(float)

    def run(self, x):
        CALLS.append(x)
        return {"y": x}


@node_decorator("test.fail_at_two")
class FailAtTwo(Node):
    x = Input(float)
    y = Output(float)

    def run(self, x):
        if x == 2:
            raise RuntimeError("two")
        return {"y": x}


@node_decorator("test.nap")
class Nap(Node):
    x = Input(float)
    y = Output(float)

    async def run(self, x):
        await asyncio.sleep(10)
        return {"y": x}


REG = registry(Tally, FailAtTwo, Nap)


def adding(start=0.0, iterations=5, step=None, body=(), links=()):
    """A Repeat zone adding Iteration (or `step`'s value) to `s` each pass."""
    add = node("add", "math.math", values={"operation": "add"})
    src, out = step or ("ri", "iteration")
    given = [link("ri", "s", "add", "a"), link(src, out, "add", "b")]
    return root(
        [
            *repeat(values={"iterations": iterations, "s": start}),
            add,
            *body,
        ],
        [*given, link("add", "result", "ro", "s"), *links],
    )


def go(groups, cache=None):
    plan = compile_(groups, REG)
    assert plan.ok, plan.issues
    return run(plan, cache)


def test_each_pass_starts_from_what_the_one_before_gave():
    outputs, events = go(adding(start=1.0))
    assert outputs == {"x": 11.0}  # 1 + 0 + 1 + 2 + 3 + 4
    passes = [e for e in events if e["type"] == "zone_pass"]
    assert [(e["node"], e["pass"], e["passes"]) for e in passes] == [("ro", n, 5) for n in range(5)]


@pytest.mark.parametrize("iterations", [0, -3])
def test_no_pass_gives_the_starting_values(iterations):
    outputs, events = go(adding(start=7.0, iterations=iterations))
    assert outputs == {"x": 7.0}
    assert not any(e["type"] == "zone_pass" for e in events)


def test_continue_off_ends_the_loop_after_that_pass():
    groups = adding(
        iterations=100,
        step=("three", "value"),
        body=[
            node("three", "input.value", values={"value": 3.0}),
            node("more", "logic.compare", values={"operation": "less", "b": 10.0}),
        ],
        links=[link("add", "result", "more", "a"), link("more", "result", "ro", "continue")],
    )
    outputs, events = go(groups)
    assert outputs == {"x": 12.0}  # 3, 6, 9, then 12 turns it off and still counts
    assert sum(e["type"] == "zone_pass" for e in events) == 4


def test_what_the_body_takes_from_outside_runs_once():
    CALLS.clear()
    groups = adding(
        step=("t", "y"),
        body=[node("v", "input.value", values={"value": 2.0}), node("t", "test.tally")],
        links=[link("v", "value", "t", "x")],
    )
    assert go(groups)[0] == {"x": 10.0}
    assert CALLS == [2.0]


def test_a_pass_reuses_cached_results_and_a_change_reruns_only_what_it_reaches():
    CALLS.clear()
    cache = ResultCache()
    groups = adding(
        step=("t", "y"),
        body=[node("t", "test.tally")],
        links=[link("ri", "iteration", "t", "x")],
    )
    assert go(groups, cache)[0] == {"x": 10.0}
    assert CALLS == [0.0, 1.0, 2.0, 3.0, 4.0]
    outputs, events = go(groups, cache)
    assert outputs == {"x": 10.0} and len(CALLS) == 5
    body = [e for e in events if e["type"] == "node_finished" and e["node"] != "ro"]
    assert body and all(e.get("cached") for e in body)  # the zone isn't cached: its passes are
    # One more pass: only its Iteration is new to the cache.
    groups["root"]["nodes"][0]["values"]["iterations"] = 6
    assert go(groups, cache)[0] == {"x": 15.0}
    assert CALLS[5:] == [5.0]


def test_a_body_sends_its_events_for_the_inspected_pass():
    def events_for(inspect=None):
        groups = adding(iterations=4)
        if inspect is not None:
            groups["root"]["nodes"][1]["ui"] = {"inspect": inspect}
        events = go(groups)[1]
        return {(e["type"], e["pass"]) for e in events if e.get("node") == "add"}

    assert events_for() == {("node_started", 0), ("node_finished", 0)}
    assert events_for(2) == {("node_started", 2), ("node_finished", 2)}
    assert events_for(9) == {("node_started", 3), ("node_finished", 3)}  # past the last: the last


def test_a_failed_pass_fails_the_zone_and_says_which():
    groups = adding(
        step=("f", "y"),
        body=[node("f", "test.fail_at_two")],
        links=[link("ri", "iteration", "f", "x")],
    )
    plan = compile_(groups, REG)
    events, records = [], []
    with pytest.raises(NodeError) as e:
        asyncio.run(Executor(plan, events.append, record=records.append).run())
    assert e.value.path == "f" and e.value.message == "RuntimeError: two, in pass 2"
    # The failed pass's events are sent, as the inspected pass's are.
    assert {e["pass"] for e in events if e.get("node") == "f"} == {0, 2}
    lines = [r for r in records if r["node"] == "ro"]
    assert [r["pass"] for r in lines] == [0, 1, 2] and lines[-1]["error"] == "RuntimeError: two"
    assert {r["pass"] for r in records if r["node"] == "f"} == {0, 2}


def test_a_zone_s_own_error_is_recorded(monkeypatch):
    # A For Each's List no longer fails (any value is a list, E102); a zone's own error, as a
    # State zone's state that can't be read, is recorded on the zone as any node's is.
    async def fails(ex, node):
        raise NodeError(node.path, "The state couldn't be read: {error}", error="gone")

    monkeypatch.setattr("jig.zone_runner._for_each", fails)
    pair = for_each()
    plan = compile_(root([*pair], [], out="fo", output="r", t="any"), REG)
    records = []
    with pytest.raises(NodeError) as e:
        asyncio.run(Executor(plan, lambda _: None, record=records.append).run())
    assert e.value.path == "fo" and e.value.message == "The state couldn't be read: gone"
    assert e.value.said() == {
        "id": "The state couldn't be read: {error}",
        "values": {"error": "gone"},
    }
    assert [(r["node"], r.get("error")) for r in records] == [
        ("fo", "The state couldn't be read: gone")
    ]


def test_stopping_a_run_stops_a_zone_between_passes_and_within_one():
    async def stopped(groups, after):
        plan = compile_(groups, REG)
        task = asyncio.create_task(Executor(plan, lambda e: None).run())
        await asyncio.sleep(after)
        task.cancel()
        started = time.perf_counter()
        with pytest.raises(asyncio.CancelledError):
            await task
        return time.perf_counter() - started

    many = adding(iterations=10**9)  # quick passes, never ending
    assert asyncio.run(stopped(many, 0.05)) < 0.5
    napping = adding(
        step=("n", "y"), body=[node("n", "test.nap")], links=[link("ri", "s", "n", "x")]
    )
    assert asyncio.run(stopped(napping, 0.05)) < 0.5


def test_a_zone_inside_another_runs_in_each_of_its_passes():
    groups = root(
        [
            *repeat(values={"iterations": 3, "s": 0.0}),
            *repeat("ii", "io", values={"iterations": 4}),
            node("ten", "input.value", values={"value": 10.0}),
            node("add", "math.math", values={"operation": "add"}),
        ],
        [
            link("ri", "s", "ii", "s"),  # each outer pass starts the inner zone from its value
            link("ii", "s", "add", "a"),
            link("ten", "value", "add", "b"),
            link("add", "result", "io", "s"),
            link("io", "s", "ro", "s"),
        ],
    )
    assert go(groups)[0] == {"x": 120.0}  # 3 × 4 passes of adding 10


def test_a_failed_pass_in_a_zone_inside_another_names_the_outer_pass_first():
    groups = root(
        [
            *repeat(values={"iterations": 2}),
            *repeat("ii", "io", values={"iterations": 3}),
            node("f", "test.fail_at_two"),
        ],
        [
            link("ri", "s", "ii", "s"),
            link("ii", "iteration", "f", "x"),
            link("f", "y", "io", "s"),
            link("io", "s", "ro", "s"),
        ],
    )
    with pytest.raises(NodeError) as e:
        go(groups)
    assert e.value.message == "RuntimeError: two, in pass 0, in pass 2"
    # The editor adds the passes to the message, translated.
    assert e.value.said() == {"id": "RuntimeError: two", "values": {}, "passes": [0, 2]}


def test_a_zone_in_a_group_runs_in_each_instance():
    inner = group(
        [node("in", "core.group_input"), *repeat("zi", "zo", values={"iterations": 3}), OUT],
        [
            link("in", "a", "zi", "s"),
            link("zi", "s", "m", "a"),
            link("zi", "s", "m", "b"),
            link("m", "result", "zo", "s"),
            link("zo", "s", "out", "y"),
        ],
        inputs=[sock("a", "float")],
        outputs=[sock("y", "float")],
    )
    inner["nodes"].append(node("m", "math.math", values={"operation": "add"}))
    groups = {
        "root": group(
            [
                node("v", "input.value", values={"value": 1.0}),
                node("g1", "core.group", group="inner"),
                node("g2", "core.group", group="inner"),
                OUT,
            ],
            [
                link("v", "value", "g1", "a"),
                link("g1", "y", "g2", "a"),
                link("g2", "y", "out", "x"),
            ],
            outputs=[sock("x", "float")],
        ),
        "inner": inner,
    }
    assert go(groups)[0] == {"x": 64.0}  # doubled 3 times, twice


def test_many_passes_run_quickly():
    started = time.perf_counter()
    outputs, events = go(adding(iterations=10_000))
    assert outputs == {"x": sum(range(10_000))}
    assert time.perf_counter() - started < 5
    assert sum(e["type"] == "node_started" for e in events) == 2  # the zone, and pass 0's add


def test_a_run_with_a_zone_through_the_queue(tmp_path):
    from fastapi.testclient import TestClient

    from jig.app import create_app
    from jig.paths import Paths

    app = create_app(static_dir=tmp_path / "none", paths=Paths.under(tmp_path))
    with TestClient(app) as client:  # one event loop for the run, as the engine has
        res = client.post("/api/run", json={"workflow": workflow(adding()).dump()}).json()
        assert res["ok"], res
        with client.websocket_connect(f"/api/runs/{res['run']}") as ws:
            events = []
            while not events or events[-1]["type"] != "done":
                events.append(ws.receive_json())
    assert events[-1]["status"] == "succeeded"
    assert next(e for e in events if e["type"] == "result")["outputs"] == {"x": 10.0}
    assert sum(e["type"] == "zone_pass" for e in events) == 5
