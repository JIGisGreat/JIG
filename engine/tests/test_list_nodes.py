"""The list nodes, and setting, removing, separating and merging JSON values
(docs/nodes/data.md)."""

import json

import pytest
from helpers import link, node, run_root, sock

from jig import default_registry
from jig.executor import NodeError


def list_node(type_, fmt, tmp_path, list_=None, **values):
    spec = default_registry().nodes[type_]
    nodes = [node("n", type_, values={"format": fmt, **values})]
    links = [link("n", o.id, "out", o.id) for o in spec.outputs]
    if list_ is not None:
        nodes.append(node("p", "data.parse_json", values={"string": json.dumps(list_)}))
        links.append(link("p", "value", "n", "list"))
    outs = [sock(o.id, default_registry().socket_type(spec, o, {})) for o in spec.outputs]
    return run_root(nodes, links, outs, tmp_path)[0]


@pytest.mark.parametrize(
    ("fmt", "list_", "text", "expected"),
    [
        ("list", [1, {"a": 2}, "c"], "", [1, {"a": 2}, "c"]),
        ("json", None, '```json\n["x", 2]\n```', ["x", 2]),
        ("json", None, "  ", []),
        ("lines", None, "one\n\n  two \r\nthree\n", ["one", "  two ", "three"]),
        (
            "markdown",
            None,
            "# Groceries\n\n- milk\n* [ ] eggs\n  free range\n\n  - large\n+ [x] bread\n\n"
            "Notes after.\n\n1. first\n2) second\n-not an item\n",
            ["milk", "eggs\nfree range\n\n- large", "bread", "first", "second"],
        ),
    ],
)
def test_list_nodes_read_each_format(tmp_path, fmt, list_, text, expected):
    n = len(expected)
    assert list_node("data.list_length", fmt, tmp_path, list_, text=text) == {"length": n}
    for i in [0, n - 1, -1]:
        if n:
            got = list_node("data.get_list_item", fmt, tmp_path, list_, text=text, index=i)
            assert got == {"value": expected[i], "index": i % n, "found": True}
    empty = None if fmt == "list" else ""
    got = list_node("data.get_list_item", fmt, tmp_path, list_, text=text, index=n)
    assert got == {"value": empty, "index": n, "found": False}


def test_list_nodes_refuse_what_isnt_a_list(tmp_path):
    with pytest.raises(NodeError, match="List is dict, not a list"):
        list_node("data.list_length", "list", tmp_path, {"a": 1})
    with pytest.raises(NodeError, match="JSON dict, not a list"):
        list_node("data.list_length", "json", tmp_path, text='{"a": 1}')
    assert list_node("data.list_length", "list", tmp_path) == {"length": 0}


def test_markdown_lists_at_scale():
    import time

    from jig.nodes.data.lists import markdown_items

    text = "\n".join(f"- item {i}\n  more {i}" for i in range(20_000))
    start = time.perf_counter()
    items = markdown_items(text)
    assert len(items) == 20_000 and items[-1] == "item 19999\nmore 19999"
    assert time.perf_counter() - start < 1


def json_node(type_, tmp_path, inputs=(), properties=None, **values):
    """Runs a node with JSON values parsed into its inputs: (input, value) pairs, a multi-input's
    links in order."""
    spec = default_registry().nodes[type_]
    nodes = [node("n", type_, properties=properties or {}, values=values)]
    links = [link("n", o.id, "out", o.id) for o in spec.outputs]
    for n, (inp, value) in enumerate(inputs):
        nodes.append(node(f"p{n}", "data.parse_json", values={"string": json.dumps(value)}))
        links.append(link(f"p{n}", "value", "n", inp))
    outs = [
        sock(o.id, default_registry().socket_type(spec, o, properties or {})) for o in spec.outputs
    ]
    return run_root(nodes, links, outs, tmp_path)[0]


def test_make_join_and_parse_lists(tmp_path):
    out, _ = run_root(
        [
            node("s", "input.string", values={"string": "a"}),
            node("i", "input.integer", values={"integer": 2}),
            node("m", "data.make_list"),
        ],
        [
            link("s", "string", "m", "values"),
            link("i", "integer", "m", "values"),
            link("m", "list", "out", "l"),
        ],
        [sock("l", "json")],
        tmp_path,
    )
    assert out == {"l": ["a", 2]}
    assert json_node("data.make_list", tmp_path) == {"list": []}
    lists = [("lists", [1, 2]), ("lists", None), ("lists", [[3]])]
    assert json_node("data.join_lists", tmp_path, lists) == {"list": [1, 2, [3]]}
    with pytest.raises(NodeError, match="List 2 is dict, not a list"):
        json_node("data.join_lists", tmp_path, [("lists", []), ("lists", {"a": 1})])
    text = "- one\n- [x] two\n"
    got = json_node("data.parse_list", tmp_path, format="markdown", text=text)
    assert got == {"list": ["one", "two"]}
    assert json_node("data.parse_list", tmp_path, text="a\n\nb") == {"list": ["a", "b"]}


