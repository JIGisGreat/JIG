from helpers import IN, OUT, group, link, node, sock, workflow

from jig import default_registry
from jig.compiler import compile_workflow, errors_in
from jig.messages import Message

REG = default_registry()


def compile_(groups, root="root"):
    return compile_workflow(workflow(groups, root), REG)


def errors(plan):
    return [i.message for i in plan.issues if i.severity == "error"]


def test_only_nodes_feeding_group_output_are_required():
    plan = compile_(
        {
            "root": group(
                [
                    node("v", "input.value", values={"value": 2.0}),
                    node("m", "math.math"),
                    node("unused", "input.value"),
                    node("prev", "utility.preview"),
                    OUT,
                ],
                [
                    link("v", "value", "m", "a"),
                    link("m", "result", "out", "r"),
                    link("unused", "value", "prev", "value"),
                ],
                outputs=[sock("r", "float")],
            )
        }
    )
    assert plan.ok, plan.issues
    assert plan.order == ["v", "m"]
    assert plan.outputs["r"].node == "m"
    # The preview watches a node that isn't required, so it stays empty
    # (docs/graph/execution/running.md#previews-are-observers).
    assert plan.previews["prev"] is None


def test_preview_of_required_node_observes_it():
    plan = compile_(
        {
            "root": group(
                [node("v", "input.value"), node("prev", "utility.preview"), OUT],
                [link("v", "value", "prev", "value"), link("v", "value", "out", "r")],
                outputs=[sock("r", "float")],
            )
        }
    )
    assert plan.order == ["v"]
    prev = plan.previews["prev"]
    assert prev is not None and prev.node == "v"


def test_unlinked_root_output_uses_interface_default():
    plan = compile_({"root": group([OUT], [], outputs=[sock("r", "float", default=3.0)])})
    assert plan.ok
    assert plan.outputs["r"].kind == "const" and plan.outputs["r"].value == 3.0


def test_no_group_output_is_a_warning_and_runs_nothing():
    plan = compile_({"root": group([node("v", "input.value")], [])})
    assert plan.ok
    assert plan.order == []
    assert [i.severity for i in plan.issues] == ["warning"]


def test_two_group_outputs_is_an_error():
    plan = compile_({"root": group([OUT, node("out2", "core.group_output")], [])})
    assert "a workflow can only have one Output" in errors(plan)


def test_incompatible_link_is_an_error():
    plan = compile_(
        {
            "root": group(
                [node("s", "input.string"), node("m", "math.math"), OUT],
                [link("s", "string", "m", "a"), link("m", "result", "out", "r")],
                outputs=[sock("r", "float")],
            )
        }
    )
    assert "cannot convert string to float" in errors(plan)


def test_cycle_is_an_error():
    plan = compile_(
        {
            "root": group(
                [node("a", "math.math"), node("b", "math.math"), OUT],
                [
                    link("a", "result", "b", "a"),
                    link("b", "result", "a", "a"),
                    link("b", "result", "out", "r"),
                ],
                outputs=[sock("r", "float")],
            )
        }
    )
    assert errors(plan).count("node is part of a cycle") == 2


def test_unknown_node_type_in_required_set_is_an_error():
    plan = compile_(
        {
            "root": group(
                [node("x", "nope.nothing"), OUT],
                [link("x", "v", "out", "r")],
                outputs=[sock("r", "float")],
            )
        }
    )
    assert any("unknown node type" in e for e in errors(plan))


def test_root_group_input_is_a_workflow_parameter():
    plan = compile_(
        {
            "root": group(
                [IN, node("m", "math.math"), OUT],
                [link("in", "x", "m", "a"), link("m", "result", "out", "r")],
                inputs=[sock("x", "int", default=4)],
                outputs=[sock("r", "float")],
            )
        }
    )
    src = plan.nodes["m"].inputs["a"]
    assert (src.kind, src.socket, src.value, src.chain) == ("root_input", "x", 4, ("int", "float"))


