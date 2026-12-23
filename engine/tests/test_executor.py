import asyncio
import time

import pytest
from helpers import IN, OUT, group, link, node, sock, workflow

from jig import Input, Node, Output, Registry, default_registry
from jig import node as node_decorator
from jig.compiler import compile_workflow
from jig.document import Workflow
from jig.executor import Executor, NodeError, jsonable
from jig.nodes import BUILTIN_MODULES
from jig.operations import Invalid


def run(plan, inputs=None):
    events = []
    outputs = asyncio.run(Executor(plan, events.append, inputs).run())
    return outputs, events


def test_runs_and_returns_group_outputs():
    plan = compile_workflow(
        workflow(
            {
                "root": group(
                    [
                        node("v", "input.value", values={"value": 2.0}),
                        node("m", "math.math", values={"operation": "multiply", "b": 4.0}),
                        node("prev", "utility.preview"),
                        OUT,
                    ],
                    [
                        link("v", "value", "m", "a"),
                        link("m", "result", "out", "r"),
                        link("v", "value", "prev", "value"),
                    ],
                    outputs=[sock("r", "float")],
                )
            }
        ),
        default_registry(),
    )
    outputs, events = run(plan)
    assert outputs == {"r": 8.0}
    kinds = [e["type"] for e in events]
    assert kinds.count("node_started") == 2 and kinds[-1] == "result"
    preview = next(e for e in events if e["type"] == "preview")
    assert preview == {"type": "preview", "node": "prev", "value": 2.0}
    # The preview arrives as soon as its source finishes, before the downstream node runs.
    assert kinds.index("preview") < [e.get("node") for e in events].index("m")


def test_root_inputs_and_boundary_conversions():
    plan = compile_workflow(
        workflow(
            {
                "root": group(
                    [IN, node("g", "core.group", group="pass"), node("j", "text.join"), OUT],
                    [
                        link("in", "n", "g", "x"),
                        link("g", "x", "j", "a"),
                        link("j", "string", "out", "r"),
                    ],
                    inputs=[sock("n", "int", default=1)],
                    outputs=[sock("r", "string")],
                ),
                "pass": group(
                    [IN, OUT],
                    [link("in", "x", "out", "x")],
                    inputs=[sock("x", "float")],
                    outputs=[sock("x", "float")],
                ),
            }
        ),
        default_registry(),
    )
    assert run(plan)[0] == {"r": "1.0"}
    assert run(plan, {"n": 5})[0] == {"r": "5.0"}


def test_interface_sockets_without_a_default_give_their_types():
    """A socket always has a value of its type, as in Blender: a workflow input with no default
    that nothing sets gives its type's default, not None (ba27)."""
    plan = compile_workflow(
        workflow(
            {
                "root": group(
                    [IN, node("j", "text.join", values={"delimiter": "+"}), OUT],
                    [
                        link("in", "s", "j", "strings"),
                        link("in", "n", "j", "strings"),
                        link("j", "string", "out", "r"),
                    ],
                    inputs=[sock("s", "string", default=None), sock("n", "int", default=None)],
                    outputs=[sock("r", "string")],
                )
            }
        ),
        default_registry(),
    )
    assert run(plan)[0] == {"r": "+0"}
    assert run(plan, {"s": None, "n": 2})[0] == {"r": "+2"}


def _test_registry(*classes):
    reg = Registry()
    for m in BUILTIN_MODULES:
        reg.register_module(m)
    for c in classes:
        reg.register(c)
    return reg


@node_decorator("test.sleep")
class Sleep(Node):
    seconds = Input(float, default=0.2)
    done = Output(float)

    async def run(self, seconds):
        await asyncio.sleep(seconds)
        return {"done": seconds}


@node_decorator("test.boom")
class Boom(Node):
    x = Input(float)
    y = Output(float)

    def run(self, x):
        raise RuntimeError("kaboom")


@node_decorator("test.refuse")
class Refuse(Node):
    x = Input(float)
    y = Output(float)

    def run(self, x):
        raise Invalid("No workflow {name}", name="'gone'")


def test_independent_branches_run_concurrently():
    reg = _test_registry(Sleep)
    plan = compile_workflow(
        workflow(
            {
                "root": group(
                    [node("a", "test.sleep"), node("b", "test.sleep"), OUT],
                    [link("a", "done", "out", "a"), link("b", "done", "out", "b")],
                    outputs=[sock("a", "float"), sock("b", "float")],
                )
            }
        ),
        reg,
    )
    started = time.perf_counter()
    assert run(plan)[0] == {"a": 0.2, "b": 0.2}
    assert time.perf_counter() - started < 0.35


def test_node_error_names_the_node():
    reg = _test_registry(Boom)
    plan = compile_workflow(
        workflow(
            {
                "root": group(
                    [node("x", "test.boom"), OUT],
                    [link("x", "y", "out", "r")],
                    outputs=[sock("r", "float")],
                )
            }
        ),
        reg,
    )
    with pytest.raises(NodeError) as e:
        run(plan)
    assert e.value.path == "x" and e.value.message == "RuntimeError: kaboom"


def test_a_node_s_error_that_is_a_message_keeps_it():
    """Its English without its class, and its id and values, for the editor to translate
    (docs/architecture/i18n/engine.md#the-engines-messages)."""
    reg = _test_registry(Refuse)
    plan = compile_workflow(
        workflow(
            {
                "root": group(
                    [node("x", "test.refuse"), OUT],
                    [link("x", "y", "out", "r")],
                    outputs=[sock("r", "float")],
                )
            }
        ),
        reg,
    )
    with pytest.raises(NodeError) as e:
        run(plan)
    assert e.value.message == "No workflow 'gone'"
    assert e.value.said() == {"id": "No workflow {name}", "values": {"name": "'gone'"}}


