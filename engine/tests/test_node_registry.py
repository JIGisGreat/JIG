"""Node descriptors, icons, the Add menu and its places, packs, field lists and unique names
(docs/graph/nodes/README.md)."""

from pathlib import Path

import pytest
from helpers import OUT, group, link, node, sock, workflow
from pydantic import ValidationError
from test_evaluation import registry

from jig import default_registry
from jig.compiler import compile_workflow


def test_descriptors_carry_icons_only_when_set():
    nodes = {n["id"]: n for n in registry().descriptor()["nodes"]}
    assert nodes["core.group"]["icon"] == "lucide:layers"
    assert nodes["text.special_character"]["icon"] == "lucide:pilcrow"
    assert "icon" not in nodes["math.math"]  # the editor uses its category's


def _menu_ids(entries):
    """Every node id in an Add menu descriptor, nested submenus included, in order."""
    out, stack = [], list(reversed(entries))
    while stack:
        e = stack.pop()
        if isinstance(e, str):
            out.append(e)
        elif e is not None:
            stack.extend(reversed(e["items"]))
    return out


def test_the_add_menu_places_every_built_in_node_once():
    d = default_registry().descriptor()
    ids = _menu_ids(d["menu"])
    # A zone is listed by its Input, which the editor places with its Output.
    outputs = [n["pair"] for n in d["nodes"] if n.get("zone")]
    # A legacy node, what another now does, is placed nowhere
    # (docs/graph/nodes/writing-nodes.md#shape).
    listed = [n["id"] for n in d["nodes"] if not n.get("legacy")]
    assert sorted(ids + outputs) == sorted(listed)
    assert any(n.get("legacy") for n in d["nodes"])
    # Eleven domains, by what they're for, no Other domain made up from categories.
    assert [e["label"] for e in d["menu"]] == [
        "Utilities",
        "Logic",
        "Data",
        "Documents",
        "Media",
        "3D",
        "AI",
        "Communication",
        "Containers",
        "Resources",
        "Design",
    ]
    ai = next(e for e in d["menu"] if e["label"] == "AI")
    assert [e["label"] for e in ai["items"]][3:7] == ["Agents", "Tools", "MCP", "Skills"]
    # A heading, then at most a subheading: no menu is deeper.
    for domain in d["menu"]:
        for heading in domain["items"]:
            assert isinstance(heading, dict), (domain["label"], heading)
            for e in heading["items"]:
                if isinstance(e, dict):
                    assert all(not isinstance(i, dict) for i in e["items"]), e["label"]


def test_a_node_the_menu_doesnt_place_is_listed_by_category():
    reg = default_registry()
    reg.menu = [("Input", ["input.value", "no.such_node"]), ("Empty", ["no.such_node", None])]
    menu = reg.menu_descriptor()
    assert menu[0] == {"label": "Input", "items": ["input.value"]}
    assert "Empty" not in [e["label"] for e in menu]
    # Everything else in a last Other domain, a heading per category.
    other = menu[-1]
    assert other["label"] == "Other" and len(menu) == 2
    text = next(e for e in other["items"] if e["label"] == "Text")
    assert text["items"][0] == "text.format"
    assert sorted(_menu_ids(menu)) == sorted(k for k, n in reg.nodes.items() if not n.legacy)


def test_every_pack_module_is_registered():
    # A module left out of its pack's MODULES would quietly lose its nodes.
    import importlib
    import pkgutil

    import jig.nodes
    from jig.nodes import BUILTIN_MODULES

    found = [
        importlib.import_module(m.name)
        for m in pkgutil.walk_packages(jig.nodes.__path__, "jig.nodes.")
        if not m.ispkg
    ]
    unlisted = [
        m.__name__
        for m in found
        if m not in BUILTIN_MODULES and any(hasattr(v, "__jig_spec__") for v in vars(m).values())
    ]
    assert unlisted == []


