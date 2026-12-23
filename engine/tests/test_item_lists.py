"""Item lists (docs/graph/nodes/item-lists.md): Format String, Index Switch, Menu Switch and Wait
For."""

import asyncio

import pytest
from helpers import IN, OUT, SETTINGS, group, items, link, node, run_root, sock, workflow

from jig import default_registry
from jig.compiler import compile_workflow
from jig.context import RunEnv
from jig.executor import Executor, NodeError


def test_format_string_fills_items_by_name(tmp_path):
    out, _ = run_root(
        [
            node("v", "input.value", values={"value": 3.14159}),
            node(
                "f",
                "text.format",
                values={"format": "{who} owes {amount:.2f}", "it_who": "Sam"},
                items=items(("it_who", "who", "string"), ("it_amt", "amount", "float")),
            ),
        ],
        [link("v", "value", "f", "it_amt"), link("f", "string", "out", "s")],
        [sock("s", "string")],
        tmp_path,
    )
    assert out == {"s": "Sam owes 3.14"}


def test_format_string_writes_lists_and_objects_as_json(tmp_path):
    data = node(
        "d",
        "data.parse_json",
        values={"string": '{"user": {"name": "Zoë", "tags": ["a"]}, "x": null}'},
    )
    out, _ = run_root(
        [
            data,
            node(
                "f",
                "text.format",
                values={"format": "{d} | {d[user][name]} | {d[user][tags]:>8} | {d[x]}"},
                items=items(("it_d", "d", "json")),
            ),
        ],
        [link("d", "value", "f", "it_d"), link("f", "string", "out", "s")],
        [sock("s", "string")],
        tmp_path,
    )
    whole = '{"user": {"name": "Zoë", "tags": ["a"]}, "x": null}'
    assert out == {"s": f'{whole} | Zoë |    ["a"] | null'}


def test_format_string_names_missing_placeholder(tmp_path):
    with pytest.raises(NodeError, match="no input named 'nope'"):
        run_root(
            [node("f", "text.format", values={"format": "{nope}"})],
            [link("f", "string", "out", "s")],
            [sock("s", "string")],
            tmp_path,
        )
    # A placeholder that isn't a name says so, as a prompt's does.
    with pytest.raises(NodeError, match="isn't a variable"):
        run_root(
            [node("f", "text.format", values={"format": "{} and {0}"})],
            [link("f", "string", "out", "s")],
            [sock("s", "string")],
            tmp_path,
        )


def test_item_lists_are_validated():
    f = node(
        "f",
        "text.format",
        items=items(("a", "x", "string"), ("b", "x", "string"), ("c", "y", "image")),
    )
    plan = compile_workflow(
        workflow(
            {
                "root": group(
                    [f, OUT], [link("f", "string", "out", "s")], outputs=[sock("s", "string")]
                )
            }
        ),
        default_registry(),
    )
    messages = [i.message for i in plan.issues]
    assert "two items are named “x”" in messages
    assert "y: type “image” is not allowed" in messages


def test_items_in_descriptor():
    d = next(n for n in default_registry().descriptor()["nodes"] if n["id"] == "text.format")
    assert d["items"][0]["id"] == "items" and "float" in d["items"][0]["types"]


def index_switch(tmp_path, index, data_type="float", stored="float", **values):
    """Index Switch over three items, named and typed however they were saved."""
    out, _ = run_root(
        [
            node(
                "s",
                "logic.index_switch",
                properties={"data_type": data_type},
                items=items(("a", "x", stored), ("b", "x", stored), ("c", "7", stored)),
                values={"index": index, **values},
            )
        ],
        [link("s", "output", "out", "o")],
        [sock("o", data_type)],
        tmp_path,
    )
    return out["o"]


@pytest.mark.parametrize(("index", "expected"), [(0, 1.5), (2, 3.5), (3, 0.0), (-1, 0.0)])
def test_index_switch_picks_an_item_by_its_place(tmp_path, index, expected):
    """Items are numbered by place, whatever their saved names; an index with no item gives the
    type's default, as Blender's."""
    assert index_switch(tmp_path, index, a=1.5, b=2.5, c=3.5) == expected


