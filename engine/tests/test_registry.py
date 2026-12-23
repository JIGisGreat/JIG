import pytest

from jig import (
    Input,
    Items,
    Node,
    Output,
    Property,
    Registry,
    RegistryError,
    TypeFrom,
    default_registry,
    node,
)


def _node_desc(reg: Registry, node_id: str) -> dict:
    return next(n for n in reg.descriptor()["nodes"] if n["id"] == node_id)


def test_builtin_registry_loads():
    reg = default_registry()
    desc = reg.descriptor()
    ids = [n["id"] for n in desc["nodes"]]
    assert "core.group_input" in ids and "core.group_output" in ids
    assert len(ids) == len(set(ids))
    assert {t["id"] for t in desc["types"]} >= {"float", "int", "bool", "string", "enum", "any"}


def test_every_builtin_input_type_is_known():
    desc = default_registry().descriptor()
    type_ids = {t["id"] for t in desc["types"]}
    for n in desc["nodes"]:
        for sock in [*n["inputs"], *n["outputs"]]:
            assert sock["type"] in type_ids or sock.get("type_from")


def test_declaration_order_is_kept():
    reg = default_registry()
    assert [i["id"] for i in _node_desc(reg, "math.math")["inputs"]] == [
        "operation",
        "a",
        "b",
        "clamp",
    ]


def test_defaults_are_filled_from_type_and_options():
    @node("t.defaults")
    class Defaults(Node):
        f = Input(float)
        s = Input(str)
        e = Input("enum", options=["x", "y"])
        out = Output(float)

        def run(self, **kw):
            return {}

    reg = Registry()
    reg.register(Defaults)
    inputs = {i["id"]: i for i in _node_desc(reg, "t.defaults")["inputs"]}
    assert inputs["f"]["default"] == 0.0
    assert inputs["s"]["default"] == ""
    assert inputs["e"]["default"] == "x"
    assert inputs["e"]["options"] == [{"value": "x", "label": "X"}, {"value": "y", "label": "Y"}]


def test_type_from_property():
    reg = default_registry()
    switch = _node_desc(reg, "logic.switch")
    assert switch["properties"][0]["id"] == "data_type"
    assert switch["outputs"][0] == {
        "id": "output",
        "name": "Output",
        "type": None,
        "type_from": "data_type",
        "field": "dependent",
    }


def _register(cls):
    Registry().register(cls)


def test_items_can_follow_a_text_inputs_placeholders_or_a_prompts_variables():
    """Format String's sockets follow its text (b753), Fill Prompt's its prompt's variables
    (79e3): the list names the input and how it's read."""
    reg = default_registry()
    lists = _node_desc(reg, "text.format")["items"] + _node_desc(reg, "prompts.fill")["items"]
    assert [(lst["follows"], lst["reads"]) for lst in lists] == [
        ("format", "placeholders"),
        ("prompt", "prompt"),
    ]

    @node("t.follows_number")
    class Bad(Node):
        count = Input(int)
        items = Items(types=["string"], follows="count")

        def run(self, count, items):
            return {}

    with pytest.raises(RegistryError, match="not a text input"):
        _register(Bad)


def test_rejects_undecorated_class():
    class Plain:
        pass

    with pytest.raises(RegistryError, match="not decorated"):
        _register(Plain)


def test_rejects_duplicate_node_id():
    @node("t.dup")
    class A(Node):
        def run(self):
            return {}

    reg = Registry()
    reg.register(A)
    with pytest.raises(RegistryError, match="duplicate"):
        reg.register(A)


def test_rejects_missing_run():
    @node("t.norun")
    class NoRun(Node):
        x = Input(float)

    with pytest.raises(RegistryError, match="run"):
        _register(NoRun)


def test_special_kinds_need_no_run():
    @node("t.out", kind="group_output")
    class Out(Node):
        pass

    _register(Out)


