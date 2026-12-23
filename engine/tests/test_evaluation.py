"""Mute, reroutes, frames, viewer runs and Run to Here
(docs/graph/execution/running.md#run-to-here)."""

import asyncio

from fastapi.testclient import TestClient
from helpers import IN, OUT, group, link, node, sock, workflow

from jig import Input, Node, Output, Registry
from jig import node as node_decorator
from jig.app import create_app
from jig.cache import CacheMode
from jig.compiler import compile_workflow
from jig.executor import Executor
from jig.nodes import BUILTIN_MODULES
from jig.paths import Paths
from jig.schedule import Schedule


def registry(*classes):
    reg = Registry()
    for m in BUILTIN_MODULES:
        reg.register_module(m)
    for c in classes:
        reg.register(c)
    return reg


REG = registry()


def compile_(groups, reg=REG, viewer=None):
    return compile_workflow(workflow(groups), reg, viewer)


def run(plan, cache=None, mode: CacheMode = "reuse", inputs=None):
    events = []
    outputs = asyncio.run(Executor(plan, events.append, inputs, None, cache, mode).run())
    return outputs, events


def errors(plan):
    return [i.message for i in plan.issues if i.severity == "error"]


def math_chain(mute=True, **math):
    return {
        "root": group(
            [
                node("v", "input.value", values={"value": 3.0}),
                node("m", "math.math", values={"operation": "multiply", "b": 10.0}, mute=mute),
                OUT,
            ],
            [link("v", "value", "m", math.get("into", "a")), link("m", "result", "out", "r")],
            outputs=[sock("r", "float")],
        )
    }


def viewer_groups():
    return {
        "root": group(
            [
                node("a", "input.value", values={"value": 1.0}),
                node("b", "input.value", values={"value": 2.0}),
                node("g", "core.group", group="inner"),
                node("view", "utility.preview"),
                OUT,
            ],
            [
                link("a", "value", "view", "value"),
                link("b", "value", "g", "x"),
                link("g", "y", "out", "r"),
            ],
            outputs=[sock("r", "float")],
        ),
        "inner": group(
            [
                IN,
                node("m", "math.math", values={"operation": "add", "b": 1.0}),
                node("look", "utility.preview"),
                OUT,
            ],
            [
                link("in", "x", "m", "a"),
                link("m", "result", "look", "value"),
                link("m", "result", "out", "y"),
            ],
            inputs=[sock("x", "float")],
            outputs=[sock("y", "float")],
        ),
    }


def test_muted_node_passes_its_input_through():
    plan = compile_(math_chain())
    assert plan.ok, plan.issues
    assert plan.order == ["v"]  # the muted node doesn't run
    assert run(plan)[0] == {"r": 3.0}
    assert run(compile_(math_chain(mute=False)))[0] == {"r": 30.0}


def test_mute_prefers_a_linked_input_as_blender_does():
    # Both Values are floats; B is the linked one, so it's the one passed through.
    plan = compile_(math_chain(into="b"))
    assert run(plan)[0] == {"r": 3.0}


def test_mute_uses_an_unlinked_inputs_value():
    groups = {
        "root": group(
            [node("m", "math.math", values={"a": 7.0}, mute=True), OUT],
            [link("m", "result", "out", "r")],
            outputs=[sock("r", "float")],
        )
    }
    assert run(compile_(groups))[0] == {"r": 7.0}


def test_mute_converts_and_falls_back_to_the_default():
    groups = {
        "root": group(
            [
                node("i", "input.integer", values={"integer": 4}),
                # Join Strings passes its linked String input (fed an Int) through.
                node("j", "text.join", mute=True),
                node("len", "text.length", mute=True),
                OUT,
            ],
            [
                link("i", "integer", "j", "a"),
                link("j", "string", "out", "s"),
                link("len", "length", "out", "n"),
            ],
            outputs=[sock("s", "string"), sock("n", "int")],
        )
    }
    plan = compile_(groups)
    assert plan.ok, plan.issues
    # String Length takes a String and gives an Int: no conversion, so the Int's default.
    assert run(plan)[0] == {"s": "4", "n": 0}


