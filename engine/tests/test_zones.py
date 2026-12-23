"""Zones: Repeat and For Each, compiled (docs/graph/zones/README.md)."""

from helpers import OUT, group, link, node, sock
from test_agents import client, save
from test_compiler import compile_, errors

from jig import default_registry


def repeat(i: str = "ri", o: str = "ro", **kw) -> list[dict]:
    """A Repeat zone's pair with one state item, `s` (Float)."""
    state = [{"id": "s", "name": "Value", "type": "float"}]
    return [
        node(i, "logic.repeat_input", pair=o, **kw),
        node(o, "logic.repeat_output", items={"state": state}),
    ]


def for_each(i: str = "fi", o: str = "fo") -> list[dict]:
    """A For Each zone's pair with one result, `r` (Any)."""
    results = [{"id": "r", "name": "Result", "type": "any"}]
    return [
        node(i, "logic.for_each_input", pair=o),
        node(o, "logic.for_each_output", items={"results": results}),
    ]


def root(nodes: list, links: list, out: str = "ro", output: str = "s", t: str = "float"):
    """A workflow whose result is `out`'s `output`."""
    return {
        "root": group(
            [*nodes, OUT], [*links, link(out, output, "out", "x")], outputs=[sock("x", t)]
        )
    }


def test_a_repeat_zone_is_one_step_with_its_body_as_a_plan():
    plan = compile_(
        root(
            [
                *repeat(),
                node("start", "input.value", values={"value": 1.0}),
                node("step", "input.value", values={"value": 2.0}),
                node("add", "math.math"),
                node("unused", "math.math"),
            ],
            [
                link("start", "value", "ri", "s"),
                link("ri", "s", "add", "a"),
                link("step", "value", "add", "b"),
                link("ri", "s", "unused", "a"),
                link("add", "result", "ro", "s"),
            ],
        )
    )
    assert plan.ok, plan.issues
    # Outside the body, `step` runs once, before the zone; the zone is one step.
    assert sorted(plan.nodes) == ["ro", "start", "step"]
    assert plan.order.index("ro") > max(plan.order.index("start"), plan.order.index("step"))
    zone = plan.nodes["ro"]
    assert zone.zone is not None and zone.zone.input == "ri"
    assert zone.inputs["s"].node == "start" and zone.inputs["iterations"].value == 1
    assert zone.inputs["@step:value"].node == "step"
    assert zone.items == {"state": [("s", "Value")]}
    assert zone.outputs == {"s": "float"}
    # The body is pruned per pass: `unused` is linked from the Input but feeds nothing.
    body = zone.zone.body
    assert body.order == ["add"] and body.roots == ["add"]
    assert body.outputs["s"].node == "add"
    assert body.outputs["continue"].value is True
    assert body.nodes["add"].inputs["a"].node == "ri"


def test_a_for_each_zone_gathers_results_and_gives_element_and_index():
    plan = compile_(
        root(
            [
                *for_each(),
                node("list", "data.parse_list"),
                node("double", "math.math"),
            ],
            [
                link("list", "list", "fi", "list"),
                link("fi", "index", "double", "a"),
                link("double", "result", "fo", "r"),
            ],
            out="fo",
            output="r",
            t="json",
        )
    )
    assert plan.ok, plan.issues
    zone = plan.nodes["fo"]
    assert zone.outputs == {"r": "json"}
    assert set(zone.inputs) == {"list", "at_once"}
    assert zone.zone is not None and list(zone.zone.body.nodes) == ["double"]


def test_what_feeds_the_output_from_outside_is_the_same_each_pass():
    plan = compile_(
        root(
            [*repeat(), node("v", "input.value")],
            [link("v", "value", "ro", "s")],
        )
    )
    assert plan.ok, plan.issues
    zone = plan.nodes["ro"].zone
    assert zone is not None and not zone.body.nodes and zone.body.roots == []
    assert plan.nodes["ro"].inputs["@v:value"].node == "v"