@pytest.mark.parametrize(
    ("value", "path", "new", "expected"),
    [
        ({"a": 1}, "b", "x", {"a": 1, "b": "x"}),
        ({"a": 1}, "a", "x", {"a": "x"}),
        (None, "a.b.c", "x", {"a": {"b": {"c": "x"}}}),
        ({"items": [{"n": 1}, {"n": 2}]}, "items.-1.n", "x", {"items": [{"n": 1}, {"n": "x"}]}),
        ({"items": [1]}, "items.1", "x", {"items": [1, "x"]}),
        ({"a": 1}, "a.b", "x", {"a": {"b": "x"}}),
        ([1, 2], "0", "x", ["x", 2]),
        ({"a": 1}, "", "x", "x"),
    ],
)
def test_set_json_value(tmp_path, value, path, new, expected):
    before = json.dumps(value)
    got = json_node("data.set_json_value", tmp_path, [("value", value)], path=path, new_value=new)
    assert got == {"value": expected}
    assert json.dumps(value) == before


def test_set_json_value_takes_its_type_and_refuses_a_missing_position(tmp_path):
    props = {"data_type": "json"}
    got = json_node(
        "data.set_json_value", tmp_path, [("value", {}), ("new_value", [1])], props, path="a"
    )
    assert got == {"value": {"a": [1]}}
    got = json_node(
        "data.set_json_value", tmp_path, [], {"data_type": "int"}, path="n", new_value=3
    )
    assert got == {"value": {"n": 3}}
    with pytest.raises(NodeError, match="items is a list of 1, with no position 5"):
        json_node("data.set_json_value", tmp_path, [("value", {"items": [1]})], path="items.5")


@pytest.mark.parametrize(
    ("value", "path", "expected", "found"),
    [
        ({"a": 1, "b": 2}, "a", {"b": 2}, True),
        ({"a": {"b": [1, 2, 3]}}, "a.b.-1", {"a": {"b": [1, 2]}}, True),
        ({"a": {"b": [1, 2, 3]}}, "a.b.3", {"a": {"b": [1, 2, 3]}}, False),
        ({"a": 1}, "x.y", {"a": 1}, False),
        ({"a": 1}, "", None, True),
    ],
)
def test_remove_json_value(tmp_path, value, path, expected, found):
    before = json.dumps(value)
    got = json_node("data.remove_json_value", tmp_path, [("value", value)], path=path)
    assert got == {"value": expected, "found": found}
    assert json.dumps(value) == before


def test_separate_and_merge_objects(tmp_path):
    got = json_node("data.separate_object", tmp_path, [("object", {"b": 1, "a": [2]})])
    assert got == {"keys": ["b", "a"], "values": [1, [2]]}
    assert json_node("data.separate_object", tmp_path) == {"keys": [], "values": []}
    with pytest.raises(NodeError, match="Object is list, not an object"):
        json_node("data.separate_object", tmp_path, [("object", [1])])
    objects = [
        ("objects", {"a": {"x": 1}, "b": 1}),
        ("objects", None),
        ("objects", {"a": {"y": 2}}),
    ]
    assert json_node("data.merge_objects", tmp_path, objects) == {"object": {"a": {"y": 2}, "b": 1}}
    got = json_node("data.merge_objects", tmp_path, objects, deep=True)
    assert got == {"object": {"a": {"x": 1, "y": 2}, "b": 1}}
    with pytest.raises(NodeError, match="Object 2 is list"):
        json_node("data.merge_objects", tmp_path, [("objects", {}), ("objects", [])])


def test_setting_in_a_big_value_copies_only_its_path():
    import time

    from jig.nodes.data.json_values import remove_path, set_path

    value = {"rows": [{"id": i, "tags": ["a", "b"]} for i in range(100_000)], "meta": {"n": 1}}
    got, found = value, False
    start = time.perf_counter()
    for _ in range(100):
        got = set_path(value, ["rows", "-1", "id"], "x")
        got, found = remove_path(got, ["meta", "n"])
    assert time.perf_counter() - start < 1
    assert got["rows"][-1]["id"] == "x" and got["meta"] == {} and found
    assert value["rows"][-1]["id"] == 99_999 and value["meta"] == {"n": 1}
    assert got["rows"][0] is value["rows"][0]
