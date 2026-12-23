"""A node as a layout's data source
(docs/editors/layout-editor/layout-document.md#a-node-as-a-data-source), and a Repeat's item
bindings (#one-for-each-item)."""

import pytest
from test_agents import client, wait_run
from test_layouts import make_widget


def outputs(c, url: str, **body) -> dict:
    res = c.post(url, json=body)
    assert res.status_code == 200, res.text
    events = wait_run(c, res.json()["run"])
    return next(e for e in events if e["type"] == "result")["outputs"]


def test_a_node_runs_as_a_data_source_through_the_workflow_path(tmp_path):
    with client(tmp_path) as c:
        w = make_widget(
            c,
            sources=[
                {
                    "id": "up",
                    "name": "Upper",
                    "node": "text.case",
                    "inputs": {
                        "case": {"kind": "static", "value": "upper"},
                        "string": {"kind": "control", "component": "t"},
                    },
                }
            ],
        )
        (s,) = c.get(f"/api/layouts/{w['id']}").json()["sources"]
        assert s["node"] == "text.case" and s["workflow"] == ""
        # Its target is the node's sockets, as a workflow's is its Group Input's and Output's.
        assert [x["id"] for x in s["target"]["inputs"]] == ["case", "string"]
        assert [x["id"] for x in s["target"]["outputs"]] == ["string"]
        assert s["target"]["name"] == "Change Case"
        assert {o["value"] for o in s["target"]["hints"]["case"]["options"]} >= {"upper", "lower"}

        url = f"/api/layouts/{w['id']}/sources/up/run"
        got = outputs(c, url, inputs={"case": "upper", "string": "hi", "rm": "-rf"})
        assert got == {"string": "HI"}
        # The queue names the layout and the source, as a workflow source's run does.
        (r,) = c.get("/api/queue").json()["runs"]
        assert r["source"]["kind"] == "layout" and r["source"]["data"] == "Upper"

        # Unsaved in the editor, as a workflow's.
        unsaved = {"name": "Lower", "node": "text.case", "inputs": {}}
        assert outputs(c, url, inputs={"case": "lower", "string": "Hi"}, source=unsaved) == {
            "string": "hi"
        }
        # The editor asks what an unsaved one runs by its key.
        target = c.get("/api/targets/node:text.case").json()
        assert [x["id"] for x in target["outputs"]] == ["string"]
        missing = c.get("/api/targets/node:no.such").json()
        assert missing["missing"] and missing["missing_said"]["id"]

        # Saved with only its own field: a workflow's source has no `node`.
        saved = (tmp_path / "data" / "layouts" / f"{w['id']}.json").read_text()
        assert '"node": "text.case"' in saved


def test_only_a_node_without_side_effects_can_be_one(tmp_path):
    with client(tmp_path) as c:
        w = make_widget(c, sources=[{"id": "s", "node": "file.save_text"}])
        (s,) = c.get(f"/api/layouts/{w['id']}").json()["sources"]
        assert "only a workflow can run it" in s["target"]["missing"]
        res = c.post(f"/api/layouts/{w['id']}/sources/s/run", json={"inputs": {}})
        assert res.status_code == 400
        assert c.get("/api/queue").json()["runs"] == []

        # A group's interface nodes aren't nodes it can run either.
        group_in = c.get("/api/targets/node:core.group_input").json()
        assert group_in["missing"]

        # A workflow or a node, never both.
        both = {"id": "x", "node": "text.case", "workflow": "lib:a:root"}
        assert c.patch(f"/api/layouts/{w['id']}", json={"sources": [both]}).status_code == 400


def test_an_imported_widgets_node_sources_run_only_when_asked():
    from jig.sharing.trust import shown, without_shown

    doc = {
        "sources": [
            {"id": "a", "node": "web.read_page", "update": "load"},
            {"id": "b", "workflow": "lib:wf:root", "update": "timer", "every": 60},
            {"id": "c", "node": "text.case", "update": "manual"},
        ]
    }
    assert [(p["id"], key) for p, key in shown("layouts", doc)] == [
        ("a", "node:web.read_page"),
        ("b", "lib:wf:root"),
    ]
    changed, n = without_shown("layouts", doc)
    assert n == 2 and {s["update"] for s in changed["sources"]} == {"manual"}


@pytest.mark.parametrize("field", [None, "name"])
def test_a_repeats_components_bind_to_its_item(tmp_path, field):
    with client(tmp_path) as c:
        item = {"kind": "item", **({"field": field} if field else {})}
        w = make_widget(
            c,
            components=[
                {"id": "r", "type": "repeat", "props": {"items": {"kind": "static", "value": []}}},
                {"id": "t", "type": "text", "parent": "r", "props": {"text": item}},
            ],
        )
        assert w["components"][1]["props"]["text"] == {"kind": "item", "field": field}
        # Never what sets a data source's input: the item is the components'.
        bad = {"id": "s", "workflow": "", "inputs": {"x": {"kind": "item"}}}
        assert c.patch(f"/api/layouts/{w['id']}", json={"sources": [bad]}).status_code == 400