def test_a_zone_inside_another_is_a_step_of_its_body():
    plan = compile_(
        root(
            [
                *repeat(),
                *for_each(),
                node("list", "data.parse_list"),
                node("outside", "input.value"),
                node("add", "math.math"),
                node("first", "data.list_length"),
            ],
            [
                link("list", "list", "fi", "list"),
                link("ri", "s", "add", "a"),  # the outer pass's value, in the inner body
                link("fi", "index", "add", "b"),
                link("outside", "value", "add", "clamp"),
                link("add", "result", "fo", "r"),
                link("fo", "r", "first", "list"),
                link("first", "length", "ro", "s"),
            ],
        )
    )
    assert plan.ok, plan.issues
    assert sorted(plan.nodes) == ["list", "outside", "ro"]
    outer = plan.nodes["ro"]
    assert outer.zone is not None
    assert sorted(outer.zone.body.nodes) == ["first", "fo"]
    inner = outer.zone.body.nodes["fo"]
    assert inner.zone is not None and list(inner.zone.body.nodes) == ["add"]
    # What the inner body takes from outside: the outer pass's value and a node outside both,
    # which the outer zone takes too; not the outer Input's, which its passes give.
    assert set(inner.inputs) == {"list", "at_once", "@ri:s", "@outside:value"}
    assert set(outer.inputs) == {"iterations", "s", "@outside:value", "@list:list"}


def test_zones_in_a_group_are_flattened_and_an_instance_in_a_body_is_in_it():
    plan = compile_(
        {
            **root(
                [*repeat(), node("g", "core.group", group="inner")],
                [link("ri", "s", "g", "a"), link("g", "y", "ro", "s")],
            ),
            "inner": group(
                [
                    node("in", "core.group_input"),
                    node("m", "math.math"),
                    *repeat("zi", "zo"),
                    OUT,
                ],
                [
                    link("in", "a", "zi", "s"),
                    link("zi", "s", "m", "a"),
                    link("m", "result", "zo", "s"),
                    link("zo", "s", "out", "y"),
                ],
                inputs=[sock("a", "float")],
                outputs=[sock("y", "float")],
            ),
        }
    )
    assert plan.ok, plan.issues
    outer = plan.nodes["ro"].zone
    assert outer is not None and list(outer.body.nodes) == ["g/zo"]
    inner = outer.body.nodes["g/zo"]
    assert inner.zone is not None and inner.zone.input == "g/zi"
    assert list(inner.zone.body.nodes) == ["g/m"]
    assert inner.inputs["s"].node == "ri"


def test_a_slow_node_in_a_body_makes_the_run_slow():
    plan = compile_(
        root(
            [*repeat(), node("zip", "file.compress")],
            [link("ri", "s", "zip", "name"), link("zip", "path", "ro", "s")],
        )
    )
    assert plan.nodes["ro"].zone is not None
    assert "zip" not in plan.nodes and plan.slow


def test_a_workflow_tool_s_side_effects_count_those_in_a_zone_s_body(tmp_path):
    results = [{"id": "r", "name": "Result", "type": "any"}]
    nodes = [
        node("fi", "logic.for_each_input", pair="fo", values={"list": ["a", "b"]}),
        node("fo", "logic.for_each_output", items={"results": results}),
        node("save", "file.save_text"),
        OUT,
    ]
    links = [
        link("fi", "element", "save", "text"),
        link("save", "text", "fo", "r"),
        link("fo", "r", "out", "r"),
    ]
    with client(tmp_path) as c:
        root = group(nodes, links, outputs=[sock("r", "any")])
        save(c, {"id": "saves", "name": "Saves", "root": "root", "groups": {"root": root}})
        found = c.post(
            "/api/tools", json={"tools": [{"kind": "workflow", "ref": "lib:saves:root"}]}
        ).json()["tools"]
        assert found[0]["side_effects"] == ["Writes a file"]


def test_a_muted_zone_gives_what_no_pass_gives():
    links = [
        link("v", "value", "ri", "s"),
        link("ri", "s", "m", "a"),
        link("m", "result", "ro", "s"),
    ]
    nodes = [node("v", "input.value"), node("m", "math.math")]
    plan = compile_(root([*repeat(mute=True), *nodes], links))
    assert plan.ok, plan.issues
    assert sorted(plan.nodes) == ["v"] and plan.outputs["x"].node == "v"
    plan = compile_(
        root(
            [node("fi", "logic.for_each_input", pair="fo", mute=True), for_each()[1]],
            [],
            out="fo",
            output="r",
            t="json",
        )
    )
    assert plan.ok, plan.issues
    assert not plan.nodes and plan.outputs["x"].value == []


