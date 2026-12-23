"""A component's Visible (docs/editors/layout-editor/layout.md#visible): a control binding's
`equals`, kept only when it's set, and the control's value as a yes or no, held to the editor's
cases."""

import json
from pathlib import Path

from test_agents import client
from test_layouts import make_widget

from jig import bindings

CASES = Path(__file__).resolve().parents[2] / "src/lib/graph/control-is-cases.json"


def test_a_control_binding_keeps_its_equals_only_when_it_s_set():
    shown = bindings.Binding(kind="control", component="c", equals="Two")
    assert shown.model_dump() == {"kind": "control", "component": "c", "equals": "Two"}
    assert bindings.Binding(kind="control", component="c").model_dump() == {
        "kind": "control",
        "component": "c",
    }


def test_a_control_is_a_value_as_the_editor_says():
    for case in json.loads(CASES.read_text()):
        assert bindings.control_is(case["value"], case["equals"]) is case["is"], case


def test_a_visible_is_kept_bound_to_a_control_or_typed(tmp_path):
    with client(tmp_path) as c:
        visible = {"kind": "control", "component": "pick", "equals": "Details"}
        off = {"kind": "static", "value": False}
        w = make_widget(
            c,
            components=[
                {"id": "pick", "type": "choice", "props": {}},
                {"id": "more", "type": "text", "props": {"visible": visible}},
                {"id": "gone", "type": "text", "props": {"visible": off}},
            ],
        )
        got = c.get(f"/api/layouts/{w['id']}").json()
        props = {x["id"]: x["props"] for x in got["components"]}
        assert props["more"]["visible"] == visible
        assert props["gone"]["visible"] == off