def test_muted_group_instance_passes_through():
    groups = {
        "root": group(
            [
                node("v", "input.value", values={"value": 2.0}),
                node("g", "core.group", group="double", mute=True),
                OUT,
            ],
            [link("v", "value", "g", "x"), link("g", "y", "out", "r")],
            outputs=[sock("r", "float")],
        ),
        "double": group(
            [IN, node("m", "math.math", values={"operation": "multiply", "b": 2.0}), OUT],
            [link("in", "x", "m", "a"), link("m", "result", "out", "y")],
            inputs=[sock("x", "float")],
            outputs=[sock("y", "float")],
        ),
    }
    plan = compile_(groups)
    assert plan.order == ["v"]
    assert run(plan)[0] == {"r": 2.0}


def test_muted_node_with_problems_doesnt_block_the_run():
    # Preview needs a link, Math's operation is invalid: neither matters once it's muted.
    groups = math_chain()
    groups["root"]["nodes"][1]["values"]["operation"] = "nonsense"
    assert compile_(groups).ok


def test_reroutes_pass_values_and_conversions_through():
    groups = {
        "root": group(
            [
                IN,
                node("r1", "core.reroute"),
                node("r2", "core.reroute"),
                node("j", "text.join", values={"delimiter": "!"}),
                OUT,
            ],
            [
                link("in", "n", "r1", "input"),
                link("r1", "output", "r2", "input"),
                link("r2", "output", "j", "strings"),
                link("r1", "output", "j", "strings"),
                link("j", "string", "out", "s"),
            ],
            inputs=[sock("n", "int", default=5)],
            outputs=[sock("s", "string")],
        )
    }
    plan = compile_(groups)
    assert plan.ok, plan.issues
    assert plan.order == ["j"]
    assert plan.nodes["j"].inputs["strings#0"].chain == ("int", "string")
    assert run(plan)[0] == {"s": "5!5"}


def test_unlinked_reroute_gives_the_default():
    groups = {
        "root": group(
            [node("r", "core.reroute"), node("m", "math.math", values={"operation": "add"}), OUT],
            [link("r", "output", "m", "a"), link("m", "result", "out", "x")],
            outputs=[sock("x", "float")],
        )
    }
    assert run(compile_(groups))[0] == {"x": 0.5}  # 0.0 from the reroute + B's 0.5


def test_a_loop_of_reroutes_is_an_error_not_a_hang():
    groups = {
        "root": group(
            [node("r1", "core.reroute"), node("r2", "core.reroute"), OUT],
            [
                link("r1", "output", "r2", "input"),
                link("r2", "output", "r1", "input"),
                link("r2", "output", "out", "x"),
            ],
            outputs=[sock("x", "float")],
        )
    }
    assert "links form a cycle" in errors(compile_(groups))


def test_frames_and_parents_dont_affect_evaluation():
    groups = {
        "root": group(
            [
                node("f", "core.frame", ui={"label": "Notes"}),
                node("v", "input.value", values={"value": 1.5}, parent="f"),
                OUT,
            ],
            [link("v", "value", "out", "r")],
            outputs=[sock("r", "float")],
        )
    }
    plan = compile_(groups)
    assert plan.ok and plan.order == ["v"]


def test_viewer_run_evaluates_only_what_the_viewer_needs():
    plan = compile_(viewer_groups(), viewer="view")
    assert plan.ok, plan.issues
    assert plan.order == ["a"]
    outputs, events = run(plan)
    assert outputs == {}
    assert not any(e["type"] == "result" for e in events)
    assert {"type": "preview", "node": "view", "value": 1.0} in events


def test_viewer_inside_a_group_instance():
    plan = compile_(viewer_groups(), viewer="g/look")
    assert plan.ok, plan.issues
    assert sorted(plan.order) == ["b", "g/m"]
    _, events = run(plan)
    assert {"type": "preview", "node": "g/look", "value": 3.0} in events


def test_viewer_must_be_a_node_that_runs():
    assert errors(compile_(viewer_groups(), viewer="nope/view"))
    assert "there is no node that runs at “g/in”" in errors(
        compile_(viewer_groups(), viewer="g/in")
    )


