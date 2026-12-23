"""Zones carrying geometry (docs/graph/zones/how-zones-run.md#what-a-pass-makes): Geometry and
Material among a zone's item types, and what a pass makes in the cache let go as the zone moves on
when nothing names it, rather than an hour later."""

from __future__ import annotations

import numpy as np
import pytest
from helpers import link, make_ops, node, sock
from test_evaluation import registry
from test_files import SETTINGS, run_root

from jig import Input, Node, Output, made
from jig import node as node_decorator
from jig.cache import ResultCache
from jig.executor import NodeError
from jig.geometry import primitives
from jig.nodes.logic import zones


@pytest.fixture(name="ops")
def operations_ops(tmp_path):
    return make_ops(tmp_path, SETTINGS)


def kept(ops) -> set[str]:
    """The ids of the geometries in the cache."""
    folder = ops.geometries.folder
    return {p.name[:16] for p in folder.iterdir()} if folder.is_dir() else set()


def ref(value: dict) -> str:
    return value["geometry"].split(":", 1)[1]


def moving(iterations: int = 5, *, inspect: int | None = None, body=(), links=()):
    """A grid moved up by 1 each pass of a Repeat zone, its result the zone's geometry."""
    state = [{"id": "g", "name": "Geometry", "type": "geometry"}]
    ui = {} if inspect is None else {"ui": {"inspect": inspect}}
    nodes = [
        node("grid", "geometry.grid", values={"vertices_x": 4, "vertices_y": 4}),
        node("ri", "logic.repeat_input", pair="ro", values={"iterations": iterations}),
        node("ro", "logic.repeat_output", items={"state": state}, **ui),
        node("t", "geometry.transform", values={"translation": [0, 0, 1]}),
        *body,
    ]
    return nodes, [
        link("grid", "mesh", "ri", "g"),
        link("ri", "g", "t", "geometry"),
        link("t", "geometry", "ro", "g"),
        link("ro", "g", "out", "x"),
        *links,
    ]


def go(ops, tmp_path, graph, cache=None, t: str = "geometry"):
    nodes, links = graph
    return run_root(nodes, links, [sock("x", t)], tmp_path, cache=cache, ops=ops)


def test_geometry_and_material_are_item_types_of_every_zone():
    for items in (zones.RepeatOutput.state, zones.ForEachOutput.results, zones.StateOutput.state):
        assert {"geometry", "material"} <= set(items.types)


def test_a_repeat_zone_builds_a_geometry_and_lets_each_pass_s_go(ops, tmp_path):
    out, _ = go(ops, tmp_path, moving(5))
    assert out["x"]["points"] == 16
    # The grid, made outside, and the last pass's: the four before went as the zone moved on.
    assert len(kept(ops)) == 2 and ref(out["x"]) in kept(ops)
    assert not made._owners


def test_what_the_result_cache_names_is_kept(ops, tmp_path):
    out, _ = go(ops, tmp_path, moving(5), cache=ResultCache())
    assert len(kept(ops)) == 6
    assert ref(out["x"]) in kept(ops)


def test_what_the_inspected_pass_shows_is_kept(ops, tmp_path):
    preview = [node("p", "utility.preview")]
    out, events = go(
        ops,
        tmp_path,
        moving(5, inspect=2, body=preview, links=[link("t", "geometry", "p", "value")]),
    )
    shown = next(e["value"] for e in events if e["type"] == "preview" and e.get("pass") == 2)
    assert kept(ops) >= {ref(shown), ref(out["x"])}
    assert len(kept(ops)) == 3


def test_a_for_each_keeps_its_results_and_lets_the_rest_go(ops, tmp_path):
    results = [{"id": "r", "name": "Result", "type": "geometry"}]
    nodes = [
        node("fi", "logic.for_each_input", pair="fo", values={"list": [1.0, 2.0, 3.0]}),
        node("fo", "logic.for_each_output", items={"results": results}),
        node("grid", "geometry.grid"),
        node("t", "geometry.transform", values={"translation": [0, 0, 1]}),
    ]
    links = [
        link("fi", "element", "grid", "size_x"),
        link("grid", "mesh", "t", "geometry"),
        link("t", "geometry", "fo", "r"),
        link("fo", "r", "out", "x"),
    ]
    out, _ = go(ops, tmp_path, (nodes, links), t="json")
    assert kept(ops) == {ref(v) for v in out["x"]}  # each grid went, each moved one kept
    assert len(kept(ops)) == 3


