"""The State zone, compiled and run: one pass a run, with Skip, and never inside another zone
(docs/graph/zones/kinds.md#state). Its state is each item's starting value until F31b keeps it."""

import asyncio

import pytest
from helpers import OUT, group, link, node, sock
from test_compiler import errors
from test_evaluation import compile_, registry, run
from test_zones import for_each, repeat, root

from jig import Input, Node, Output
from jig import node as node_decorator
from jig.executor import Executor, NodeError

CALLS: list[float] = []


@node_decorator("test.sim_tally")
class Tally(Node):
    x = Input(float)
    y = Output(float)

    def run(self, x):
        CALLS.append(x)
        return {"y": x}


@node_decorator("test.sim_fail")
class Fail(Node):
    x = Input(float)
    y = Output(float)

    def run(self, x):
        raise RuntimeError("no")


REG = registry(Tally, Fail)


def state_zone(i: str = "si", o: str = "so", skip=None, **kw) -> list[dict]:
    """A State zone's pair with one state item, `s` (Float)."""
    state = [{"id": "s", "name": "Value", "type": "float"}]
    values = {} if skip is None else {"skip": skip}
    return [
        node(i, "logic.state_input", pair=o, **kw),
        node(o, "logic.state_output", items={"state": state}, values=values),
    ]


def counting(start=1.0, skip=None, body=(), links=()):
    """A State zone adding 1 to `s`, through a Tally, and giving it."""
    pair = state_zone(skip=skip)
    pair[0]["values"] = {"s": start}
    nodes = [*pair, node("t", "test.sim_tally"), node("add", "math.math", values={"b": 1.0}), *body]
    return root(
        nodes,
        [
            link("si", "s", "t", "x"),
            link("t", "y", "add", "a"),
            link("add", "result", "so", "s"),
            *links,
        ],
        out="so",
    )


def go(groups):
    plan = compile_(groups, REG)
    assert plan.ok, plan.issues
    CALLS.clear()
    return run(plan)


def test_the_body_runs_once_from_the_starting_values():
    groups = counting()
    outputs, events = go(groups)
    assert outputs == {"x": 2.0} and CALLS == [1.0]
    # One pass, the zone's own: no pass is named, and the body's events are sent as any are.
    assert not [e for e in events if e["type"] == "zone_pass"]
    body = [e for e in events if e.get("node") in ("t", "add")]
    assert body and not any("pass" in e for e in body)
    # Every run starts from the starting values until a run's state is kept (F31b).
    assert go(groups)[0] == {"x": 2.0}


def test_skip_passes_the_state_through_without_running_the_body():
    outputs, events = go(counting(start=4.0, skip=True))
    assert outputs == {"x": 4.0} and CALLS == []
    skipped = [n for e in events if e["type"] == "nodes_skipped" for n in e["nodes"]]
    assert sorted(skipped) == ["add", "t"]


@pytest.mark.parametrize(("start", "ran", "gives"), [(1.0, [1.0], 2.0), (9.0, [], 9.0)])
def test_skip_from_the_body_runs_first_and_the_rest_only_if_it_s_off(start, ran, gives):
    groups = counting(
        start=start,
        body=[node("big", "logic.compare", values={"b": 5.0})],
        links=[link("si", "s", "big", "a"), link("big", "result", "so", "skip")],
    )
    outputs, _ = go(groups)
    assert ran == CALLS and outputs == {"x": gives}


def test_a_failed_body_fails_the_zone_naming_no_pass():
    groups = counting(body=[node("f", "test.sim_fail")], links=[link("si", "s", "f", "x")])
    groups["root"]["links"] = [lk for lk in groups["root"]["links"] if lk["to"] != ["add", "b"]] + [
        link("f", "y", "add", "b")
    ]
    plan = compile_(groups, REG)
    assert plan.ok, plan.issues
    with pytest.raises(NodeError) as e:
        asyncio.run(Executor(plan, lambda _: None).run())
    assert e.value.path == "f" and e.value.message == "RuntimeError: no"


def test_a_muted_state_zone_gives_the_starting_values():
    pair = state_zone(mute=True)
    pair[0]["values"] = {"s": 3.0}
    links = [link("si", "s", "m", "a"), link("m", "result", "so", "s")]
    groups = root([*pair, node("m", "math.math")], links, out="so")
    outputs, _ = go(groups)
    assert outputs == {"x": 3.0}


def inside(outer: list[dict], i: str, o: str, out: str):
    """A State zone in `outer`'s body, its state from the outer Input."""
    first = "s" if i != "fi" else "element"
    return root(
        [*outer, *state_zone(), node("m", "math.math")],
        [
            link(i, first, "si", "s"),
            link("si", "s", "m", "a"),
            link("m", "result", "so", "s"),
            link("so", "s", o, "s" if o != "fo" else "r"),
        ],
        out=out,
        output="s" if o != "fo" else "r",
        t="float" if o != "fo" else "json",
    )


SAID = "a State zone can't be in another zone: each pass would save over the last"


@pytest.mark.parametrize(
    "groups",
    [
        inside(repeat(), "ri", "ro", "ro"),
        inside(for_each(), "fi", "fo", "fo"),
        inside(state_zone("oi", "oo"), "oi", "oo", "oo"),
    ],
    ids=["repeat", "for each", "state"],
)
def test_a_state_zone_in_another_zone_is_refused(groups):
    plan = compile_(groups, REG)
    assert SAID in errors(plan)
    issue = next(i for i in plan.issues if i.message == SAID)
    assert issue.node == "so"


def test_a_state_zone_in_a_group_in_a_body_is_refused_and_a_loop_in_one_is_fine():
    sim = state_zone("zi", "zo")
    inner = group(
        [node("in", "core.group_input"), *sim, node("m", "math.math"), OUT],
        [
            link("in", "a", "zi", "s"),
            link("zi", "s", "m", "a"),
            link("m", "result", "zo", "s"),
            link("zo", "s", "out", "y"),
        ],
        inputs=[sock("a", "float")],
        outputs=[sock("y", "float")],
    )
    groups = {
        **root(
            [*repeat(), node("g", "core.group", group="inner")],
            [link("ri", "s", "g", "a"), link("g", "y", "ro", "s")],
        ),
        "inner": inner,
    }
    plan = compile_(groups, REG)
    assert SAID in errors(plan)
    # A Repeat zone in a State zone's body runs its passes in the one pass.
    groups = root(
        [*state_zone(), *repeat(values={"iterations": 3}), node("m", "math.math")],
        [
            link("si", "s", "ri", "s"),
            link("ri", "s", "m", "a"),
            link("ri", "iteration", "m", "b"),
            link("m", "result", "ro", "s"),
            link("ro", "s", "so", "s"),
        ],
        out="so",
    )
    groups["root"]["nodes"][0]["values"] = {"s": 1.0}
    assert go(groups)[0] == {"x": 4.0}  # 1 + 0 + 1 + 2