def test_run_to_here_evaluates_up_to_any_node():
    """Run to Here (docs/graph/execution/running.md#run-to-here): the node and what it needs run,
    and its outputs come back, though nothing links it toward the Group Output."""
    plan = compile_(viewer_groups(), viewer="g/m")
    assert plan.ok, plan.issues
    assert sorted(plan.order) == ["b", "g/m"]
    assert [p.id for p in plan.probes] == ["result"]
    outputs, events = run(plan)
    assert outputs == {}
    assert {"type": "node_outputs", "node": "g/m", "outputs": {"result": 3.0}} in events
    assert not any(e["type"] == "result" for e in events)


def test_run_to_here_on_a_group_instance():
    plan = compile_(viewer_groups(), viewer="g")
    assert plan.ok, plan.issues
    assert plan.viewer_label == "g"
    _, events = run(plan)
    assert {"type": "node_outputs", "node": "g", "outputs": {"y": 3.0}} in events


def test_a_run_sends_the_outputs_of_watched_nodes_it_reaches():
    """Nodes still showing Run to Here's outputs get them again from any run that reaches them,
    so a step run to earlier keeps showing what it gave; the rest are left out, never run."""
    watch = ["b", "g", "a", "view", "gone", "g/m"]
    plan = compile_workflow(workflow(viewer_groups()), REG, "g/m", watch=watch)
    assert plan.ok, plan.issues
    assert sorted(plan.order) == ["b", "g/m"] and sorted(plan.watched) == ["b", "g"]
    _, events = run(plan)
    sent = {e["node"]: e["outputs"] for e in events if e["type"] == "node_outputs"}
    assert sent == {"b": {"value": 2.0}, "g": {"y": 3.0}, "g/m": {"result": 3.0}}
    # An ordinary run sends them too.
    plan = compile_workflow(workflow(viewer_groups()), REG, watch=["g/m"])
    outputs, events = run(plan)
    assert outputs == {"r": 3.0}
    assert {"type": "node_outputs", "node": "g/m", "outputs": {"result": 3.0}} in events


def test_run_to_here_asks_for_on_demand_outputs():
    """Run to Here shows every output of the node, so ones computed on demand are computed."""

    @node_decorator("test.lazy", label="Lazy")
    class Lazy(Node):
        x = Input(float)
        cheap = Output(float)
        dear = Output(float, on_demand=True)

        def run(self, x):
            return {"cheap": x}

    reg = registry()
    reg.register(Lazy)
    wf = workflow({"root": group([node("z", "test.lazy"), OUT], [], outputs=[sock("r", "float")])})
    plan = compile_workflow(wf, reg, "z")
    assert plan.ok, plan.issues
    assert Schedule(plan).required("z") == frozenset({"cheap", "dear"})


def test_run_to_here_through_the_api_logs_the_nodes_outputs(tmp_path):
    app = create_app(static_dir=tmp_path / "none", paths=Paths.under(tmp_path), log_stderr=False)
    doc = workflow(
        {
            "root": group(
                [
                    node("a", "input.value", values={"value": 2.0}),
                    node("m", "math.math", values={"operation": "multiply", "b": 3.0}),
                    OUT,
                ],
                [link("a", "value", "m", "a")],
                outputs=[sock("r", "float")],
            )
        }
    ).dump()
    with TestClient(app) as client:
        res = client.post("/api/run", json={"workflow": doc, "viewer": "m"}).json()
        assert res["ok"], res
        with client.websocket_connect(f"/api/runs/{res['run']}") as ws:
            events = []
            while (e := ws.receive_json())["type"] != "done":
                events.append(e)
        reached = [e for e in events if e["type"] == "node_outputs"]
        assert reached and reached[0]["node"] == "m" and reached[0]["outputs"] == {"result": 6.0}
        entries = client.get("/api/log").json()["entries"]
        result = next(e for e in entries if e["level"] == "result")
        assert result["message"] == "Math in “Test”"
        assert result["outputs"][0]["name"] == "Value" and result["outputs"][0]["value"] == 6.0
        assert any("up to Math" in e["message"] for e in entries)
