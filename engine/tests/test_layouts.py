"""Layouts and the binding model (docs/editors/layout-editor/README.md)."""

import pytest
from helpers import OUT, link, node, sock
from test_agents import client, save, wait_run
from test_assets import ADD_TEN, doc, grp, run
from test_dashboards import make_dashboard


def make_widget(c, **fields) -> dict:
    res = c.post("/api/layouts", json={"name": "Adder", **fields})
    assert res.status_code == 200, res.text
    return res.json()


def widgets_mod():
    from jig import layouts as widgets

    return widgets


def test_a_widget_is_a_document_with_a_sound_component_tree(tmp_path):
    with client(tmp_path) as c:
        w = make_widget(
            c,
            parameters=[{"id": "city", "name": "City", "type": "string", "default": "Oslo"}],
            components=[
                {"id": "col", "type": "card"},
                {
                    "id": "t",
                    "type": "text",
                    "parent": "col",
                    "props": {"text": {"kind": "param", "param": "city"}},
                },
            ],
        )
        assert w["key"] == f"layout:{w['id']}"
        assert not w["asset"]
        assert (tmp_path / "data" / "layouts" / f"{w['id']}.json").is_file()
        # Bindings keep only their own fields.
        assert w["components"][1]["props"]["text"] == {"kind": "param", "param": "city"}

        url = f"/api/layouts/{w['id']}"
        loop = [
            {"id": "a", "type": "row", "parent": "b"},
            {"id": "b", "type": "row", "parent": "a"},
        ]
        assert c.patch(url, json={"components": loop}).status_code == 400
        orphan = [{"id": "a", "type": "text", "parent": "gone"}]
        assert c.patch(url, json={"components": orphan}).status_code == 400
        twice = [{"id": "a", "type": "text"}, {"id": "a", "type": "text"}]
        assert c.patch(url, json={"components": twice}).status_code == 400
        half = {"text": {"kind": "output", "source": "s"}}
        assert (
            c.patch(url, json={"components": [{"type": "text", "props": half}]}).status_code == 400
        )
        assert c.patch(url, json={"colour": 1}).status_code == 400

        # Its own surface is bound as a component's properties are: a value, or a parameter.
        surface = {
            "background": {"kind": "param", "param": "city"},
            "padding": {"kind": "static", "value": "md"},
        }
        assert c.patch(url, json={"surface": surface}).json()["surface"] == surface
        shown = {"padding": {"kind": "control", "component": "t"}}
        assert c.patch(url, json={"surface": shown}).status_code == 400

        marked = c.patch(url, json={"asset": True, "description": "Sums"}).json()
        assert marked["asset"] and marked["description"] == "Sums"
        assets = c.get("/api/assets").json()["assets"]
        assert any(a["key"] == w["key"] for a in assets)
        resources = c.get("/api/resources").json()["resources"]
        assert any(r["key"] == w["key"] and r["type"] == "layout" for r in resources)

        assert c.delete(url).json() == {"key": w["key"]}
        assert c.get(url).status_code == 404