def test_index_switch_s_items_take_its_type(tmp_path):
    """Every item has the Type property's type, whatever type it was saved with."""
    assert index_switch(tmp_path, 1, "string", a="first", b="second") == "second"
    assert index_switch(tmp_path, 5, "colour", a="#000000ff") == "#ffffffff"
    assert index_switch(tmp_path, 5, "vector3") == [0.0, 0.0, 0.0]


def wait_for_a_save(tmp_path, if_exists="overwrite"):
    """File Info on a path Wait For passes on once Save Text, linked only into After, is done."""
    return run_root(
        [
            node(
                "save",
                "file.save_text",
                values={"text": "Hi", "file": "x.txt", "if_exists": if_exists},
            ),
            node("wait", "logic.wait_for", values={"value": "x.txt"}),
            node("info", "file.info"),
        ],
        [
            link("save", "path", "wait", "after"),
            link("wait", "value", "info", "path"),
            link("info", "exists", "out", "exists"),
        ],
        [sock("exists", "bool")],
        tmp_path,
    )


def test_wait_for_passes_its_value_on_after_the_steps_linked_to_it(tmp_path):
    """No value connects the save to File Info, so only Wait For puts them in order (B34)."""
    out, _ = wait_for_a_save(tmp_path)
    assert out == {"exists": True}
    # A step After waits for that fails stops it, so what's linked from it doesn't run.
    with pytest.raises(NodeError, match="x.txt"):
        wait_for_a_save(tmp_path, if_exists="error")


def test_numbered_and_typed_item_lists_in_the_descriptor():
    d = next(n for n in default_registry().descriptor()["nodes"] if n["id"] == "logic.index_switch")
    lst = d["items"][0]
    assert (lst["type_from"], lst["numbered"], lst["start"]) == ("data_type", True, 2)
    assert lst["types"] == [o["value"] for o in d["properties"][0]["options"]]
    assert lst["default_type"] == "float"


def test_numbered_and_typed_item_lists_are_checked_as_they_register():
    from jig.node import Input, Items, Node, Output, Property, TypeFrom, node
    from jig.registry import Registry, RegistryError

    @node("t.numbered_fields")
    class Fields(Node):
        items = Items(fields=[Input(str, id="f")], numbered=True)
        out = Output(str)

        def run(self, items):
            return {}

    @node("t.typed_by_text")
    class ByText(Node):
        mode = Property(options=["first", "second"], default="first")
        items = Items(types=TypeFrom("mode"))
        out = Output(str)

        def run(self, mode, items):
            return {}

    for cls, says in [(Fields, "is numbered"), (ByText, "options are socket types")]:
        with pytest.raises(RegistryError, match=says):
            Registry().register(cls)


def test_an_index_switch_tool_s_items_take_its_type():
    from jig.agents import ToolEntry, node_tool

    reg = default_registry()
    entry = ToolEntry.model_validate(
        {
            "kind": "node",
            "ref": "logic.index_switch",
            "properties": {"data_type": "string"},
            "items": items(("a", "0", "float"), ("b", "1", "float")),
        }
    )
    params = node_tool(reg.nodes["logic.index_switch"], reg, entry).schema()["function"]
    # A model sees the items by their places.
    assert params["parameters"]["properties"]["1"]["type"] == "string"


MENU_ITEMS = items(("a", "Fast", "float"), ("b", "Slow", "float"), ("c", "Off", "float"))


def menu_switch_plan(values, data_type="float", menu_input=False, its=MENU_ITEMS):
    """Menu Switch over Fast, Slow and Off, its Menu set or taken from a workflow input."""
    ms = node(
        "s", "logic.menu_switch", properties={"data_type": data_type}, values=values, items=its
    )
    links = [link("s", "output", "out", "o")]
    if menu_input:
        links.append(link("in", "m", "s", "menu"))
    root = group([IN, ms, OUT], links, inputs=[sock("m", "enum")], outputs=[sock("o", data_type)])
    return compile_workflow(workflow({"root": root}), default_registry())


def run_plan(plan, tmp_path, inputs=None):
    assert plan.ok, plan.issues
    env = RunEnv(files=tmp_path / "f", settings=SETTINGS, tmp_root=tmp_path / "t")
    return asyncio.run(Executor(plan, lambda e: None, inputs, env).run())["o"]


