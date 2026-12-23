"""The workflow format's step from MaterialX's own nodes to JIG's (version 14,
docs/nodes/materials.md#merged-with-jigs-nodes): what it moves, its every Type's twin naming
sockets JIG's nodes have, and a version 13 document's migrated form pinned, so the step stays as
it was whatever later becomes of MaterialX's definitions and the nodes made of them."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from jig import default_registry
from jig.migrate import migrate
from jig.migrate_materials import materials_merged

FIXTURES = Path(__file__).parent / "fixtures"


def test_a_version_13_document_becomes_what_it_did():
    """The step alone, on a document with a node of each kind it moves or keeps: the result is
    pinned, so a change to MaterialX's definitions, `making`'s socket ids or JIG's nodes that
    would change what an old workflow becomes fails here."""
    old = json.loads((FIXTURES / "materials-version-13.json").read_text())
    pinned = json.loads((FIXTURES / "materials-version-14.json").read_text())
    new = materials_merged(copy.deepcopy(old))
    new["version"] = 14
    assert new == pinned


def test_the_step_reads_nothing_of_the_nodes_made_now(monkeypatch):
    """What the step moves is its own data: the nodes MaterialX's definitions make now aren't
    asked."""
    from jig.materials import definitions, making

    def asked(*_args, **_kwargs):
        raise AssertionError("the step read the nodes made now")

    monkeypatch.setattr(making, "by_node", asked)
    monkeypatch.setattr(making, "sockets", asked)
    monkeypatch.setattr(definitions, "node_defs", asked)
    old = json.loads((FIXTURES / "materials-version-13.json").read_text())
    pinned = json.loads((FIXTURES / "materials-version-14.json").read_text())
    new = materials_merged(copy.deepcopy(old))
    new["version"] = 14
    assert new == pinned


def doc(nodes, links, interface=None):
    return {
        "version": 13,
        "root": "root",
        "groups": {
            "root": {
                "id": "root",
                "name": "Root",
                "nodes": nodes,
                "links": links,
                "interface": interface or {"inputs": [], "outputs": []},
            }
        },
    }


def lk(i, a, b):
    return {"id": i, "from": list(a), "to": list(b)}


def test_the_format_step_moves_materialx_nodes_to_jigs():
    old = doc(
        [
            {"id": "v", "type": "input.value", "values": {"value": 1}},
            {
                "id": "add",
                "type": "material.add",
                "properties": {"data_type": "float"},
                "values": {"in2_float": 0.25},
            },
            {
                "id": "big",
                "type": "material.ifgreater",
                "properties": {"data_type": "color3"},
                "values": {"value2_float": 0.5, "in1_color3": "#ff0000ff"},
                "position": [400, 0],
            },
            {"id": "conv", "type": "material.convert", "properties": {"data_type": "float_color3"}},
            {"id": "wide", "type": "material.add", "properties": {"data_type": "color4"}},
            {"id": "shade", "type": "material.mix", "properties": {"data_type": "surfaceshader"}},
            {"id": "pbr", "type": "material.open_pbr_surface"},
        ],
        [
            lk("l1", ("v", "value"), ("add", "in1_float")),
            lk("l2", ("add", "out_float"), ("conv", "in_float")),
            lk("l3", ("conv", "out_color3"), ("pbr", "base_color")),
            lk("l4", ("add", "out_float"), ("big", "value1_float")),
            lk("l5", ("big", "out_color3"), ("pbr", "specular_color")),
        ],
        {"inputs": [{"id": "c", "name": "C", "type": "mx_colour3"}], "outputs": []},
    )
    new = migrate(old)["groups"]["root"]
    nodes = {n["id"]: n for n in new["nodes"]}
    add = nodes["add"]
    assert add["type"] == "math.math"
    assert add["values"] == {"b": 0.25, "operation": "add"}
    assert nodes["big"]["type"] == "logic.switch"
    assert nodes["big"]["properties"] == {"data_type": "colour"}
    assert nodes["big"]["values"]["true"] == "#ff0000ff"
    compare = nodes["big_compare_1"]
    assert compare["values"] == {"operation": "greater", "b": 0.5}
    assert compare["position"] == [200, 0]
    links = {(tuple(x["from"]), tuple(x["to"])) for x in new["links"]}
    assert (("v", "value"), ("add", "a")) in links
    assert (("add", "result"), ("pbr", "base_color")) in links  # the Convert a link
    assert (("add", "result"), ("big_compare_1", "a")) in links
    assert (("big_compare_1", "result"), ("big", "switch")) in links
    assert (("big", "output"), ("pbr", "specular_color")) in links
    assert "conv" not in nodes
    assert nodes["wide"]["type"] == "material.add"  # no twin: kept as it was
    assert nodes["shade"]["type"] == "material.mix_shader"
    assert new["interface"]["inputs"][0]["type"] == "colour"


def test_a_boolean_types_compare_keeps_its_operation():
    """If Equal and If Greater or Equal of a Boolean Type are a Compare alone, of their own
    operation rather than the Compare's default, Greater."""
    for kind, variant, op in (
        ("ifequal", "boolean", "equal"),
        ("ifequal", "booleanI", "equal"),
        ("ifequal", "booleanB", "equal"),
        ("ifgreater", "boolean", "greater"),
        ("ifgreatereq", "boolean", "greater_equal"),
        ("ifgreatereq", "booleanI", "greater_equal"),
    ):
        n = {"id": "n", "type": f"material.{kind}", "properties": {"data_type": variant}}
        new = migrate(doc([n], []))["groups"]["root"]
        (got,) = new["nodes"]
        assert got["type"] == "logic.compare", (kind, variant)
        assert got["values"]["operation"] == op, (kind, variant)


