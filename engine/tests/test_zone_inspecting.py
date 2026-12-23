"""Zones inspected: previews, Run to Here and watched nodes in a body showing the pass the
Inspection Index picks, and a zone's passes as its progress
(docs/graph/zones/inspecting-and-editing.md#inspecting-a-pass)."""

from helpers import link, node, workflow
from test_evaluation import registry, run
from test_zone_runs import CALLS, adding
from test_zones import repeat, root

from jig import Input, Node, Output
from jig import node as node_decorator
from jig.compiler import compile_workflow
from jig.runs import Run


@node_decorator("test.inspect_tally")
class Tally(Node):
    x = Input(float)
    y = Output(float)

    def run(self, x):
        CALLS.append(x)
        return {"y": x}


REG = registry(Tally)


def inspecting(groups, n: int, zone: str = "ro") -> dict:
    """`groups` with zone `zone`'s Inspection Index at `n`."""
    out = next(x for x in groups["root"]["nodes"] if x["id"] == zone)
    out["ui"] = {"inspect": n}
    return groups


def go(groups, viewer=None, watch=()):
    plan = compile_workflow(workflow(groups), REG, viewer, watch=watch)
    assert plan.ok, plan.issues
    return run(plan)


def counted():
    """A Repeat zone of 100 passes, Tally counting them from Iteration."""
    return adding(
        iterations=100,
        step=("t", "y"),
        body=[node("t", "test.inspect_tally")],
        links=[link("ri", "iteration", "t", "x")],
    )


def for_each(values: list, inspect: int = 0):
    """A For Each zone over `values`, Tally in its body giving each Element."""
    results = [{"id": "r", "name": "Result", "type": "any"}]
    return root(
        [
            node("fi", "logic.for_each_input", pair="fo", values={"list": values}),
            node(
                "fo", "logic.for_each_output", items={"results": results}, ui={"inspect": inspect}
            ),
            node("t", "test.inspect_tally"),
        ],
        [link("fi", "element", "t", "x"), link("t", "y", "fo", "r")],
        out="fo",
        output="r",
        t="json",
    )


def test_a_preview_in_a_body_shows_the_inspected_pass():
    groups = inspecting(adding(iterations=4), 2)
    groups["root"]["nodes"] += [node("v", "utility.preview"), node("i", "utility.preview")]
    groups["root"]["links"] += [
        link("add", "result", "v", "value"),
        link("ri", "iteration", "i", "value"),
    ]
    outputs, events = go(groups)
    assert outputs == {"x": 6.0}
    previews = [(e["node"], e["value"], e["pass"]) for e in events if e["type"] == "preview"]
    assert sorted(previews) == [("i", 2, 2), ("v", 3.0, 2)]  # 0 + 0 + 1 + 2, in pass 2


def test_run_to_here_in_a_repeat_body_runs_the_passes_up_to_the_inspected_one():
    CALLS.clear()
    outputs, events = go(inspecting(counted(), 2), viewer="add")
    assert CALLS == [0.0, 1.0, 2.0]
    assert sum(e["type"] == "zone_pass" for e in events) == 3
    shown = [e for e in events if e["type"] == "node_outputs"]
    assert shown == [{"type": "node_outputs", "node": "add", "outputs": {"result": 3.0}, "pass": 2}]
    assert not any(e["type"] == "result" for e in events)


def test_run_to_here_in_a_repeat_body_stops_where_continue_does():
    CALLS.clear()
    groups = inspecting(counted(), 50)
    groups["root"]["nodes"][0]["values"]["iterations"] = 3
    events = go(groups, viewer="add")[1]
    assert CALLS == [0.0, 1.0, 2.0]  # past the last: the last, shown at the end
    assert [e["pass"] for e in events if e["type"] == "node_outputs"] == [2]


def test_run_to_here_in_a_for_each_body_runs_only_the_inspected_pass():
    CALLS.clear()
    events = go(for_each([1.0, 2.0, 3.0], inspect=1), viewer="t")[1]
    assert CALLS == [2.0]
    shown = [e for e in events if e["type"] == "node_outputs"]
    assert shown == [{"type": "node_outputs", "node": "t", "outputs": {"y": 2.0}, "pass": 1}]
    CALLS.clear()
    go(for_each([1.0, 2.0, 3.0], inspect=9), viewer="t")
    assert CALLS == [3.0]  # past the last: the last


def test_run_to_here_in_a_zone_inside_another():
    groups = root(
        [
            *repeat(values={"iterations": 3, "s": 0.0}),
            *repeat("ii", "io", values={"iterations": 4}),
            node("ten", "input.value", values={"value": 10.0}),
            node("add", "math.math", values={"operation": "add"}),
        ],
        [
            link("ri", "s", "ii", "s"),
            link("ii", "s", "add", "a"),
            link("ten", "value", "add", "b"),
            link("add", "result", "io", "s"),
            link("io", "s", "ro", "s"),
        ],
    )
    events = go(inspecting(inspecting(groups, 1), 2, "io"), viewer="add")[1]
    # Outer pass 0 runs whole (inner passes 0 to 3), then outer pass 1 up to inner pass 2.
    passes = [(e["node"], e["pass"]) for e in events if e["type"] == "zone_pass"]
    assert passes == [("ro", 0), ("ro", 1), ("io", 0), ("io", 1), ("io", 2)]
    shown = next(e for e in events if e["type"] == "node_outputs")
    assert shown["outputs"] == {"result": 70.0}  # 40 from the first, then 3 × 10


def test_a_watched_node_in_a_body_shows_the_inspected_pass():
    events = go(inspecting(adding(iterations=4), 3), watch=["add"])[1]
    shown = [(e["outputs"], e["pass"]) for e in events if e["type"] == "node_outputs"]
    assert shown == [({"result": 6.0}, 3)]


def test_a_zones_passes_are_its_progress_counted_as_its_bodys_nodes():
    """Four nodes in the body and one outside: the zone counts for four, filled as its passes
    go, and its pass is the run's current message."""
    chain = [node(f"m{k}", "math.math", values={"operation": "add", "b": 1.0}) for k in range(4)]
    groups = root(
        [*repeat(values={"iterations": 10}), node("v", "input.value"), *chain],
        [
            link("ri", "s", "m0", "a"),
            link("v", "value", "m0", "b"),
            *[link(f"m{k}", "result", f"m{k + 1}", "a") for k in range(3)],
            link("m3", "result", "ro", "s"),
        ],
    )
    r = Run(compile_workflow(workflow(groups), REG), {})
    assert r.weights == {"ro": 4}
    r.emit({"type": "node_finished", "node": "v", "duration_ms": 0})
    r.emit({"type": "node_started", "node": "ro", "label": "Repeat Output"})
    r.emit({"type": "zone_pass", "node": "ro", "pass": 5, "passes": 10, "message": "Pass 6 of 10"})
    summary = r.summary()
    assert (summary["total"], summary["done"], summary["progress"]) == (5, 3, 0.6)
    current = summary["current"]
    assert current["fraction"] == 0.5 and current["message"] == "Pass 6 of 10"
    assert current["pass"] == 6