def test_a_widget_runs_only_its_own_data_sources(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
        w = make_widget(
            c,
            sources=[
                {
                    "id": "sum",
                    "name": "Sum",
                    "workflow": "lib:addten:root",
                    "inputs": {"x": {"kind": "control", "component": "n"}},
                }
            ],
        )
        (got,) = c.get(f"/api/layouts/{w['id']}").json()["sources"]
        assert [s["id"] for s in got["target"]["outputs"]] == ["y"]
        # A new one runs only when asked (f8c0).
        assert got["update"] == "manual"

        def outputs(url: str, **body) -> dict:
            res = c.post(url, json=body)
            assert res.status_code == 200, res.text
            return next(e for e in wait_run(c, res.json()["run"]) if e["type"] == "result")

        # The editor's canvas: inputs are what the bindings gave, and unknown ones are dropped.
        preview = f"/api/layouts/{w['id']}/sources/sum/run"
        assert outputs(preview, inputs={"x": 2, "rm": "-rf"})["outputs"] == {"y": 12}
        assert c.post(f"/api/layouts/{w['id']}/sources/nope/run", json={}).status_code == 404

        # Unsaved in the editor, the canvas runs the data source as it has it: a new one too.
        unsaved = {"name": "Sum", "workflow": "lib:addten:root", "inputs": {}}
        assert outputs(preview, inputs={"x": 1}, source=unsaved)["outputs"] == {"y": 11}
        fresh = f"/api/layouts/{w['id']}/sources/new/run"
        assert outputs(fresh, inputs={"x": 3}, source=unsaved)["outputs"] == {"y": 13}
        bad = c.post(fresh, json={"source": {"every": 1}})
        assert bad.status_code == 400
        assert [s["id"] for s in c.get(f"/api/layouts/{w['id']}").json()["sources"]] == ["sum"]
        # What it runs, for the editor's unsaved data sources.
        target = c.get("/api/targets/lib:addten:root").json()
        assert [s["id"] for s in target["outputs"]] == ["y"]
        gone_target = c.get("/api/targets/lib:gone:root").json()
        assert gone_target["missing"] and gone_target["missing_said"]["id"]

        # Placed on a dashboard, the placement names the data source.
        d = make_dashboard(c, placements=[{"id": "p", "source": w["key"], "values": {}}])
        assert d["placements"][0]["target"] == {"key": w["key"], "name": "Adder"}
        placed = f"/api/dashboards/{d['id']}/placements/p/run"
        assert outputs(placed, source="sum", inputs={"x": 7})["outputs"] == {"y": 17}
        kinds = {r["source"]["kind"] for r in c.get("/api/queue").json()["runs"]}
        assert kinds == {"layout", "dashboard"}

        c.delete(f"/api/layouts/{w['id']}")
        gone = c.get(f"/api/dashboards/{d['id']}").json()["placements"][0]["target"]
        # Why, beside its English, for the editor to translate (docs/architecture/i18n/README.md).
        assert gone["missing"] == "the widget is missing"
        assert gone["missing_said"] == {"id": "the widget is missing", "values": {}}


def test_widget_nodes_call_the_operations(tmp_path):
    with client(tmp_path) as c:
        made = run(
            c,
            doc(
                "mk",
                {
                    "root": grp(
                        [
                            node("n", "layouts.create", values={"name": "Clock"}),
                            node(
                                "u",
                                "layouts.update",
                                values={"changes": {"w": 2, "h": 2, "fit": False}},
                            ),
                            node("g", "layouts.get"),
                            OUT,
                        ],
                        [
                            link("n", "layout", "u", "layout"),
                            link("u", "layout", "g", "layout"),
                            link("g", "name", "out", "r"),
                        ],
                        outputs=[sock("r", "string", "R")],
                    )
                },
            ),
        )
        assert made["status"] == "succeeded", made
        assert made["outputs"] == {"r": "Clock"}
        (only,) = c.get("/api/layouts").json()["layouts"]
        assert (only["w"], only["h"], only["fit"]) == (2, 2, False)


def test_changes_written_as_json_that_doesn_t_parse_say_where():
    from jig.nodes.common import changes_with
    from jig.operations.errors import Invalid

    assert changes_with('{"w": 2}', {"h": 3}) == {"w": 2, "h": 3}
    with pytest.raises(Invalid) as e:
        changes_with('{"pages": [{"a": 1}}]}', {})
    assert "isn't valid JSON" in str(e.value) and "at character 20" in str(e.value)
    with pytest.raises(Invalid, match="must be an object"):
        changes_with("[1]", {})


def test_a_widget_s_height_fits_it_unless_it_s_given_rows(tmp_path):
    with client(tmp_path) as c:
        made = make_widget(c)
        assert made["fit"] is True  # an older widget, without it, fits too
        res = c.patch(f"/api/layouts/{made['id']}", json={"fit": False, "h": 5})
        assert res.status_code == 200, res.text
        assert (res.json()["fit"], res.json()["h"]) == (False, 5)


def test_one_binding_model_with_kinds_for_where_its_used():
    from jig import automations, bindings, tasks

    assert bindings.Binding(kind="event", field="time").model_dump() == {
        "kind": "event",
        "field": "time",
    }
    with pytest.raises(ValueError, match="needs field"):
        bindings.Binding(kind="event")
    # Nothing on screen to read when an automation or a task runs.
    with pytest.raises(ValueError, match="can't bind to a control"):
        automations.Automation.model_validate(
            {"inputs": {"x": {"kind": "control", "component": "c"}}}
        )
    with pytest.raises(ValueError, match="can't bind to a param"):
        tasks.Task.model_validate({"inputs": {"x": {"kind": "param", "param": "p"}}})
    # No event on a widget.
    with pytest.raises(ValueError, match="can't bind to a event"):
        widgets_mod().Layout.model_validate(
            {"sources": [{"inputs": {"x": {"kind": "event", "field": "time"}}}]}
        )
    got = bindings.unattended(
        {
            "a": bindings.Binding(value=1),
            "b": bindings.Binding(kind="event", field="title"),
            "c": bindings.Binding(kind="event", field="nope"),
            "d": bindings.Binding(),
        },
        {"title": "Hi"},
    )
    assert got == {"a": 1, "b": "Hi"}


def test_a_password_stays_out_of_the_runs_record_and_the_log(tmp_path):
    from helpers import IN, state

    with client(tmp_path) as c:
        echo = grp(
            [IN, node("up", "text.case", values={"case": "upper"}), OUT],
            [link("in", "x", "up", "string"), link("up", "string", "out", "y")],
            inputs=[sock("x", "string", "X", "")],
            outputs=[sock("y", "string", "Y")],
            name="Echo",
        )
        save(c, doc("echo", {"root": echo}, name="Echo"))
        bound = {"x": {"kind": "control", "component": "pw"}}
        w = make_widget(
            c,
            components=[{"id": "pw", "type": "password"}, {"id": "t", "type": "textfield"}],
            sources=[{"id": "s", "workflow": "lib:echo:root", "inputs": bound}],
        )
        ops = state(c).ops
        records: list[dict] = []
        ops.log.record = lambda kind, **f: records.append({"kind": kind, **f})

        def ran(url: str, **body) -> tuple[dict, str]:
            res = c.post(url, json=body)
            assert res.status_code == 200, res.text
            events = wait_run(c, res.json()["run"])
            return next(e for e in events if e["type"] == "result"), res.json()["run"]

        # The saved widget says it's a password's: the result is the widget's, the rest hidden.
        url = f"/api/layouts/{w['id']}/sources/s/run"
        result, run_id = ran(url, inputs={"x": "hunter2"})
        assert result["outputs"] == {"y": "HUNTER2"}
        seen = str([records, list(ops.log.entries), ops.runs.get(run_id).activity])
        assert "hunter2" not in seen and "•••" in seen
        # An unsaved one is the editor's to say; another input isn't hidden.
        to_text = {"x": {"kind": "control", "component": "t"}}
        unsaved = {"workflow": "lib:echo:root", "inputs": to_text}
        ran(url, inputs={"x": "visible"}, source=unsaved)
        ran(url, inputs={"x": "s3cret"}, source=unsaved, secret=["x"])
        seen = str([records, list(ops.log.entries)])
        assert "visible" in seen and "s3cret" not in seen
        # One too short to hide would turn up by chance in the rest, so it isn't (B41).
        _, run_id = ran(url, inputs={"x": "e"}, source=unsaved, secret=["x"])
        assert "•••" not in str(ops.runs.get(run_id).activity)


def test_a_password_stays_out_of_what_an_operation_a_node_calls_logs(tmp_path):
    """B45: Create Task logs the title it's given, which the run hides as its own lines."""
    from helpers import IN, state

    with client(tmp_path) as c:
        made = grp(
            [IN, node("ct", "tasks.create"), OUT],
            [link("in", "x", "ct", "title"), link("ct", "id", "out", "y")],
            inputs=[sock("x", "string", "X", "")],
            outputs=[sock("y", "string", "Y")],
            name="Make",
        )
        save(c, doc("make", {"root": made}, name="Make"))
        bound = {"x": {"kind": "control", "component": "pw"}}
        w = make_widget(
            c,
            components=[{"id": "pw", "type": "password"}],
            sources=[{"id": "s", "workflow": "lib:make:root", "inputs": bound}],
        )
        res = c.post(f"/api/layouts/{w['id']}/sources/s/run", json={"inputs": {"x": "hunter2"}})
        assert res.status_code == 200, res.text
        wait_run(c, res.json()["run"])
        lines = [e["message"] for e in state(c).ops.log.entries]
        assert "Created the task “•••”" in lines and "hunter2" not in str(lines)
