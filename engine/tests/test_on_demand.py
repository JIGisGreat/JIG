"""On-demand outputs worked out as a run goes
(docs/graph/nodes/special-sockets.md#on-demand-outputs): an output only a route a switch didn't take
uses isn't required."""

from __future__ import annotations

import pytest
from helpers import link, node
from test_lazy import RAN, REG, compile_, mark, run, switch

from jig import Input, Node, Output
from jig import node as node_decorator
from jig.cache import ResultCache

ASKED: list[bool] = []


@node_decorator("test.costly")
class Costly(Node):
    """Load File's shape: a cheap output and one it computes only when it's required."""

    text = Input(str)
    cheap = Output(str)
    costly = Output(str, on_demand=True)

    def run(self, text: str) -> dict:
        ASKED.append(want := self.ctx.output_required("costly"))
        return {"cheap": text, **({"costly": text.upper()} if want else {})}


@node_decorator("test.shouts")
class Shouts(Node):
    text = Input(str)
    out = Output(bool)

    def run(self, text: str) -> dict:
        return {"out": text.isupper()}


REG.register(Costly)
REG.register(Shouts)


@pytest.fixture(autouse=True)
def _clear():
    RAN.clear()
    ASKED.clear()


def costly(id: str = "c") -> dict:
    return node(id, "test.costly", values={"text": "x"})


def routes(on: bool, through_mark: bool = False):
    """Costly's cheap output on the switch's True route, its costly one on False, directly or
    through a node of its own."""
    nodes = [costly(), switch("s", on)]
    if through_mark:
        nodes.append(mark("m"))
        to_false = [link("c", "costly", "m", "text"), link("m", "out", "s", "false")]
    else:
        to_false = [link("c", "costly", "s", "false")]
    links = [link("c", "cheap", "s", "true"), *to_false, link("s", "output", "out", "r")]
    return compile_(nodes, links)


@pytest.mark.parametrize("through_mark", [False, True])
def test_an_output_only_a_route_not_taken_uses_is_not_required(through_mark):
    out, _ = run(routes(True, through_mark))
    assert out == {"r": "x"} and ASKED == [False]
    out, _ = run(routes(False, through_mark))
    assert out == {"r": "X"} and ASKED == [False, True]


def test_the_cache_keys_on_what_the_routes_taken_use():
    cache = ResultCache()
    run(routes(True), cache)
    run(routes(True), cache)  # reused: the key is the same as the first run's
    assert ASKED == [False]
    assert run(routes(False), cache)[0] == {"r": "X"} and ASKED == [False, True]


def test_an_output_a_switch_may_still_pull_is_required():
    """Costly runs before the switch has decided, as its condition waits on Costly too: its
    costly output may yet be pulled, so it's computed."""
    nodes = [costly(), switch("s", True), mark("n"), node("e", "test.shouts")]
    links = [
        link("c", "cheap", "e", "text"),
        link("e", "out", "s", "switch"),
        link("c", "costly", "s", "false"),
        link("n", "out", "s", "true"),
        link("s", "output", "out", "r"),
    ]
    out, _ = run(compile_(nodes, links))
    assert out == {"r": "X"} and ASKED == [True]
