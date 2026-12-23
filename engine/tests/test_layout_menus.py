"""A workflow's menus offered without a run
(docs/editors/layout-editor/interface-and-bindings.md#bindings,
docs/editors/dashboard/placements.md#workflow-forms): a Group Input that reaches a menu inside gives
its options, to a dashboard's form and to a layout's data source, whose components bind to them."""

from helpers import IN, OUT, link, node, sock, state
from test_agents import client, save
from test_assets import doc, grp
from test_dashboards import make_dashboard
from test_layouts import make_widget

from jig.bindings import Binding

# Change Case's Case, a menu, reached straight from the Group Input and through a group inside.
CASED = grp(
    [IN, node("case", "text.case"), node("inner", "core.group", group="g"), OUT],
    [
        link("in", "case", "case", "case"),
        link("in", "deep", "inner", "c"),
        link("case", "string", "out", "s"),
    ],
    inputs=[sock("case", "enum", "Case"), sock("deep", "enum", "Deep"), sock("t", "string")],
    outputs=[sock("s", "string", "S")],
    name="Cased",
)
INNER = grp(
    [IN, node("case", "text.case"), OUT],
    [link("in", "c", "case", "case"), link("case", "string", "out", "s")],
    inputs=[sock("c", "enum", "C")],
    outputs=[sock("s", "string", "S")],
    name="Inner",
)


def values(options: list[dict]) -> set[str]:
    return {o["value"] for o in options}


def test_a_workflows_menu_inputs_give_their_options_without_a_run(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("cased", {"root": CASED, "g": INNER}, name="Cased"))

        # On a dashboard, its form's target has each menu's options.
        d = make_dashboard(c, placements=[{"id": "p", "source": "lib:cased:root", "values": {}}])
        (got,) = c.get(f"/api/dashboards/{d['id']}").json()["placements"]
        hints = got["target"]["hints"]
        assert values(hints["case"]["options"]) >= {"upper", "lower"}
        assert values(hints["deep"]["options"]) >= {"upper", "lower"}
        assert "t" not in hints

        # As a layout's data source, the same, and a component binds to them.
        options = {"kind": "options", "source": "src", "input": "deep"}
        w = make_widget(
            c,
            sources=[{"id": "src", "name": "Cased", "workflow": "lib:cased:root", "inputs": {}}],
            components=[{"id": "pick", "type": "select", "props": {"options": options}}],
        )
        (s,) = c.get(f"/api/layouts/{w['id']}").json()["sources"]
        assert values(s["target"]["hints"]["case"]["options"]) >= {"upper", "lower"}
        assert w["components"][0]["props"]["options"] == options
        assert not c.get("/api/queue").json()["runs"]

        # A data source's input takes values, never a menu's options.
        url = f"/api/layouts/{w['id']}"
        into = {"id": "src", "workflow": "lib:cased:root", "inputs": {"case": options}}
        assert c.patch(url, json={"sources": [into]}).status_code == 400
        half = {"kind": "options", "source": "src"}
        bad = [{"id": "pick", "type": "select", "props": {"options": half}}]
        assert c.patch(url, json={"components": bad}).status_code == 400

        # Rendered, a widget's parameter bound to them has them, with nothing run.
        ops = state(c).ops
        layout = ops.layouts.get(w["key"])
        fill = ops._fill_value
        given = fill(layout, Binding.model_validate(options), {}, {})
        assert values(given) >= {"upper", "lower"}
        text = {"kind": "options", "source": "src", "input": "t"}
        assert fill(layout, Binding.model_validate(text), {}, {}) == []
        gone = {"kind": "options", "source": "gone", "input": "case"}
        assert fill(layout, Binding.model_validate(gone), {}, {}) == []
        assert not c.get("/api/queue").json()["runs"]