def test_a_zone_inside_another_hands_on_what_it_gives(ops, tmp_path):
    state = [{"id": "g", "name": "Geometry", "type": "geometry"}]
    nodes, links = moving(3)
    nodes += [
        node("ri2", "logic.repeat_input", pair="ro2", values={"iterations": 2}),
        node("ro2", "logic.repeat_output", items={"state": state}),
        node("t2", "geometry.transform", values={"translation": [1, 0, 0]}),
    ]
    links = [lk for lk in links if lk["to"] != ["ro", "g"]] + [
        link("t", "geometry", "ri2", "g"),
        link("ri2", "g", "t2", "geometry"),
        link("t2", "geometry", "ro2", "g"),
        link("ro2", "g", "ro", "g"),
    ]
    out, _ = go(ops, tmp_path, (nodes, links))
    assert out["x"]["points"] == 16
    assert ref(out["x"]) in kept(ops) and len(kept(ops)) == 2  # the grid's and the last
    assert not made._owners


@node_decorator("test.fails_in_pass_two")
class FailsInPassTwo(Node):
    geometry = Input("geometry")
    iteration = Input(int)
    out = Output("geometry", id="geometry")

    def run(self, geometry, iteration):
        if iteration == 2:
            raise RuntimeError("two")
        return {"geometry": geometry}


def test_a_failed_zone_leaves_what_it_made_to_the_sweep(ops, tmp_path):
    nodes, links = moving(3)
    nodes.append(node("f", "test.fails_in_pass_two"))
    links = [lk for lk in links if lk["to"] != ["ro", "g"]] + [
        link("t", "geometry", "f", "geometry"),
        link("ri", "iteration", "f", "iteration"),
        link("f", "geometry", "ro", "g"),
    ]
    with pytest.raises(NodeError):
        run_root(nodes, links, [sock("x", "geometry")], tmp_path, registry(FailsInPassTwo), ops=ops)
    # The grid's, pass 1's that pass 2 started from, and pass 2's, left to the sweep.
    assert len(kept(ops)) == 3
    assert not made._owners


def test_a_file_another_pass_or_branch_has_is_never_let_go(ops):
    geometries, zone = ops.geometries, made.Made()
    with made.Made(zone).making() as one:
        shared = geometries.put(_cube(1))
        alone = geometries.put(_cube(2))
    with made.Made(zone).making():  # a pass beside it, at once, makes the same
        geometries.put(_cube(2))
    geometries.put(_cube(1))  # and so does a branch beside the zone
    one.let_go(set())
    assert kept(ops) == {shared.split(":")[1], alone.split(":")[1]}
    assert not made._owners


def test_a_pass_s_file_read_inside_the_zone_is_still_the_pass_s(ops):
    geometries, zone = ops.geometries, made.Made()
    with made.Made(zone).making() as one:
        found = geometries.put(_cube(1)).split(":")[1]
    one.hand_to(zone)
    with made.Made(zone).making():
        geometries.touch(geometries.folder / f"{found}.geometry")  # the next pass reads it
    zone.let_go(set())
    assert found not in kept(ops)


def test_a_stopped_pass_s_files_written_afterwards_are_nobody_s(ops):
    geometries, zone = ops.geometries, made.Made()
    with made.Made(zone).making() as one:
        one.hand_to(None)  # stopped while a node works in a thread, which writes on
        late = geometries.put(_cube(1)).split(":")[1]
        with made.Made(made.current()).making() as inner:  # a zone inside it, too
            geometries.put(_cube(2))
        inner.hand_to(one)
    assert not one.paths and not inner.paths and not zone.paths
    assert not made._owners
    assert late in kept(ops)  # the sweep's


def _cube(size: float):
    return primitives.cube(np.array([size, size, size]), 2, 2, 2)


def test_the_result_cache_says_which_ids_its_entries_name():
    cache, a, b = ResultCache(), "0123456789abcdef", "fedcba9876543210"
    cache.put("k1", {"g": {"geometry": f"geometry:{a}"}}, {})
    cache.put("k2", {"g": f"geometry:{a}", "i": f"image:{b}"}, {})
    assert cache.naming({a, b, "0" * 16}) == {a, b}
    cache.discard("k2")
    assert cache.naming({a, b}) == {a}
    cache.clear()
    assert cache.naming({a}) == set()
