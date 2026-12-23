"""`needs()` asked again as what it pulled arrives, and First Non-Empty, which pulls one item at a
time until one has something in it (docs/graph/nodes/special-sockets.md#lazy-inputs)."""

from __future__ import annotations

from typing import Any

import pytest
from helpers import OUT, group, items, link, node, sock, workflow
from test_lazy import RAN, REG, compile_, run, skipped

from jig import Node, Output
from jig import node as node_decorator
from jig.compiler import compile_workflow
from jig.nodes.logic.switch import empty


@node_decorator("test.null")
class Null(Node):
    """Gives JSON's null, noting that it ran."""

    out = Output("json")

    def run(self) -> dict:
        RAN.append("null")
        return {"out": None}


REG.register(Null)


@pytest.fixture(autouse=True)
def _clear():
    RAN.clear()


def text(id: str, value: str) -> dict:
    return node(id, "test.mark", values={"text": value})


def first(n: int, data_type: str = "string", **kw: Any) -> dict:
    its = items(*((f"i{k}", str(k), data_type) for k in range(n)))
    return node("f", "logic.first_non_empty", properties={"data_type": data_type}, items=its, **kw)


def chain(*given: str) -> tuple[dict[str, Any], list[dict]]:
    """First Non-Empty over a Mark per text given, its Index as well as its value."""
    marks = [text(f"m{k}", t) for k, t in enumerate(given)]
    links = [link(m["id"], "out", "f", f"i{k}") for k, m in enumerate(marks)]
    links += [link("f", "output", "out", "r"), link("f", "index", "out", "i")]
    root = group(
        [*marks, first(len(given)), OUT],
        links,
        outputs=[sock("r", "string"), sock("i", "int")],
    )
    plan = compile_workflow(workflow({"root": root}), REG)
    assert plan.ok, plan.issues
    return run(plan)


def test_each_item_runs_only_if_those_before_it_gave_nothing():
    out, events = chain("", "  ", "found", "later")
    assert out == {"r": "found", "i": 2}
    assert RAN == ["", "  ", "found"] and skipped(events) == ["m3"]


def test_the_first_item_with_something_in_it_is_the_only_one_run():
    out, events = chain("first", "second")
    assert out == {"r": "first", "i": 0} and RAN == ["first"] and skipped(events) == ["m1"]


def test_every_item_empty_gives_the_type_s_default_and_index_minus_one():
    assert chain("", "")[0] == {"r": "", "i": -1} and RAN == ["", ""]


def test_items_not_linked_are_their_widget_values():
    f = first(3, values={"i0": "", "i1": "typed", "i2": "never"})
    plan = compile_([f], [link("f", "output", "out", "r")])
    assert run(plan)[0] == {"r": "typed"}


def test_a_value_pulled_that_is_none_is_known_from_one_not_pulled():
    """JSON's null from the first item: `self.pulled` says it was pulled, so the next is."""
    root = group(
        [node("n", "test.null"), first(2, "json", values={"i1": {"x": 1}}), OUT],
        [link("n", "out", "f", "i0"), link("f", "output", "out", "r")],
        outputs=[sock("r", "json")],
    )
    plan = compile_workflow(workflow({"root": root}), REG)
    assert plan.ok, plan.issues
    assert run(plan)[0] == {"r": {"x": 1}} and RAN == ["null"]


def test_switches_still_decide_at_once():
    """A needs() that names what it already pulled is decided: Switch runs one route, once."""
    sw = node("s", "logic.switch", properties={"data_type": "string"}, values={"switch": True})
    links = [
        link("a", "out", "s", "false"),
        link("b", "out", "s", "true"),
        link("s", "output", "out", "r"),
    ]
    out, events = run(compile_([text("a", "no"), text("b", "yes"), sw], links))
    assert out == {"r": "yes"} and RAN == ["yes"] and skipped(events) == ["a"]


def test_a_long_chain_of_items_pulls_one_at_a_time():
    out, _ = chain(*([""] * 200), "end")
    assert out == {"r": "end", "i": 200} and len(RAN) == 201


@pytest.mark.parametrize(
    ("value", "is_empty"),
    [("", True), (" \n", True), ("a", False), ([], True), ({}, True), ([0], False), (None, True)],
)
def test_what_counts_as_empty(value, is_empty):
    assert empty(value) is is_empty
