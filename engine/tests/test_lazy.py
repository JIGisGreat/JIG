"""Lazy inputs: a switch runs only the route it picks
(docs/graph/execution/running.md#lazy-inputs)."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from helpers import OUT, SETTINGS, group, items, link, make_ops, node, sock, workflow

from jig import Input, Items, Node, Output, Registry, TypeFrom
from jig import node as node_decorator
from jig.cache import ResultCache
from jig.compiler import compile_workflow
from jig.context import RunEnv
from jig.executor import Executor, NodeError
from jig.node import Property
from jig.nodes import BUILTIN_MODULES

RAN: list[str] = []


@node_decorator("test.mark")
class Mark(Node):
    """Passes its text on, noting that it ran."""

    text = Input(str)
    out = Output(str)

    def run(self, text: str) -> dict:
        RAN.append(text)
        return {"out": text}


@node_decorator("test.fail")
class Fail(Node):
    text = Input(str)
    out = Output(str)

    def run(self, text: str) -> dict:
        raise RuntimeError("this route should not run")


@node_decorator("test.first_given")
class FirstGiven(Node):
    """Pulls its lazy items one at a time, as an Items node's needs() can."""

    data_type = Property(options=[("string", "String")], default="string")
    want = Input(str)
    items = Items(types=TypeFrom("data_type"), lazy=True)
    out = Output(str)

    def needs(self, data_type: str, want: str, items: dict) -> list:
        return [("items", want)] if want in items else []

    def run(self, data_type: str, want: str, items: dict) -> dict:
        return {"out": items.get(want) or "none"}


@node_decorator("test.bad_needs")
class BadNeeds(Node):
    a = Input(str, lazy=True)
    out = Output(str)

    def needs(self, a) -> list:
        raise ValueError("can't decide")

    def run(self, a) -> dict:
        return {"out": a}


@node_decorator("test.odd_needs")
class OddNeeds(Node):
    """Returns whatever the test sets from needs(), as a mistaken node might."""

    a = Input(str, lazy=True)
    out = Output(str)
    RETURNS: Any = None

    def needs(self, a) -> Any:
        return OddNeeds.RETURNS

    def run(self, a) -> dict:
        return {"out": a}


REG = Registry()
for m in BUILTIN_MODULES:
    REG.register_module(m)
for c in (Mark, Fail, FirstGiven, BadNeeds, OddNeeds):
    REG.register(c)


@pytest.fixture(autouse=True)
def _clear():
    RAN.clear()


def mark(id: str, text: str | None = None) -> dict:
    return node(id, "test.mark", values={"text": text or id})


def switch(id: str, on: bool) -> dict:
    return node(id, "logic.switch", properties={"data_type": "string"}, values={"switch": on})


def compile_(nodes, links, groups=None, **kw):
    root = group([*nodes, OUT], links, outputs=[sock("r", "string")])
    plan = compile_workflow(workflow({"root": root, **(groups or {})}), REG, **kw)
    assert plan.ok, plan.issues
    return plan


def run(plan, cache=None, env=None):
    events: list[dict] = []
    mode = "reuse" if cache is not None else "off"
    out = asyncio.run(Executor(plan, events.append, None, env, cache, mode).run())
    return out, events


def skipped(events) -> list[str]:
    """Every node the run skipped, from each `nodes_skipped` it sent as it found them."""
    return sorted(p for e in events if e["type"] == "nodes_skipped" for p in e["nodes"])


def two_routes(on: bool, **kw):
    return compile_(
        [mark("f"), mark("t"), switch("s", on)],
        [
            link("f", "out", "s", "false"),
            link("t", "out", "s", "true"),
            link("s", "output", "out", "r"),
        ],
        **kw,
    )


@pytest.mark.parametrize(("on", "taken", "other"), [(True, "t", "f"), (False, "f", "t")])
def test_a_switch_runs_only_the_route_it_picks(on, taken, other):
    out, events = run(two_routes(on))
    assert out == {"r": taken} and [taken] == RAN
    assert skipped(events) == [other]
    started = [e["node"] for e in events if e["type"] == "node_started"]
    assert other not in started
    # The run says which it skipped before it gives its result.
    kinds = [e["type"] for e in events]
    assert kinds.index("nodes_skipped") < kinds.index("result")