def _adder_group():
    """Group: out.sum = in.a + in.b, plus an unused branch that must be pruned."""
    return group(
        [IN, node("add", "math.math"), node("waste", "math.math"), OUT],
        [
            link("in", "a", "add", "a"),
            link("in", "b", "add", "b"),
            link("add", "result", "out", "sum"),
            link("in", "a", "waste", "a"),
            link("waste", "result", "out", "other"),
        ],
        inputs=[sock("a", "float"), sock("b", "float", default=10.0)],
        outputs=[sock("sum", "float"), sock("other", "float")],
    )


def test_group_instance_is_flattened_and_pruned_inside():
    plan = compile_(
        {
            "root": group(
                [node("v", "input.value"), node("g", "core.group", group="adder"), OUT],
                [link("v", "value", "g", "a"), link("g", "sum", "out", "r")],
                outputs=[sock("r", "float")],
            ),
            "adder": _adder_group(),
        }
    )
    assert plan.ok, plan.issues
    # Only the branch feeding the used output runs; "waste" is pruned inside the group.
    assert sorted(plan.order) == ["g/add", "v"]
    add = plan.nodes["g/add"]
    assert add.inputs["a"].node == "v"
    # Unlinked instance input falls back to the interface default.
    assert add.inputs["b"].kind == "const" and add.inputs["b"].value == 10.0


def test_instance_values_override_interface_default():
    plan = compile_(
        {
            "root": group(
                [node("g", "core.group", group="adder", values={"b": 1.5}), OUT],
                [link("g", "sum", "out", "r")],
                outputs=[sock("r", "float")],
            ),
            "adder": _adder_group(),
        }
    )
    assert plan.nodes["g/add"].inputs["b"].value == 1.5


def test_nested_instances_have_path_ids():
    wrapper = group(
        [IN, node("inner", "core.group", group="adder"), OUT],
        [link("in", "x", "inner", "a"), link("inner", "sum", "out", "y")],
        inputs=[sock("x", "float")],
        outputs=[sock("y", "float")],
    )
    plan = compile_(
        {
            "root": group(
                [node("v", "input.value"), node("w", "core.group", group="wrapper"), OUT],
                [link("v", "value", "w", "x"), link("w", "y", "out", "r")],
                outputs=[sock("r", "float")],
            ),
            "wrapper": wrapper,
            "adder": _adder_group(),
        }
    )
    assert plan.ok, plan.issues
    assert sorted(plan.order) == ["v", "w/inner/add"]
    assert plan.nodes["w/inner/add"].inputs["a"].node == "v"


def test_two_instances_share_one_definition():
    plan = compile_(
        {
            "root": group(
                [
                    node("g1", "core.group", group="adder", values={"a": 1.0}),
                    node("g2", "core.group", group="adder", values={"a": 2.0}),
                    OUT,
                ],
                [link("g1", "sum", "out", "r1"), link("g2", "sum", "out", "r2")],
                outputs=[sock("r1", "float"), sock("r2", "float")],
            ),
            "adder": _adder_group(),
        }
    )
    assert sorted(plan.order) == ["g1/add", "g2/add"]
    assert plan.nodes["g1/add"].inputs["a"].value == 1.0
    assert plan.nodes["g2/add"].inputs["a"].value == 2.0


def test_recursive_group_is_an_error():
    plan = compile_(
        {
            "root": group(
                [node("g", "core.group", group="a"), OUT],
                [link("g", "y", "out", "r")],
                outputs=[sock("r", "float")],
            ),
            "a": group(
                [node("b", "core.group", group="b"), OUT],
                [link("b", "y", "out", "y")],
                outputs=[sock("y", "float")],
            ),
            "b": group(
                [node("a", "core.group", group="a"), OUT],
                [link("a", "y", "out", "y")],
                outputs=[sock("y", "float")],
            ),
        }
    )
    errs = errors(plan)
    # Named by the group's name, never its key (QA-60).
    assert errs.count("group “g” contains itself") >= 2 and "'a'" not in errs


