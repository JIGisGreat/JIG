"""What a run says about the routes it skipped (docs/graph/execution/running.md#lazy-inputs): the
nodes it names, previews and watched nodes, tools' runs inside it and the queue's counts."""

from __future__ import annotations

import asyncio

import pytest
from helpers import OUT, group, link, node, sock
from test_lazy import RAN, REG, compile_, mark, run, skipped, switch, two_routes

from jig import Node, Output
from jig import node as node_decorator
from jig.log import EngineLog
from jig.runs import RunManager

NESTED: list = []


@node_decorator("test.tool", cache=False)
class Tool(Node):
    """Runs the plan in NESTED inside the run, as an agent runs a tool."""

    out = Output(str)

    async def run(self) -> dict:
        outputs = await self.ctx.run_nested(NESTED[0], {}, "call1")
        return {"out": outputs["r"]}


REG.register(Tool)


@pytest.fixture(autouse=True)
def _clear():
    RAN.clear()
    NESTED.clear()


def test_a_muted_switch_passes_its_first_route_through():
    plan = compile_(
        [mark("f"), mark("t"), {**switch("s", True), "mute": True}],
        [
            link("f", "out", "s", "false"),
            link("t", "out", "s", "true"),
            link("s", "output", "out", "r"),
        ],
    )
    out, events = run(plan)
    assert out == {"r": "f"} and RAN == ["f"] and skipped(events) == []


def test_a_preview_on_a_route_not_taken_gets_no_value():
    plan = compile_(
        [mark("f"), mark("t"), switch("s", True), node("p", "utility.preview")],
        [
            link("f", "out", "s", "false"),
            link("t", "out", "s", "true"),
            link("f", "out", "p", "value"),
            link("s", "output", "out", "r"),
        ],
    )
    _, events = run(plan)
    assert skipped(events) == ["f"] and not [e for e in events if e["type"] == "preview"]


def test_a_tool_s_skipped_nodes_are_named_under_its_caller():
    """A tool runs inside its caller's run, so the nodes it skips are named under the node that
    called it, as its other events are, and the run adds them to its own."""
    NESTED.append(two_routes(True))
    plan = compile_(
        [node("call", "test.tool"), mark("t"), switch("s", False)],
        [
            link("call", "out", "s", "false"),
            link("t", "out", "s", "true"),
            link("s", "output", "out", "r"),
        ],
    )
    out, events = run(plan)
    assert out == {"r": "t"} and RAN == ["t"]
    sent = [e["nodes"] for e in events if e["type"] == "nodes_skipped"]
    assert sent == [["t"], ["call/call1/f"]]  # s decides before the tool runs

    async def go():
        runs = RunManager(log=EngineLog())
        r = runs.submit(plan, workflow={"id": "w", "name": "W"})
        await runs.idle()
        return r

    r = asyncio.run(go())
    assert r.skipped == ["t", "call/call1/f"]
    # The counts are of the run's own nodes: call and s, without t or the tool's.
    summary = r.summary()
    assert summary["total"] == len(plan.order) - 1 == summary["done"] == 2


def test_run_to_here_and_watched_nodes_on_a_route_not_taken():
    # Run to Here on the switch runs only its route.
    out, events = run(two_routes(True, viewer="s"))
    assert RAN == ["t"] and skipped(events) == ["f"]
    shown = next(e for e in events if e["type"] == "node_outputs" and e["node"] == "s")
    assert shown["outputs"] == {"output": "t"}

    # A watched node the run skips sends nothing, and a watched node it runs sends its outputs.
    RAN.clear()
    _, events = run(two_routes(True, watch=("f", "t")))
    sent = {e["node"] for e in events if e["type"] == "node_outputs"}
    assert sent == {"t"}

    # Run to Here on a node of the route not taken runs it: the switch isn't in that run.
    RAN.clear()
    out, _ = run(two_routes(True, viewer="f"))
    assert RAN == ["f"]