def test_node_packs_never_import_each_other():
    # What more than one pack needs is in nodes/common.py (engine/jig/nodes/CLAUDE.md).
    import ast

    root = Path(__file__).parent.parent / "jig" / "nodes"
    found = []
    for path in sorted(root.glob("*/*.py")):
        for stmt in ast.walk(ast.parse(path.read_text())):
            if isinstance(stmt, ast.ImportFrom) and stmt.level == 2 and stmt.module != "common":
                found.append(f"{path.relative_to(root)}: from ..{stmt.module or ''}")
    assert found == []


def test_every_node_and_every_input_a_model_fills_is_described():
    # A model sees a node tool only through its descriptions (docs/ai/tools/nodes-as-tools.md).
    from jig.agents import fillable

    reg = default_registry()
    found = []
    for spec in reg.nodes.values():
        if spec.kind != "node":
            continue
        if not (spec.description or "").strip():
            found.append(spec.id)
        fields = [f for lst in spec.items for f in lst.fields]
        for i in [*spec.inputs, *fields]:
            if i.secret or not fillable(reg.socket_type(spec, i, {})):
                continue
            if not (i.description or "").strip():
                found.append(f"{spec.id}.{i.id}")
    assert found == []


def test_a_field_list_offers_its_fields_and_refuses_others():
    # Update Task's Fields (docs/graph/nodes/item-lists.md#field-lists): each picked field a socket
    # with its own widget, and run getting them by id.
    reg = default_registry()
    update = next(n for n in reg.descriptor()["nodes"] if n["id"] == "tasks.update")
    (fields,) = update["items"]
    by_id = {f["id"]: f for f in fields["fields"]}
    assert by_id["due"]["subtype"] == "date" and by_id["assignee"]["suggest"] == "assignees"
    assert by_id["run"]["name"] == "Workflow" and by_id["priority"]["options"]
    picked = [
        {"id": "due", "name": "Due", "type": "string"},
        {"id": "colour", "name": "Colour", "type": "string"},
    ]
    wf = workflow(
        {
            "root": group(
                [
                    node(
                        "n", "tasks.update", items={"fields": picked}, values={"due": "2026-11-02"}
                    ),
                    OUT,
                ],
                [link("n", "task", "out", "r")],
                outputs=[sock("r", "json")],
            )
        }
    )
    plan = compile_workflow(wf, reg)
    assert [i.message for i in plan.issues] == ["Update Task has no field “colour”"]
    assert plan.nodes["n"].items == {"fields": [("due", "due"), ("colour", "colour")]}


def test_field_ids_must_not_clash_with_inputs():
    from jig.node import Input, Items, Node, Output
    from jig.node import node as declare
    from jig.registry import Registry, RegistryError

    @declare("test.clash", label="Clash")
    class Clash(Node):
        changes = Input("json", description="Changes")
        fields = Items(fields=[Input(str, id="changes", description="Again")])
        out = Output(str)

        def run(self, changes, fields) -> dict:
            return {"out": ""}

    with pytest.raises(RegistryError, match="field ids"):
        Registry().register(Clash)


def test_every_node_and_input_the_menu_and_places_name_is_registered():
    # A renamed node or input would quietly leave the Add menu (and drops) otherwise.
    from jig.nodes.menu import MENU, PLACES

    reg = default_registry()
    named, stack = [], list(MENU)
    while stack:
        e = stack.pop()
        if isinstance(e, str):
            named.append(e)
        elif e is not None:
            stack.extend(e[1])
    assert [i for i in named if i not in reg.nodes] == []
    for kind, p in PLACES.items():
        if p.node:
            inputs = {i.id for i in reg.nodes[p.node].inputs}
            assert set(p.inputs.values()) <= inputs, kind
    places = reg.descriptor()["places"]
    assert places["agent"] == {
        "menu": ["AI", "Agents"],
        "node": "chats.send_to_agent",
        "inputs": {"key": "agent"},
    }
    assert places["prompt"] == {"menu": ["Resources", "Prompts"]}
    # Each place's menu is a domain and a heading in it.
    menu = reg.descriptor()["menu"]
    for kind, p in places.items():
        if p["menu"]:
            domain = next(e for e in menu if e["label"] == p["menu"][0])
            assert any(h["label"] == p["menu"][1] for h in domain["items"]), kind