def test_a_pair_must_be_whole():
    lone_in = compile_(root([node("ri", "logic.repeat_input")], [], out="ri", output="iteration"))
    assert "Repeat Input has no Repeat Output to pair with" in errors(lone_in)
    lone_out = compile_(root([repeat()[1]], []))
    assert "Repeat Output has no Repeat Input paired with it" in errors(lone_out)
    two = compile_(root([*repeat(), node("ri2", "logic.repeat_input", pair="ro")], []))
    assert errors(two) == []  # the second Input isn't run, so it doesn't stop the run
    two = compile_(
        root(
            [*repeat(), node("ri2", "logic.repeat_input", pair="ro"), node("m", "math.math")],
            [link("ri2", "iteration", "m", "a"), link("m", "result", "ro", "s")],
        )
    )
    assert "Repeat Output already has a Repeat Input" in errors(two)


def test_a_link_out_of_a_body_is_an_error():
    plan = compile_(
        {
            "root": group(
                [*repeat(), node("m", "math.math"), OUT],
                [
                    link("ri", "s", "m", "a"),
                    link("m", "result", "ro", "s"),
                    link("m", "result", "out", "leak"),
                    link("ro", "s", "out", "x"),
                ],
                outputs=[sock("x", "float"), sock("leak", "float")],
            )
        }
    )
    assert any("a link leaves a zone's body" in e for e in errors(plan))
    issue = next(i for i in plan.issues if "leaves" in i.message)
    assert (issue.node, issue.socket) == ("out", "leak")


def test_zones_each_partly_inside_the_other_are_an_error():
    plan = compile_(
        root(
            [*repeat(), *repeat("ri2", "ro2"), node("m", "math.math"), node("add", "math.math")],
            [
                link("ri", "s", "m", "a"),
                link("ri2", "s", "m", "b"),
                link("m", "result", "ro", "s"),
                link("m", "result", "ro2", "s"),
                link("ro", "s", "add", "a"),
                link("ro2", "s", "add", "b"),
            ],
            out="add",
            output="result",
        )
    )
    overlap = "Repeat Output's zone and another are each partly inside the other"
    assert errors(plan).count(overlap) == 2
    assert "Math is in two zones, neither inside the other" in errors(plan)


def test_a_link_back_into_a_zone_is_an_error():
    plan = compile_(
        root(
            [*repeat(), node("m", "math.math")],
            [
                link("ri", "s", "m", "a"),
                link("m", "result", "ri", "iterations"),
                link("m", "result", "ro", "s"),
            ],
        )
    )
    assert "a link goes back into the zone from its body or its Output" in errors(plan)


def test_nested_zones_are_unlimited():
    depth = 2000  # zones inside zones, compiled with loops and stacks, never recursion
    nodes = [OUT, node("v", "input.value")]
    links = [link("v", "value", "i0", "s"), link("o0", "s", "out", "x")]
    for d in range(depth):
        nodes += repeat(f"i{d}", f"o{d}")
        if d + 1 < depth:
            links += [link(f"i{d}", "s", f"i{d + 1}", "s"), link(f"o{d + 1}", "s", f"o{d}", "s")]
        else:
            links.append(link(f"i{d}", "s", f"o{d}", "s"))
    plan = compile_({"root": group(nodes, links, outputs=[sock("x", "float")])})
    assert plan.ok, plan.issues[:3]
    step, n = plan.nodes["o0"], 1
    while step.zone is not None and step.zone.body.nodes:
        (step,) = step.zone.body.nodes.values()
        n += 1
    assert n == depth


def test_the_add_menu_lists_a_zone_by_its_input_named_for_the_zone():
    d = default_registry().descriptor()
    zones = {n["id"]: (n["zone"], n["pair"]) for n in d["nodes"] if n.get("zone")}
    assert zones == {
        "logic.repeat_input": ("Repeat Zone", "logic.repeat_output"),
        "logic.for_each_input": ("For Each Zone", "logic.for_each_output"),
        "logic.state_input": ("State Zone", "logic.state_output"),
    }
    assert [n["id"] for n in d["nodes"] if n.get("keeps")] == ["logic.state_output"]
    listed, menus = [], list(d["menu"])
    while menus:
        e = menus.pop()
        if isinstance(e, str):
            listed.append(e)
        elif e is not None:
            menus.extend(e["items"])
    assert {"logic.repeat_input", "logic.for_each_input", "logic.state_input"} <= set(listed)
    assert not {o for _, o in zones.values()} & set(listed)