def test_conversions_apply_at_each_boundary():
    # int -> group interface float -> string: Blender converts at each hop, giving "2.0".
    plan = compile_(
        {
            "root": group(
                [
                    node("i", "input.integer", values={"integer": 2}),
                    node("g", "core.group", group="pass"),
                    node("j", "text.join"),
                    OUT,
                ],
                [
                    link("i", "integer", "g", "x"),
                    link("g", "x", "j", "a"),
                    link("j", "string", "out", "r"),
                ],
                outputs=[sock("r", "string")],
            ),
            "pass": group(
                [IN, OUT],
                [link("in", "x", "out", "x")],
                inputs=[sock("x", "float")],
                outputs=[sock("x", "float")],
            ),
        }
    )
    assert plan.ok, plan.issues
    assert plan.nodes["j"].inputs["strings#0"].chain == ("int", "float", "float", "string")


def test_nesting_depth_is_unlimited():
    depth = 2000  # well past Python's default recursion limit
    groups = {
        "root": group(
            [node("g", "core.group", group="g0"), OUT],
            [link("g", "y", "out", "r")],
            outputs=[sock("r", "float")],
        )
    }
    for d in range(depth):
        inner = (
            [node("n", "core.group", group=f"g{d + 1}")]
            if d < depth - 1
            else [node("n", "input.value", values={"value": 7.0})]
        )
        out = "y" if d < depth - 1 else "value"
        groups[f"g{d}"] = group(
            [*inner, OUT], [link("n", out, "out", "y")], outputs=[sock("y", "float")]
        )
    plan = compile_(groups)
    assert plan.ok, plan.issues[:3]
    (only,) = plan.order
    assert only.count("/") == depth


def test_an_issue_sends_its_message_beside_its_english():
    """Compile issues are messages the editor translates (docs/architecture/i18n/README.md)."""
    plan = compile_(
        {
            "root": group(
                [node("x", "nope.nothing"), node("s", "input.string"), node("m", "math.math"), OUT],
                [
                    link("s", "string", "m", "a"),
                    link("x", "v", "m", "b"),
                    link("m", "result", "out", "r"),
                ],
                outputs=[sock("r", "float")],
            )
        }
    )
    sent = [i.to_dict() for i in plan.issues if i.severity == "error"]
    convert = next(i for i in sent if i["message"] == "cannot convert string to float")
    assert convert["said"] == {
        "id": "cannot convert {a} to {b}",
        "values": {"a": "string", "b": "float"},
    }
    unknown = next(i for i in sent if "unknown node type" in i["message"])
    assert unknown["said"]["values"] == {"type": "“nope.nothing”"}
    # Several errors are one message, "a; b", each translated in its place.
    joined = errors_in(sent)
    assert str(joined) == "; ".join(errors(plan))
    assert isinstance(joined, Message) and joined.key == "{error}; {more}"


def test_an_input_a_menu_leaves_unused_needn_t_be_linked():
    """Mesh Boolean's Mesh 1 is Difference's only
    (docs/graph/nodes/menus-and-panels.md#inputs-a-menu-uses)."""

    def boolean(operation):
        nodes = [
            node("c", "geometry.cube"),
            node("b", "geometry.mesh_boolean", properties={"operation": operation}),
            OUT,
        ]
        links = [link("c", "mesh", "b", "mesh_2"), link("b", "mesh", "out", "g")]
        return compile_({"root": group(nodes, links, outputs=[sock("g", "geometry")])})

    assert boolean("union").ok and boolean("intersect").ok
    assert errors(boolean("difference")) == ["input “Mesh 1” must be linked"]


def test_an_input_declared_with_no_value_needn_t_be_linked():
    """An input with no widget must be linked unless its node declares a default, None too:
    Update Layout's Page, null for a layout that flows (docs/graph/execution/running.md#pipeline).
    One declaring none still must be."""
    page = [{"id": "page", "name": "Page", "type": "json"}]
    nodes = [node("u", "layouts.update", values={"layout": "layout:x"}, items={"fields": page})]
    links = [link("u", "layout", "out", "r")]
    plan = compile_({"root": group([*nodes, OUT], links, outputs=[sock("r", "string")])})
    assert errors(plan) == []

    nodes = [node("j", "data.json_to_string"), OUT]
    links = [link("j", "string", "out", "r")]
    plan = compile_({"root": group(nodes, links, outputs=[sock("r", "string")])})
    assert errors(plan) == ["input “Value” must be linked"]