@pytest.mark.parametrize(
    ("menu", "expected"), [("b", 2.0), ("c", 3.0), ("Slow", 2.0), ("Off", 3.0), (None, 1.0)]
)
def test_menu_switch_picks_an_item_by_its_id_or_name(tmp_path, menu, expected):
    """Menu's options are the items, saved by id and taken by name too; with none chosen, it's
    the first, as Blender's."""
    values = {"a": 1.0, "b": 2.0, "c": 3.0, **({"menu": menu} if menu else {})}
    assert run_plan(menu_switch_plan(values), tmp_path) == expected


def test_menu_switch_s_menu_is_checked_against_its_items(tmp_path):
    plan = menu_switch_plan({"menu": "Medium"})
    assert [i.message for i in plan.issues] == ["Menu: “Medium” is not one of its options"]
    # Linked, as a workflow input exposes it, a value is checked as the node runs.
    plan = menu_switch_plan({"b": 2.0}, menu_input=True)
    assert run_plan(plan, tmp_path, {"m": "Slow"}) == 2.0
    assert run_plan(plan, tmp_path, {"m": "b"}) == 2.0
    with pytest.raises(NodeError, match="“Medium” is not one of its options"):
        run_plan(plan, tmp_path, {"m": "Medium"})


def test_a_menu_switch_with_no_items_gives_the_type_s_default(tmp_path):
    plan = menu_switch_plan({}, "string", its={"items": []})
    assert run_plan(plan, tmp_path) == ""


def test_menu_item_lists_in_the_descriptor():
    d = next(n for n in default_registry().descriptor()["nodes"] if n["id"] == "logic.menu_switch")
    lst = d["items"][0]
    assert (lst["menu"], lst["start"], lst["type_from"]) == ("menu", ["A", "B"], "data_type")
    assert "numbered" not in lst


def test_menu_item_lists_are_checked_as_they_register():
    from jig.node import Input, Items, Node, Output, node
    from jig.registry import Registry, RegistryError

    @node("t.menu_with_options")
    class Options(Node):
        menu = Input("enum", options=["x"])
        items = Items(types=[str], menu="menu")
        out = Output(str)

        def run(self, menu, items):
            return {}

    @node("t.numbered_menu")
    class Numbered(Node):
        menu = Input("enum")
        items = Items(types=[str], menu="menu", numbered=True)
        out = Output(str)

        def run(self, menu, items):
            return {}

    @node("t.no_menu")
    class NoMenu(Node):
        items = Items(types=[str], menu="nope")
        out = Output(str)

        def run(self, items):
            return {}

    for cls, says in [(Options, "no options"), (Numbered, "named by hand"), (NoMenu, "no options")]:
        with pytest.raises(RegistryError, match=says):
            Registry().register(cls)


def test_a_menu_switch_s_items_are_its_menu_for_a_model_and_a_workflow_input():
    from jig.agents import ToolEntry, input_hints, node_tool

    reg = default_registry()
    entry = ToolEntry.model_validate(
        {
            "kind": "node",
            "ref": "logic.menu_switch",
            "set": {"a": 1, "b": 2, "c": 3},
            "items": MENU_ITEMS,
        }
    )
    tool = node_tool(reg.nodes["logic.menu_switch"], reg, entry)
    menu = tool.schema()["function"]["parameters"]["properties"]["menu"]
    assert (menu["enum"], menu["default"]) == (["Fast", "Slow", "Off"], "Fast")
    assert "menu" not in tool.schema()["function"]["parameters"].get("required", [])

    plan_wf = workflow(
        {
            "root": group(
                [IN, node("s", "logic.menu_switch", items=MENU_ITEMS), OUT],
                [link("in", "m", "s", "menu"), link("s", "output", "out", "o")],
                inputs=[sock("m", "enum")],
                outputs=[sock("o", "float")],
            )
        }
    )
    options = input_hints(plan_wf, reg)["m"]["options"]
    assert [(o["value"], o["label"]) for o in options] == [
        ("a", "Fast"),
        ("b", "Slow"),
        ("c", "Off"),
    ]