def test_every_twin_names_sockets_its_node_has():
    """Each MaterialX Type moved to JIG's node gives it only values and links it has."""
    from jig.materials import making

    reg = default_registry()
    for m in making.made():
        if not m.legacy:
            continue
        in_ids, out_ids, _ = making.sockets(m)
        for d in m.variants:
            props = {making.TYPE: d.variant} if len(m.variants) > 1 else {}
            ports = [p for p in d.inputs if (p.name, p.type) in in_ids]
            n = {"id": "n", "type": m.id, "properties": props, "position": [0, 0]}
            links = [
                lk(f"i{k}", ("src", "value"), ("n", in_ids[(p.name, p.type)]))
                for k, p in enumerate(ports)
            ]
            links += [
                lk(f"o{k}", ("n", out_ids[(p.name, p.type)]), ("dst", "a"))
                for k, p in enumerate(d.outputs)
            ]
            new = migrate(
                doc(
                    [n, {"id": "src", "type": "input.value"}, {"id": "dst", "type": "math.math"}],
                    links,
                )
            )["groups"]["root"]
            for got in new["nodes"]:
                if got["id"] in ("src", "dst"):
                    continue
                spec = reg.nodes[got["type"]]
                ids = {i.id for i in spec.inputs}
                assert set(got.get("values") or {}) <= ids, (m.node, d.variant, got)
                for p in spec.properties:
                    given = (got.get("properties") or {}).get(p.id)
                    assert given is None or given in [o["value"] for o in p.options], (
                        m.node,
                        d.variant,
                    )
            nodes = {x["id"]: x for x in new["nodes"]}
            for x in new["links"]:
                a, b = x["from"][0], x["to"][0]
                if a in nodes and a != "src":
                    assert x["from"][1] in {o.id for o in reg.nodes[nodes[a]["type"]].outputs}, (
                        m.node,
                        d.variant,
                        x,
                    )
                if b in nodes and b != "dst":
                    assert x["to"][1] in {i.id for i in reg.nodes[nodes[b]["type"]].inputs}, (
                        m.node,
                        d.variant,
                        x,
                    )


def test_a_number_socket_is_given_a_number():
    """A port's default moved onto a socket of one number is that number, whatever the Type:
    Combine XYZ's Y, Combine Colour's Red, Refract's IOR and Mix's Factor of a vector or colour
    Type aren't given a vector or a grey of it."""
    from jig.migrate_materials import _nodes

    reg = default_registry()
    checked = 0
    for name, made in _nodes().items():
        for variant, d in made["types"].items():
            if d is None or not d.get("twin"):
                continue
            n = {"id": "n", "type": f"material.{name}", "properties": {"data_type": variant}}
            for got in migrate(doc([n], []))["groups"]["root"]["nodes"]:
                spec = reg.nodes[got["type"]]
                for i in spec.inputs:
                    if i.type in (float, int) and i.id in (got.get("values") or {}):
                        value = got["values"][i.id]
                        assert isinstance(value, int | float), (name, variant, i.id, value)
                        checked += 1
    assert checked > 100
