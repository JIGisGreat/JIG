"""Names from before a rename, read up (`jig/old_names.py`): F20d's widgets as layouts."""

import json

from helpers import OUT, link, node, sock
from test_agents import client
from test_assets import doc, grp

from jig.migrate import migrate
from jig.paths import Paths

WIDGET = {
    "format": "jig.widget",
    "version": 3,
    "id": "weather",
    "name": "Weather",
    "layout": {"padding": {"kind": "static", "value": "md"}},
    "components": [{"id": "t", "type": "text"}],
}


def test_a_widget_saved_before_f20d_is_a_layout_where_it_s_used(tmp_path):
    paths = Paths.under(tmp_path)
    (paths.data / "widgets").mkdir(parents=True)
    (paths.data / "widgets" / "weather.json").write_text(json.dumps(WIDGET))
    (paths.data / "dashboards").mkdir()
    board = {
        "format": "jig.dashboard",
        "id": "b",
        "placements": [{"id": "p", "source": "widget:weather"}],
    }
    (paths.data / "dashboards" / "b.json").write_text(json.dumps(board))
    area = {
        "kind": "area",
        "id": "a1",
        "type": "widget",
        "spaces": {
            "widget": {"widget": "widget:weather", "tab": "widget"},
            "assets": {"kinds_hidden": ["widget", "agent"]},
        },
        "settings": {"widget": {"open": True}},
    }
    paths.layout.parent.mkdir(parents=True, exist_ok=True)
    paths.layout.write_text(json.dumps({"version": 1, "workspaces": [{"id": "w", "root": area}]}))
    with client(tmp_path) as c:
        # Its folder is layouts', and it's a widget whose Background and Padding are its surface.
        assert not (paths.data / "widgets").exists()
        (got,) = c.get("/api/layouts").json()["layouts"]
        assert got["key"] == "layout:weather" and got["type"] == "widget"
        assert got["surface"] == {"padding": {"kind": "static", "value": "md"}}
        # A dashboard places it by its new key.
        placed = c.get("/api/dashboards/b").json()["placements"][0]
        assert placed["source"] == "layout:weather" and placed["target"]["name"] == "Weather"
        # An area showing the Layout Editor shows the Layout Editor, with what it showed.
        (ws,) = c.get("/api/layout").json()["workspaces"]
        root = ws["root"]
        assert root["type"] == "layout" and root["settings"] == {"layout": {"open": True}}
        assert root["spaces"]["layout"] == {"layout": "layout:weather", "tab": "layout"}
        assert root["spaces"]["assets"]["kinds_hidden"] == ["layout", "agent"]
        # A key typed the old way still finds it.
        assert c.get("/api/layouts/widget:weather").json()["name"] == "Weather"


def test_a_workflow_s_widget_nodes_are_layout_nodes():
    old = doc(
        "w",
        {
            "root": grp(
                [
                    node("g", "widgets.get", values={"widget": "widget:weather"}),
                    node("u", "widgets.update", values={"layout": {}}),
                    OUT,
                ],
                [link("g", "widget", "u", "widget"), link("u", "widget", "out", "r")],
                outputs=[sock("r", "string", "R")],
            )
        },
    )
    old["version"] = 11
    old["groups"]["root"]["nodes"][1]["items"] = {"fields": [{"id": "layout", "name": "Layout"}]}
    got = migrate(old)["groups"]["root"]
    g, u = got["nodes"][:2]
    assert (g["type"], g["values"]) == ("layouts.get", {"layout": "layout:weather"})
    assert (u["type"], u["values"]) == ("layouts.update", {"surface": {}})
    assert u["items"]["fields"] == [{"id": "surface", "name": "Surface"}]
    assert [(lk["from"], lk["to"]) for lk in got["links"]] == [
        (["g", "layout"], ["u", "layout"]),
        (["u", "layout"], ["out", "r"]),
    ]


def test_a_widget_s_file_imports_as_a_layout(tmp_path):
    with client(tmp_path) as c:
        (tmp_path / "w.json").write_text(json.dumps(WIDGET))
        res = c.post(
            "/api/import", json={"allow_untrusted": True, "path": str(tmp_path / "w.json")}
        )
        assert res.status_code == 200, res.text
        assert c.get("/api/layouts/weather").json()["surface"]["padding"]["value"] == "md"