@pytest.mark.parametrize(
    "decl, match",
    [
        (lambda: Input(float, default="nope"), "does not match"),
        (lambda: Input(float, default=True), "does not match"),
        (lambda: Input("enum", options=["a"], default="b"), "not one of its options"),
        (lambda: Input("enum"), "needs options"),
        (lambda: Input(float, min=2, max=1), "min > max"),
        (lambda: Input("nonsense"), "unknown socket type"),
        (lambda: Input(TypeFrom("missing")), "unknown property"),
        (lambda: Input(int, subtype="file_path"), "only a text input"),
        (lambda: Input(str, subtype="factor"), "only a number input"),
        (lambda: Input(float, subtype="factor", min=0.0), "needs a lower and an upper bound"),
        (lambda: Input(str, subtype="file_path", folder="nowhere"), "folder must be"),
        (lambda: Input(str, picture="any"), "must be a file_path"),
    ],
)
def test_rejects_bad_inputs(decl, match):
    cls = type("Bad", (), {"x": decl(), "run": lambda self, **kw: {}})
    vars(cls)["x"].__set_name__(cls, "x")
    with pytest.raises(RegistryError, match=match):
        _register(node("t.bad")(cls))


def test_path_inputs_say_so():
    """Blender's FILE_PATH and DIR_PATH (docs/graph/nodes/input-widgets.md#paths): Load File's File
    fills its Folder too."""
    inputs = {i["id"]: i for i in _node_desc(default_registry(), "file.load")["inputs"]}
    assert inputs["folder"]["subtype"] == "dir_path" and "folder" not in inputs["folder"]
    assert inputs["file"]["subtype"] == "file_path" and inputs["file"]["folder"] == "folder"
    assert "picture" not in inputs["file"]


def test_picture_paths_say_so():
    """A picture's path offers the image resources too: any picture for Load Image, one a place
    shows for an agent's; an image resource dropped on a node editor is a Load Image."""
    reg = default_registry()
    for node_id, picture in [("image.load", "any"), ("agents.set_picture", "shown")]:
        path = next(i for i in _node_desc(reg, node_id)["inputs"] if i["id"] == "path")
        assert (path["subtype"], path["picture"]) == ("file_path", picture)
    image = reg.descriptor()["places"]["image"]
    assert image == {"menu": [], "node": "image.load", "inputs": {"key": "path"}}


def test_a_group_input_linked_to_a_picture_path_takes_a_picture():
    from helpers import IN, OUT, group, link, node, sock, workflow

    from jig.agents import input_hints

    wf = workflow(
        {
            "root": group(
                [IN, node("load", "image.load"), OUT],
                [link("in", "p", "load", "path"), link("load", "width", "out", "w")],
                inputs=[sock("p", "string")],
                outputs=[sock("w", "int")],
            )
        }
    )
    assert input_hints(wf, default_registry())["p"] == {"subtype": "file_path", "picture": "any"}


def test_factors_say_so():
    """Blender's FACTOR, PERCENTAGE and PIXEL (docs/graph/nodes/input-widgets.md#factors): drawn as
    a slider, as the picture nodes' Dim and Blur are, the window's backgrounds' too."""
    inputs = {i["id"]: i for i in _node_desc(default_registry(), "math.random_value")["inputs"]}
    assert inputs["probability"]["subtype"] == "factor"
    assert "subtype" not in inputs["seed"]
    for picture in ("chats.set_picture", "agents.set_picture"):
        inputs = {i["id"]: i for i in _node_desc(default_registry(), picture)["inputs"]}
        assert (inputs["dim"]["subtype"], inputs["blur"]["subtype"]) == ("percentage", "pixel")


def test_inputs_say_which_menu_values_use_them():
    """Blender's usage_by_menu (docs/graph/nodes/menus-and-panels.md#inputs-a-menu-uses): Save
    Text's Delimiter and Padding are Number's, its Separator Append's and Prepend's."""
    inputs = {i["id"]: i for i in _node_desc(default_registry(), "file.save_text")["inputs"]}
    assert inputs["padding"]["usage_by_menu"] == {"menu": "if_exists", "values": ["number"]}
    assert inputs["separator"]["usage_by_menu"]["values"] == ["append", "prepend"]
    assert "usage_by_menu" not in inputs["text"]


@pytest.mark.parametrize(
    "node_id, input_id, menu, uses, not_used",
    [
        ("data.get_list_item", "list", "format", "list", "markdown"),
        ("data.get_list_item", "text", "format", "markdown", "list"),
        ("data.filter_rows", "value", "operation", "equal", "empty"),
        ("data.filter_rows", "ignore_case", "operation", "equal", "empty"),
        ("utility.date_math", "amount", "operation", "add", "start_of"),
    ],
)
def test_nodes_hide_the_inputs_their_menus_dont_use(node_id, input_id, menu, uses, not_used):
    """The menus the browser suite's Save Text test stands for: each input is shown for the
    values that use it."""
    inputs = {i["id"]: i for i in _node_desc(default_registry(), node_id)["inputs"]}
    usage = inputs[input_id]["usage_by_menu"]
    assert usage["menu"] == menu and uses in usage["values"] and not_used not in usage["values"]


