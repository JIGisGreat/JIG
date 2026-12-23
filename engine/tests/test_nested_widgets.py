"""A widget as a component
(docs/editors/layout-editor/interface-and-bindings.md#a-widget-in-a-widget): a Widget component
shows another widget, its parameters bound as properties are; one that would hold itself, however
deep, is refused; its data sources run through the placement of the widget that holds it. A Repeat
component shows one for each item of a list, and is followed as a Widget is (#one-for-each-item)."""

import json

from test_agents import client, save, wait_run
from test_assets import ADD_TEN, doc
from test_dashboards import make_dashboard
from test_layouts import make_widget


def holding(key: str, cid: str = "w", **fields) -> dict:
    return {"id": cid, "type": "widget", "widget": key, **fields}


def test_a_widget_component_shows_another_and_binds_its_parameters(tmp_path):
    with client(tmp_path) as c:
        inner = make_widget(c, name="Weather", parameters=[{"id": "city", "name": "City"}])
        params = {"city": {"kind": "param", "param": "where"}}
        outer = make_widget(
            c,
            name="Home",
            parameters=[{"id": "where", "name": "Where"}],
            components=[holding(inner["id"], params=params), {"id": "t", "type": "text"}],
        )
        # Its widget is kept by key, however it was given, and what other components lack
        # isn't written.
        got = outer["components"]
        assert got[0]["widget"] == inner["key"] and got[0]["params"] == params
        assert "widget" not in got[1] and "params" not in got[1]
        saved = json.loads((tmp_path / "data" / "layouts" / f"{outer['id']}.json").read_text())
        assert "params" not in saved["components"][1]
        # One with none chosen yet is kept too.
        assert make_widget(c, components=[{"id": "w", "type": "widget"}])["components"]

        # Only a Widget component shows a widget, and its parameters bind as properties do.
        card = {**holding(inner["key"]), "type": "card"}
        res = c.post("/api/layouts", json={"components": [card]})
        assert res.status_code == 400 and "isn't a Widget" in res.json()["detail"]
        bad = holding(inner["key"], params={"city": {"kind": "event", "field": "x"}})
        assert c.post("/api/layouts", json={"components": [bad]}).status_code == 400


def test_a_widget_that_would_hold_itself_is_refused(tmp_path):
    with client(tmp_path) as c:
        a = make_widget(c, name="A")
        res = c.patch(f"/api/layouts/{a['id']}", json={"components": [holding(a["key"])]})
        assert res.status_code == 400 and "would hold itself" in res.json()["detail"]
        # However deep: A holds B, B holds C, and C can't hold A.
        b = make_widget(c, name="B", components=[holding(a["key"])])
        cc = make_widget(c, name="C", components=[holding(b["key"])])
        res = c.patch(f"/api/layouts/{a['id']}", json={"components": [holding(cc["key"])]})
        assert res.status_code == 400
        assert res.json()["detail"] == "“A” can't show “C”: that holds “A”, so it would hold itself"
        # The same widget twice, or one that's missing, is no loop.
        twice = [holding(a["key"], "x"), holding(a["key"], "y"), holding("layout:gone", "z")]
        assert c.patch(f"/api/layouts/{cc['id']}", json={"components": twice}).status_code == 200


def test_a_nested_widget_s_source_runs_through_the_placement(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
        source = {"id": "sum", "name": "Sum", "workflow": "lib:addten:root"}
        inner = make_widget(c, name="Inner", sources=[source])
        middle = make_widget(c, name="Middle", components=[holding(inner["key"], "i")])
        outer = make_widget(c, name="Outer", components=[holding(middle["key"], "m")])
        d = make_dashboard(c, placements=[{"id": "p", "source": outer["key"]}])
        url = f"/api/dashboards/{d['id']}/placements/p/run"

        res = c.post(url, json={"source": "sum", "inputs": {"x": 5}, "path": ["m", "i"]})
        assert res.status_code == 200, res.text
        events = wait_run(c, res.json()["run"])
        assert next(e for e in events if e["type"] == "result")["outputs"] == {"y": 15}
        # The queue names the dashboard it's shown on.
        (queued,) = c.get("/api/queue").json()["runs"]
        assert queued["source"]["kind"] == "dashboard" and queued["source"]["placement"] == "p"

        # Only what the placed widget holds, down the path.
        assert c.post(url, json={"source": "sum", "path": ["nope"]}).status_code == 404
        assert c.post(url, json={"source": "sum", "path": ["m"]}).status_code == 404
        c.delete(f"/api/layouts/{inner['id']}")
        res = c.post(url, json={"source": "sum", "path": ["m", "i"]})
        assert res.status_code == 404 and "missing" in res.json()["detail"]


def test_a_repeat_shows_a_widget_and_is_followed_as_a_widget_is(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
        source = {"id": "sum", "name": "Sum", "workflow": "lib:addten:root"}
        entry = make_widget(c, name="Entry", parameters=[{"id": "title"}], sources=[source])
        items = {"items": {"kind": "static", "value": [{"title": "One"}, {"title": "Two"}]}}
        feed = make_widget(
            c, name="Feed", components=[holding(entry["key"], "r", type="repeat", props=items)]
        )
        got = feed["components"][0]
        assert got["type"] == "repeat" and got["widget"] == entry["key"]

        # One that would hold itself through a Repeat is refused as through a Widget.
        res = c.patch(
            f"/api/layouts/{entry['id']}",
            json={"components": [holding(feed["key"], type="repeat")]},
        )
        assert res.status_code == 400 and "would hold itself" in res.json()["detail"]

        # Its items' widget's sources run through the placement, the path naming the Repeat.
        d = make_dashboard(c, placements=[{"id": "p", "source": feed["key"]}])
        url = f"/api/dashboards/{d['id']}/placements/p/run"
        res = c.post(url, json={"source": "sum", "inputs": {"x": 1}, "path": ["r"]})
        assert res.status_code == 200, res.text
        events = wait_run(c, res.json()["run"])
        assert next(e for e in events if e["type"] == "result")["outputs"] == {"y": 11}
