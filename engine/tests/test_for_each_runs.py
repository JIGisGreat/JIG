"""Zones run: the For Each zone's passes (docs/graph/zones/kinds.md#for-each)."""

import asyncio
import time

import pytest
from helpers import link, node
from test_evaluation import compile_, registry, run
from test_zones import root

from jig import Input, Node, Output
from jig import node as node_decorator
from jig.cache import ResultCache
from jig.executor import Executor, NodeError

CALLS: list[float] = []
RUNNING = {"now": 0, "most": 0}


@node_decorator("test.each_tally")
class Tally(Node):
    x = Input(float)
    y = Output(float)

    def run(self, x):
        CALLS.append(x)
        return {"y": x}


@node_decorator("test.slow_by")
class SlowBy(Node):
    """Sleeps x tenths of a second, counting how many run at once."""

    x = Input(float)
    y = Output(float)

    async def run(self, x):
        RUNNING["now"] += 1
        RUNNING["most"] = max(RUNNING["most"], RUNNING["now"])
        try:
            await asyncio.sleep(x / 10)
        finally:
            RUNNING["now"] -= 1
        if x < 0:
            raise RuntimeError("negative")
        return {"y": x}


@node_decorator("test.pictures")
class Pictures(Node):
    """A list of image references, as VAE Decode's Images gives."""

    images = Output("image")

    def run(self):
        return {"images": ["image:aaaa", "image:bbbb"]}


REG = registry(Tally, SlowBy, Pictures)


def each(values, body, links, at_once=1, inspect=None, results=("r",)):
    """A For Each zone over `values`, whose result items `results` are the workflow's result,
    the first as `x`."""
    items = [{"id": r, "name": r, "type": "any"} for r in results]
    output = node("fo", "logic.for_each_output", items={"results": items})
    if inspect is not None:
        output["ui"] = {"inspect": inspect}
    pair = [
        node("fi", "logic.for_each_input", pair="fo", values={"list": values, "at_once": at_once}),
        output,
    ]
    return root([*pair, *body], links, out="fo", output=results[0], t="json")


def adding(values, **kw):
    """Element plus Index, for each item."""
    add = node("add", "math.math", values={"operation": "add"})
    links = [link("fi", "element", "add", "a"), link("fi", "index", "add", "b")]
    return each(values, [add], [*links, link("add", "result", "fo", "r")], **kw)


def slow(values, at_once, **kw):
    s = node("s", "test.slow_by")
    return each(values, [s], [link("fi", "element", "s", "x"), link("s", "y", "fo", "r")],
                at_once=at_once, **kw)  # fmt: skip


def go(groups, cache=None):
    plan = compile_(groups, REG)
    assert plan.ok, plan.issues
    return run(plan, cache)


def test_a_pass_per_item_gathered_in_the_lists_order():
    outputs, events = go(adding([10, 20, 30]))
    assert outputs == {"x": [10.0, 21.0, 32.0]}
    passes = [(e["pass"], e["passes"]) for e in events if e["type"] == "zone_pass"]
    assert passes == [(0, 3), (1, 3), (2, 3)]


def test_each_result_item_is_a_list_of_its_own():
    groups = adding([1, 2], results=("r", "e"))
    groups["root"]["links"].append(link("fi", "element", "fo", "e"))
    plan = compile_(groups, REG)
    ex = Executor(plan, lambda e: None)
    asyncio.run(ex.run())
    assert ex.values["fo"] == {"r": [1.0, 3.0], "e": [1, 2]}


def test_an_empty_list_runs_no_pass_and_gives_empty_lists():
    outputs, events = go(adding([]))
    assert outputs == {"x": []}
    assert not any(e["type"] == "zone_pass" for e in events)


def test_a_value_that_isnt_a_list_is_a_list_of_one():
    # List takes any output (E102): one image, one object, one number is one pass.
    groups = each({"a": 1}, [], [link("fi", "element", "fo", "r")])
    assert go(groups)[0] == {"x": [{"a": 1}]}
    assert go(adding(5))[0] == {"x": [5.0]}