def test_compare_takes_text_as_blenders_does():
    """Compare's Data Type (E138): Float's A and B, or String's, each pair shown for its type, and
    String offering only Equal and Not Equal
    (docs/graph/nodes/menus-and-panels.md#options-a-menu-offers)."""
    desc = _node_desc(default_registry(), "logic.compare")
    assert desc["properties"][0]["id"] == "data_type"
    assert desc["properties"][0]["default"] == "float"
    inputs = {i["id"]: i for i in desc["inputs"]}
    assert inputs["a"]["usage_by_menu"] == {"menu": "data_type", "values": ["float"]}
    assert inputs["b_string"]["usage_by_menu"] == {"menu": "data_type", "values": ["string"]}
    assert inputs["b_string"]["type"] == "string" and inputs["b_string"]["name"] == "B"
    offered = inputs["operation"]["options_by_menu"]
    assert offered == {"menu": "data_type", "options": {"string": ["equal", "not_equal"]}}


@pytest.mark.parametrize(
    "offered, match",
    [
        (("nope", {"a": ["x"]}), "must be menus"),
        (("mode", {"z": ["x"]}), "don't have"),
        (("mode", {"a": ["q"]}), "don't have"),
    ],
)
def test_rejects_options_offered_by_an_unknown_menu_or_value(offered, match):
    @node("t.badoffer")
    class BadOffer(Node):
        mode = Property(options=["a", "b"])
        op = Input("enum", options=["x", "y"], options_by_menu=offered)

        def run(self, **kw):
            return {}

    with pytest.raises(RegistryError, match=match):
        _register(BadOffer)


def test_set_json_values_type_types_its_new_value():
    inputs = {i["id"]: i for i in _node_desc(default_registry(), "data.set_json_value")["inputs"]}
    assert inputs["new_value"]["type_from"] == "data_type"


@pytest.mark.parametrize(
    "usage, match",
    [(("nope", "a"), "must be an enum input"), (("mode", ["a", "z"]), "doesn't have")],
)
def test_rejects_usage_by_an_unknown_menu_or_value(usage, match):
    @node("t.badusage")
    class BadUsage(Node):
        mode = Input("enum", options=["a", "b"])
        x = Input(float, usage_by_menu=usage)

        def run(self, **kw):
            return {}

    with pytest.raises(RegistryError, match=match):
        _register(BadUsage)


def test_rejects_property_with_non_type_options_driving_sockets():
    @node("t.badprop")
    class BadProp(Node):
        mode = Property(options=["fast", "slow"])
        out = Output(TypeFrom("mode"))

        def run(self, **kw):
            return {}

    with pytest.raises(RegistryError, match="non-type options"):
        _register(BadProp)


def test_rejects_duplicate_socket_ids():
    @node("t.dupsock")
    class DupSock(Node):
        a = Input(float, id="x")
        b = Input(float, id="x")

        def run(self, **kw):
            return {}

    with pytest.raises(RegistryError, match="unique"):
        _register(DupSock)


def test_input_and_output_may_share_an_id():
    reg = default_registry()
    value = _node_desc(reg, "input.value")
    assert value["inputs"][0]["id"] == value["outputs"][0]["id"] == "value"


def test_builtin_run_methods():
    from jig.nodes.logic.switch import Switch
    from jig.nodes.math.scalar import Math

    assert Math().run("divide", 1.0, 0.0, False) == {"result": 0.0}
    assert Math().run("add", 0.75, 0.75, True) == {"result": 1.0}
    assert Switch().run("float", True, 1.0, 2.0) == {"output": 2.0}


def test_a_zone_input_names_its_zone_and_nothing_else_does():
    @node("t.zone_in", kind="zone_input", pair="t.zone_out")
    class Unnamed(Node):
        pass

    @node("t.named", zone="A Zone")
    class Named(Node):
        def run(self):
            return {}

    for cls in (Unnamed, Named):
        with pytest.raises(RegistryError, match="names its zone"):
            Registry().register(cls)