def test_a_route_not_taken_is_named_as_soon_as_the_switch_decides():
    """The route not taken, g into f, is named once s picks True, before t starts: the queue
    stops counting it and the editor dims it while the rest of the run goes on."""
    plan = compile_(
        [mark("g"), mark("f"), mark("t"), switch("s", True)],
        [
            link("g", "out", "f", "text"),
            link("f", "out", "s", "false"),
            link("t", "out", "s", "true"),
            link("s", "output", "out", "r"),
        ],
    )
    _, events = run(plan)
    said = [(e["type"], e.get("node") or e.get("nodes")) for e in events]
    assert said.index(("nodes_skipped", ["f", "g"])) < said.index(("node_started", "t"))
    assert skipped(events) == ["f", "g"]


def test_reroutes_and_previews_on_a_route_not_taken_are_named_with_it():
    """What carries a skipped node's value is named with it, through reroutes and out of a group
    only partly skipped (its output as `path:output`), so the editor dims the whole route, its
    Previews and the links out of the group."""
    pair = group(
        [mark("x"), mark("y"), OUT],
        [link("x", "out", "out", "a"), link("y", "out", "out", "b")],
        outputs=[sock("a", "string"), sock("b", "string")],
    )
    plan = compile_(
        [
            node("p", "core.group", group="pair"),
            node("r1", "core.reroute"),
            node("r2", "core.reroute"),
            switch("s", True),
            node("pv", "utility.preview"),
            node("pv2", "utility.preview"),
        ],
        [
            link("p", "a", "r1", "input"),
            link("r1", "output", "r2", "input"),
            link("r2", "output", "s", "false"),
            link("p", "b", "s", "true"),
            link("p", "a", "pv", "value"),
            link("r1", "output", "pv2", "value"),
            link("s", "output", "out", "r"),
        ],
        {"pair": pair},
    )
    out, events = run(plan)
    assert out == {"r": "y"}
    sent = [(e["nodes"], e["through"]) for e in events if e["type"] == "nodes_skipped"]
    assert sent == [(["p/x"], ["p:a", "pv", "pv2", "r1", "r2"])]

    # A tool's are named under the node that called it, as its nodes are.
    NESTED.append(plan)
    caller = compile_([node("call", "test.tool")], [link("call", "out", "out", "r")])
    _, events = run(caller)
    sent = [(e["nodes"], e["through"]) for e in events if e["type"] == "nodes_skipped"]
    carriers = [f"call/call1/{p}" for p in ("p:a", "pv", "pv2", "r1", "r2")]
    assert sent == [(["call/call1/p/x"], carriers)]


def test_a_muted_node_s_output_on_a_route_not_taken_is_named():
    plan = compile_(
        [mark("f"), {**mark("m"), "mute": True}, mark("t"), switch("s", True)],
        [
            link("f", "out", "m", "text"),
            link("m", "out", "s", "false"),
            link("t", "out", "s", "true"),
            link("s", "output", "out", "r"),
        ],
    )
    _, events = run(plan)
    sent = [(e["nodes"], e["through"]) for e in events if e["type"] == "nodes_skipped"]
    assert sent == [(["f"], ["m:out"])]


def test_a_reroute_in_a_zone_s_body_on_a_route_not_taken_is_named():
    results = [{"id": "r", "name": "Result", "type": "any"}]
    plan = compile_(
        [
            node("fi", "logic.for_each_input", pair="fo", values={"list": ["a"]}),
            node("fo", "logic.for_each_output", items={"results": results}),
            mark("f"),
            mark("t"),
            switch("s", True),
            node("r1", "core.reroute"),
        ],
        [
            link("fi", "element", "f", "text"),
            link("fi", "element", "t", "text"),
            link("f", "out", "r1", "input"),
            link("r1", "output", "s", "false"),
            link("t", "out", "s", "true"),
            link("s", "output", "fo", "r"),
            link("fo", "r", "out", "r"),
        ],
    )
    _, events = run(plan)
    sent = [(e["nodes"], e["through"]) for e in events if e["type"] == "nodes_skipped"]
    assert sent == [(["f"], ["r1"])]