def test_a_route_not_taken_neither_fails_nor_has_side_effects(tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    env = RunEnv(files=tmp_path / "files", settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops)
    setter = node("set", "system.set_variable", values={"name": "JIG_LAZY", "value": "x"})
    plan = compile_(
        [
            setter,
            node("x", "test.fail", values={"text": "a"}),
            switch("s", False),
            switch("s2", True),
        ],
        [
            link("set", "name", "s", "true"),
            link("x", "out", "s2", "false"),
            link("s2", "output", "s", "false"),
            link("s", "output", "out", "r"),
        ],
    )
    # Switch's False is empty and Set Environment Variable is linked into True: off, it's
    # left alone. The second switch's False would fail if it ran.
    assert run(plan, env=env)[0] == {"r": ""}
    assert ops.get_variable("JIG_LAZY") is None


def test_index_and_menu_switches_run_only_the_item_they_pick():
    marks = [mark("a"), mark("b"), mark("c")]
    idx = node(
        "s",
        "logic.index_switch",
        properties={"data_type": "string"},
        items=items(("i0", "0", "string"), ("i1", "1", "string"), ("i2", "2", "string")),
        values={"index": 1},
    )
    links = [link(m["id"], "out", "s", f"i{n}") for n, m in enumerate(marks)]
    links.append(link("s", "output", "out", "r"))
    out, events = run(compile_([*marks, idx], links))
    assert out == {"r": "b"} and RAN == ["b"] and skipped(events) == ["a", "c"]

    # An index with no item pulls nothing and gives the type's default.
    RAN.clear()
    out, _ = run(compile_([*marks, {**idx, "values": {"index": 7}}], links))
    assert out == {"r": ""} and RAN == []

    RAN.clear()
    menu = node(
        "s",
        "logic.menu_switch",
        properties={"data_type": "string"},
        items=items(("i0", "Clean", "string"), ("i1", "Shop", "string"), ("i2", "Walk", "string")),
        values={"menu": "Walk"},
    )
    out, _ = run(compile_([*marks, menu], links))
    assert out == {"r": "c"} and RAN == ["c"]


def test_chained_switches_are_elif():
    """if s1: a / elif s2: b / else: c."""

    def chain(s1: bool, s2: bool):
        return compile_(
            [mark("a"), mark("b"), mark("c"), switch("s1", s1), switch("s2", s2)],
            [
                link("a", "out", "s1", "true"),
                link("s2", "output", "s1", "false"),
                link("b", "out", "s2", "true"),
                link("c", "out", "s2", "false"),
                link("s1", "output", "out", "r"),
            ],
        )

    out, events = run(chain(True, False))
    assert out == {"r": "a"} and RAN == ["a"] and skipped(events) == ["b", "c", "s2"]
    RAN.clear()
    assert run(chain(False, False))[0] == {"r": "c"} and RAN == ["c"]


def test_a_node_both_routes_use_runs_once_and_one_the_output_uses_runs_anyway():
    plan = compile_(
        [
            mark("shared"),
            node("jf", "text.join", values={"b": "-f"}),
            node("jt", "text.join", values={"b": "-t"}),
            switch("s", True),
            node("both", "text.join"),
        ],
        [
            link("shared", "out", "jf", "a"),
            link("shared", "out", "jt", "a"),
            link("jf", "string", "s", "false"),
            link("jt", "string", "s", "true"),
            link("s", "output", "both", "a"),
            link("jf", "string", "both", "b"),  # jf is also needed outside the switch
            link("both", "string", "out", "r"),
        ],
    )
    out, events = run(plan)
    assert out == {"r": "shared-tshared-f"} and RAN == ["shared"]
    assert skipped(events) == []


def test_routes_inside_groups_and_routes_that_are_groups():
    route = group(
        [node("in", "core.group_input"), mark("inner"), OUT],
        [link("inner", "out", "out", "r")],
        outputs=[sock("r", "string")],
    )
    choice = group(
        [
            node("in", "core.group_input"),
            mark("f"),
            node("g", "core.group", group="route"),
            switch("s", False),
            OUT,
        ],
        [
            link("f", "out", "s", "false"),
            link("g", "r", "s", "true"),
            link("s", "output", "out", "r"),
        ],
        outputs=[sock("r", "string")],
    )
    plan = compile_(
        [node("c", "core.group", group="choice")],
        [link("c", "r", "out", "r")],
        {"choice": choice, "route": route},
    )
    out, events = run(plan)
    assert out == {"r": "f"} and RAN == ["f"] and skipped(events) == ["c/g/inner"]


def test_a_lazy_input_not_pulled_reaches_run_as_none():
    first = node(
        "n",
        "test.first_given",
        items=items(("i0", "x", "string"), ("i1", "y", "string")),
        values={"want": "y"},
    )
    links = [
        link("a", "out", "n", "i0"),
        link("b", "out", "n", "i1"),
        link("n", "out", "out", "r"),
    ]
    assert run(compile_([mark("a"), mark("b"), first], links))[0] == {"r": "b"}
    assert RAN == ["b"]
    RAN.clear()
    nothing = {**first, "values": {"want": "z"}}
    assert run(compile_([mark("a"), mark("b"), nothing], links))[0] == {"r": "none"}
    assert RAN == []


def test_an_error_in_needs_names_the_node():
    plan = compile_(
        [mark("a"), node("n", "test.bad_needs")],
        [link("a", "out", "n", "a"), link("n", "out", "out", "r")],
    )
    with pytest.raises(NodeError) as e:
        run(plan)
    assert e.value.path == "n" and "can't decide" in e.value.message and RAN == []


@pytest.mark.parametrize(
    ("returns", "says"),
    [
        (None, "returned None, not a list"),
        ("a", "returned 'a', not a list"),
        (["b"], "asked for 'b', not a lazy input"),
        ([("items", "x")], "asked for ('items', 'x')"),
        ([{"a": 1}], "asked for {'a': 1}"),
    ],
)
def test_needs_returns_a_list_of_its_lazy_inputs(returns, says):
    """Anything else is an error, not a run that quietly gives the node None."""
    OddNeeds.RETURNS = returns
    plan = compile_(
        [mark("a"), node("n", "test.odd_needs")],
        [link("a", "out", "n", "a"), link("n", "out", "out", "r")],
    )
    with pytest.raises(NodeError) as e:
        run(plan)
    assert e.value.path == "n" and says in e.value.message and RAN == []
    OddNeeds.RETURNS = ("a",)  # a tuple is a list too
    assert run(plan)[0] == {"r": "a"}


def test_a_switch_in_a_behaviour_runs_only_its_route():
    root = group(
        [
            node("in", "agent.input"),
            mark("f"),
            mark("t"),
            switch("s", True),
            node("aout", "agent.output"),
        ],
        [
            link("f", "out", "s", "false"),
            link("t", "out", "s", "true"),
            link("s", "output", "aout", "agent_reply"),
        ],
    )
    plan = compile_workflow(workflow({"root": {**root, "usage": "behaviour"}}), REG)
    assert plan.ok, plan.issues
    out, events = run(plan)
    assert out["agent_reply"] == "t" and RAN == ["t"] and skipped(events) == ["f"]


def test_lazy_is_shown_in_the_descriptor_and_not_with_multi():
    d = next(n for n in REG.descriptor()["nodes"] if n["id"] == "logic.switch")
    assert {i["id"]: i.get("lazy", False) for i in d["inputs"]} == {
        "switch": False,
        "false": True,
        "true": True,
    }
    d = next(n for n in REG.descriptor()["nodes"] if n["id"] == "logic.index_switch")
    assert d["items"][0]["lazy"] is True
    with pytest.raises(ValueError, match="lazy"):
        Input(str, lazy=True, multi=True)


def test_switch_is_found_under_if_and_else():
    d = next(n for n in REG.descriptor()["nodes"] if n["id"] == "logic.switch")
    assert {"if", "else", "branch"} <= set(d["search"])


def test_the_cache_keeps_routes_apart():
    cache = ResultCache()
    assert run(two_routes(True), cache)[0] == {"r": "t"}
    assert run(two_routes(False), cache)[0] == {"r": "f"}
    assert run(two_routes(True), cache)[0] == {"r": "t"}
    assert RAN == ["t", "f"]  # the third reused t's


def test_a_long_chain_of_switches_needs_no_recursion():
    n = 2000
    nodes = [mark("m0")]
    links = []
    for k in range(1, n + 1):
        nodes += [switch(f"s{k}", False), mark(f"m{k}")]
        links += [
            link(f"s{k - 1}" if k > 1 else "m0", "output" if k > 1 else "out", f"s{k}", "false")
        ]
        links += [link(f"m{k}", "out", f"s{k}", "true")]
    links.append(link(f"s{n}", "output", "out", "r"))
    out, events = run(compile_(nodes, links))
    assert out == {"r": "m0"} and RAN == ["m0"] and len(skipped(events)) == n
    # Every switch decides in the first round, and what they left out comes in one event.
    assert [e["type"] for e in events].count("nodes_skipped") == 1