def test_pythons_own_maths_errors_are_said_in_jigs_words_with_its_kept_as_detail():
    # QA-131: "OverflowError: (34, 'Numerical result out of range')" and "cannot convert float
    # NaN to integer" reached the user; a script's own ValueError keeps its words.
    from jig.calls import NodeError as Raised

    big = Raised.of("x", OverflowError(34, "Numerical result out of range"))
    assert big.message == "A number is too large to work with"
    assert big.detail and "OverflowError" in big.detail
    assert big.in_pass(2).detail == big.detail
    nan = Raised.of("x", ValueError("cannot convert float NaN to integer"))
    assert nan.message == "A value isn't a number it can use (NaN or infinity)"
    # A script's own error that mentions them keeps its words.
    own_nan = Raised.of("x", ValueError("the value is NaN, so use another"))
    assert own_nan.message == "ValueError: the value is NaN, so use another"
    own = Raised.of("x", ValueError("the list is empty"))
    assert own.message == "ValueError: the list is empty" and own.detail is None


def test_jsonable():
    assert jsonable({"a": 1}) == {"a": 1}
    assert jsonable(object()).startswith("<object object")
    assert jsonable("x" * 30_000).endswith("…")
    assert jsonable(float("inf")) == "inf"
    assert jsonable(10**100) == str(10**100)
    assert jsonable([float("nan")]) == "[nan]"


def test_json_ints_on_float_sockets_compute_as_floats():
    # Widget values arrive as JSON: 10 and 1000 are ints. As floats, the power overflows to
    # infinity; as ints it would be a 1001-digit integer.
    plan = compile_workflow(
        workflow(
            {
                "root": group(
                    [
                        node("m", "math.math", values={"operation": "power", "a": 10, "b": 1000}),
                        OUT,
                    ],
                    [link("m", "result", "out", "r")],
                    outputs=[sock("r", "float")],
                )
            }
        ),
        default_registry(),
    )
    assert run(plan)[0] == {"r": "inf"}


def test_preview_inside_group_reports_instance_path():
    inner = group(
        [
            IN,
            node("dbl", "math.math", values={"operation": "multiply", "b": 2.0}),
            node("prev", "utility.preview"),
            OUT,
        ],
        [
            link("in", "x", "dbl", "a"),
            link("dbl", "result", "out", "y"),
            link("dbl", "result", "prev", "value"),
        ],
        inputs=[sock("x", "float")],
        outputs=[sock("y", "float")],
    )
    plan = compile_workflow(
        workflow(
            {
                "root": group(
                    [
                        node("g1", "core.group", group="dbl", values={"x": 1.0}),
                        node("g2", "core.group", group="dbl", values={"x": 5.0}),
                        OUT,
                    ],
                    [link("g1", "y", "out", "a"), link("g2", "y", "out", "b")],
                    outputs=[sock("a", "float"), sock("b", "float")],
                ),
                "dbl": inner,
            }
        ),
        default_registry(),
    )
    outputs, events = run(plan)
    assert outputs == {"a": 2.0, "b": 10.0}
    previews = {e["node"]: e["value"] for e in events if e["type"] == "preview"}
    # One preview per instance context, as the editor shows when entering each one.
    assert previews == {"g1/prev": 2.0, "g2/prev": 10.0}


def _menu_through_group(instance_values: dict) -> Workflow:
    """Math's Operation menu exposed on a group interface, as in Blender."""
    return workflow(
        {
            "root": group(
                [node("g", "core.group", group="op", values=instance_values), OUT],
                [link("g", "r", "out", "r")],
                outputs=[sock("r", "float")],
            ),
            "op": group(
                [IN, node("m", "math.math", values={"a": 2.0, "b": 3.0}), OUT],
                [link("in", "op", "m", "operation"), link("m", "result", "out", "r")],
                inputs=[sock("op", "enum", "Operation", default="add")],
                outputs=[sock("r", "float")],
            ),
        }
    )


def test_menu_value_reaches_node_through_group_interface():
    plan = compile_workflow(_menu_through_group({"op": "multiply"}), default_registry())
    assert not plan.issues
    assert run(plan)[0] == {"r": 6.0}
    plan = compile_workflow(_menu_through_group({}), default_registry())
    assert run(plan)[0] == {"r": 5.0}  # the interface default


def test_menu_value_outside_options_is_reported():
    plan = compile_workflow(_menu_through_group({"op": "nonsense"}), default_registry())
    with pytest.raises(NodeError, match="not one of its options"):
        run(plan)

    direct = workflow(
        {
            "root": group(
                [node("m", "math.math", values={"operation": "nonsense"}), OUT],
                [link("m", "result", "out", "r")],
                outputs=[sock("r", "float")],
            )
        }
    )
    issues = compile_workflow(direct, default_registry()).issues
    assert any("not one of its options" in i.message for i in issues)


def test_a_long_text_result_is_returned_whole_and_only_its_event_is_cut():
    # A reply past the preview limit was saved cut (QA-37): what's returned and kept is whole,
    # what's shown (the result event) is cut.
    from jig.event_values import PREVIEW_TEXT_LIMIT

    long = "x" * (PREVIEW_TEXT_LIMIT * 3)
    plan = compile_workflow(
        workflow(
            {
                "root": group(
                    [node("t", "input.string", values={"string": long}), OUT],
                    [link("t", "string", "out", "r")],
                    outputs=[sock("r", "string")],
                )
            }
        ),
        default_registry(),
    )
    assert plan.ok, plan.issues
    outputs, events = run(plan)
    assert outputs == {"r": long}
    shown = next(e for e in events if e["type"] == "result")["outputs"]["r"]
    assert len(shown) == PREVIEW_TEXT_LIMIT + 1 and shown.endswith("…")
