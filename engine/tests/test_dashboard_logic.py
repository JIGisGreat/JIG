"""A dashboard's logic nodes (docs/editors/dashboard/wiring.md#logic-in-the-wiring): kept and
checked as wires are, and worked out by the editor as their nodes' own `run` does (held to the cases
the editor's `wiring-logic.ts` reads too)."""

import json
import re
from pathlib import Path

import pytest
from test_agents import client, save
from test_assets import ADD_TEN, doc
from test_dashboard_wires import FILES, FORM, wire
from test_dashboards import make_dashboard

from jig.coercion import coerce
from jig.dashboard_logic import WIRING_NODES
from jig.operations.errors import Invalid
from jig.registry import default_registry

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "src/lib/editors/dashboard"
CASES = json.loads((HERE / "wiring-logic-cases.json").read_text())

IMAGE = {"id": "img", "source": "area", "area": {"type": "image"}}
CMP = {"id": "cmp", "type": "logic.compare", "bindings": {"a": wire("form", "y")}}
SWITCH = {
    "id": "sw",
    "type": "logic.switch",
    "properties": {"data_type": "string"},
    "values": {"true": "warm.png", "false": "cold.png"},
    "bindings": {"switch": wire("cmp", "result")},
}


@pytest.mark.parametrize(
    "case", CASES, ids=lambda c: f"{c['type']} {c.get('properties', {})} {c['inputs']}"
)
def test_the_editor_works_them_out_as_their_nodes_do(case):
    reg = default_registry()
    spec = reg.nodes[case["type"]]
    props = case.get("properties", {})
    inputs = case["inputs"]
    if case.get("raw"):
        # Raw values, converted to their sockets' types as a run converts them; a case whose node
        # fails gives nothing in the editor.
        wanted = case["types"]
        types = {i.id: reg.socket_type(spec, i, props) for i in spec.inputs if i.id in wanted}
        assert types == wanted
        inputs = {k: coerce(v, types[k]) if k in types else v for k, v in inputs.items()}
        if not case["outputs"]:
            with pytest.raises((TypeError, KeyError, Invalid)):
                spec.cls().run(**props, **inputs)
            return
    assert spec.cls().run(**props, **inputs) == case["outputs"]


@pytest.mark.parametrize("node", ["logic.compare", "logic.boolean_math"])
def test_every_option_of_a_twinned_nodes_operation_has_a_case(node):
    """A new comparison or boolean operation can't be added to the node without the editor's
    twin (`wiring-logic.ts`) being held to it by a case."""
    spec = default_registry().nodes[node]
    options = {o["value"] for i in spec.inputs if i.attr == "operation" for o in i.options or []}
    assert options
    cased = {c["inputs"]["operation"] for c in CASES if c["type"] == node}
    assert options <= cased, f"{node}: no case for {sorted(options - cased)}"


def test_every_data_type_of_compare_has_a_case():
    """A new Data Type of Compare can't be added without a case holding the twin to it (E138)."""
    spec = default_registry().nodes["logic.compare"]
    types = {o["value"] for p in spec.properties for o in p.options}
    compares = [c for c in CASES if c["type"] == "logic.compare"]
    cased = {c.get("properties", {}).get("data_type", "float") for c in compares}
    assert types <= cased, f"no case for {sorted(types - cased)}"


def test_the_wiring_offers_the_same_nodes_in_the_editor_and_the_engine():
    source = (HERE / "wiring-logic.ts").read_text()
    runs = source.split("const RUNS", 1)[1].split("\n};", 1)[0]
    assert tuple(re.findall(r"^\t'([a-z_.]+)':", runs, re.M)) == WIRING_NODES


def patch(c, d: dict, **changes):
    return c.patch(f"/api/dashboards/{d['id']}", json=changes)


def test_a_result_decided_by_logic_goes_into_an_editor(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
        d = make_dashboard(c)
        img = {**IMAGE, "bindings": {"image": wire("sw", "output")}}
        res = patch(c, d, placements=[FORM, img], logic=[CMP, SWITCH])
        assert res.status_code == 200, res.text
        got = res.json()
        assert [n["id"] for n in got["logic"]] == ["cmp", "sw"]
        assert got["logic"][1]["values"] == SWITCH["values"]
        assert got["placements"][1]["bindings"] == img["bindings"]

        # Removing the form takes the wire from it, and its logic node's binding.
        res = patch(c, d, placements=[img], logic=[CMP, SWITCH])
        assert res.status_code == 200, res.text
        assert res.json()["logic"][0]["bindings"] == {}


@pytest.mark.parametrize(
    ("placements", "logic", "said"),
    [
        # A Compare takes numbers, not a folder's path.
        ([FILES], [{**CMP, "bindings": {"a": wire("files", "folder")}}], "can't be converted"),
        ([FORM], [{**CMP, "bindings": {"x": wire("form", "y")}}], "no input"),
        ([FORM], [{"id": "n", "type": "logic.wait"}], "no node"),
        (
            [FORM],
            [
                {**CMP, "bindings": {"a": wire("sw", "output")}},
                {**SWITCH, "properties": {"data_type": "float"}},
            ],
            "loops",
        ),
        (
            [{**FORM, "actions": [{"event": "finished", "placement": "cmp", "do": "run"}]}],
            [CMP],
            "not on a logic node",
        ),
        ([FORM], [{**CMP, "bindings": {"a": {"kind": "static", "value": 1}}}], "can't bind"),
        # Settings its node hasn't, which the editor's twin would take and the node can't run.
        ([FORM], [{**CMP, "properties": {"data_type": "bogus"}}], "not one of its options"),
        ([FORM], [{**CMP, "values": {"operation": "nope"}}], "not one of its options"),
        ([FORM], [{**CMP, "properties": {"colour": "red"}}], "no property"),
        ([FORM], [{**CMP, "values": {"c": 1}}], "no input"),
    ],
)
def test_logic_wired_to_nothing_or_in_a_loop_is_refused(tmp_path, placements, logic, said):
    with client(tmp_path) as c:
        save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
        d = make_dashboard(c)
        res = patch(c, d, placements=placements, logic=logic)
        assert res.status_code == 400 and said in res.text, res.text


def test_a_logic_node_shares_the_placements_ids(tmp_path):
    with client(tmp_path) as c:
        d = make_dashboard(c)
        res = patch(c, d, placements=[FILES], logic=[{**CMP, "id": "files", "bindings": {}}])
        assert res.status_code == 200, res.text
        assert res.json()["logic"][0]["id"] != "files"