def test_a_place_whose_node_or_input_is_missing_places_nothing():
    from jig.registry import Place

    reg = default_registry()
    reg.places = {
        "gone": Place(node="no.such_node", inputs={"key": "x"}),
        "renamed": Place(node="file.load_folder", inputs={"path": "no_such_input"}),
    }
    assert reg.places_descriptor() == {"gone": {"menu": []}, "renamed": {"menu": []}}


def test_a_groups_icon_is_saved_only_when_set():
    groups = {
        "root": group([node("g", "core.group", group="inner")], []),
        "inner": {**group([], []), "icon": "lucide:bot", "icon_colour": "#ff8800"},
    }
    data = workflow(groups).dump()
    assert data["groups"]["inner"]["icon"] == "lucide:bot"
    assert data["groups"]["inner"]["icon_colour"] == "#ff8800"
    assert not {"icon", "icon_colour"} & set(data["groups"]["root"])
    # A colour goes into a style: only a theme colour's name or hex.
    with pytest.raises(ValidationError):
        workflow({**groups, "inner": {**groups["inner"], "icon_colour": "red; x: y"}})


def test_unique_names_keep_their_own_number_or_a_date():
    from jig.names import unique_name

    # Blender's rule for assets: any number after a dot is the name's own.
    assert unique_name("Cat", {"Cat"}) == "Cat.001"
    assert unique_name("Cat.7", {"Cat.7", "Cat.001"}) == "Cat.002"
    # Exact: only a number of Padding digits, so "2026" stays part of the name.
    assert unique_name("r-2026", {"r-2026"}, 3, "-", exact=True) == "r-2026-001"
    assert unique_name("r-0042", {"r-0042"}, 4, "-", exact=True) == "r-0001"
    assert unique_name("r", {"r"}, 2, " ") == "r 01"


def test_a_model_inputs_kind_follows_a_menu_of_model_kinds():
    """docs/graph/nodes/menus-and-panels.md#a-model-kind-from-a-menu: Model Connection's Model
    follows its Kind; the menu must be an enum input of model kinds, and the input a model input."""
    from jig.node import Input, Node, Output
    from jig.node import node as declare
    from jig.registry import Registry, RegistryError

    nodes = default_registry().descriptor()["nodes"]
    model = next(n for n in nodes if n["id"] == "ai.model_connection")["inputs"][0]
    assert model["id"] == "model" and model["subtype_by_menu"] == "kind"

    def bad(subject: str, menu: list[str]) -> type[Node]:
        @declare(f"test.kind_{subject}", label="Kind")
        class Kind(Node):
            m = Input(subject, subtype_by_menu="k", description="M")
            k = Input("enum", options=menu, description="K")
            out = Output(str)

            def run(self, m, k) -> dict:
                return {"out": ""}

        return Kind

    with pytest.raises(RegistryError, match="must be a model input"):
        Registry().register(bad("string", ["chat"]))
    with pytest.raises(RegistryError, match="aren't model kinds"):
        Registry().register(bad("model", ["chat", "sound"]))


def test_a_groups_panels_are_saved_only_when_it_has_them():
    # docs/graph/groups.md#panels: layout only, left out of a group with none.
    panel = {"id": "pa_1", "name": "Coat", "toggle": "si_on"}
    inputs = [{**sock("si_on", "bool"), "panel": "pa_1"}, sock("si_base", "float")]
    groups = {
        "root": group([node("g", "core.group", group="inner")], []),
        "inner": {
            **group([], [], inputs),
            "interface": {"inputs": inputs, "outputs": [], "panels": [panel]},
        },
    }
    data = workflow(groups).dump()
    inner = data["groups"]["inner"]["interface"]
    assert inner["panels"] == [{"id": "pa_1", "name": "Coat", "description": "", "toggle": "si_on"}]
    assert inner["inputs"][0]["panel"] == "pa_1" and "panel" not in inner["inputs"][1]
    assert "panels" not in data["groups"]["root"]["interface"]