def test_any_list_output_links_into_list_as_it_is():
    # An Image output holding a list (VAE Decode's Images) goes item by item, with no Make
    # List or Get JSON Value between (E102); the link is to Any, so nothing converts it.
    groups = each(None, [node("pics", "test.pictures")], [link("fi", "element", "fo", "r")])
    groups["root"]["links"].append(link("pics", "images", "fi", "list"))
    outputs, events = go(groups)
    assert outputs == {"x": ["image:aaaa", "image:bbbb"]}
    assert [e["passes"] for e in events if e["type"] == "zone_pass"] == [2, 2]


def test_a_saved_for_each_of_the_json_list_shape_still_runs():
    # Before E102 List was JSON: a saved constant list and a link from a JSON output are kept.
    assert go(adding([1, 2]))[0] == {"x": [1.0, 3.0]}
    parse = node("parse", "data.parse_list", values={"format": "json", "text": "[4, 5]"})
    groups = each(None, [parse], [link("fi", "element", "fo", "r")])
    groups["root"]["links"].append(link("parse", "list", "fi", "list"))
    assert go(groups)[0] == {"x": [4, 5]}


@pytest.mark.parametrize("at_once, most", [(1, 1), (3, 3), (0, 1), (99, 6)])
def test_at_once_is_how_many_passes_run_together(at_once, most):
    RUNNING["most"] = 0
    values = [3, 1, 2, 3, 1, 2]  # passes end out of order: results stay in the list's
    outputs, _ = go(slow(values, at_once))
    assert outputs == {"x": [float(v) for v in values]}
    assert RUNNING["most"] == most


def test_passes_at_once_run_together_in_the_time_of_the_slowest():
    started = time.perf_counter()
    go(slow([2, 2, 2, 2], 4))
    assert time.perf_counter() - started < 0.6  # one after another would take 0.8


def test_a_failed_pass_fails_the_zone_and_stops_the_others():
    RUNNING["now"] = 0
    plan = compile_(slow([30, -1, 30], 3), REG)
    events = []
    started = time.perf_counter()
    with pytest.raises(NodeError) as e:
        asyncio.run(Executor(plan, events.append).run())
    assert time.perf_counter() - started < 1
    assert e.value.path == "s" and e.value.message == "RuntimeError: negative, in pass 1"
    assert RUNNING["now"] == 0  # the passes still sleeping were cancelled
    assert {e["pass"] for e in events if e.get("node") == "s"} == {0, 1}


@pytest.mark.parametrize("at_once", [1, 4])
@pytest.mark.parametrize("inspect, shown", [(None, 0), (2, 2), (9, 3)])
def test_a_body_sends_its_events_for_the_inspected_pass(at_once, inspect, shown):
    events = go(adding([5, 6, 7, 8], at_once=at_once, inspect=inspect))[1]
    sent = {(e["type"], e["pass"]) for e in events if e.get("node") == "add"}
    assert sent == {("node_started", shown), ("node_finished", shown)}


def test_changing_one_item_reruns_only_its_pass():
    CALLS.clear()
    cache = ResultCache()

    def tallied(values):
        t = node("t", "test.each_tally")
        return each(values, [t], [link("fi", "element", "t", "x"), link("t", "y", "fo", "r")])

    assert go(tallied([1.0, 2.0, 3.0]), cache)[0] == {"x": [1.0, 2.0, 3.0]}
    assert go(tallied([1.0, 5.0, 3.0]), cache)[0] == {"x": [1.0, 5.0, 3.0]}
    assert CALLS == [1.0, 2.0, 3.0, 5.0]


def test_stopping_a_run_stops_passes_at_once():
    async def stopped():
        RUNNING["now"] = 0
        plan = compile_(slow([100] * 8, 4), REG)
        task = asyncio.create_task(Executor(plan, lambda e: None).run())
        await asyncio.sleep(0.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        await asyncio.sleep(0)
        return RUNNING["now"]

    assert asyncio.run(stopped()) == 0


def test_many_items_run_quickly():
    started = time.perf_counter()
    outputs, events = go(adding(list(range(10_000)), at_once=8))
    assert outputs == {"x": [2.0 * n for n in range(10_000)]}
    assert time.perf_counter() - started < 5
    assert sum(e["type"] == "node_started" for e in events) == 2  # the zone, and pass 0's add
