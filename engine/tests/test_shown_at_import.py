"""What runs when shown, at import (docs/library/sharing/importing.md#trust-at-import): a
dashboard's placements and a widget's data sources that run when shown or on a timer are listed with
what they run, the user's own workflows and widgets too, and arrive running only when asked unless
kept."""

from __future__ import annotations

from typing import Any

from test_import_export import client, doc
from test_never_by_any_route import package

from jig import sharing


def own() -> dict[str, Any]:
    """A workflow and a widget here: the widget runs the workflow when shown."""
    source = {"id": "s1", "name": "Mine", "workflow": "lib:mine:root", "update": "load"}
    widget = {"id": "own", "name": "Own", "sources": [source]}
    return package({"workflows": {"mine": doc("mine", "Mine Flow")}, "widgets": {"own": widget}})


def theirs() -> dict[str, Any]:
    """A dashboard that runs its workflow, one here, and a widget here when shown, and a widget
    whose source runs on a timer."""
    placements = [
        {"id": "p1", "source": "lib:fetch:root", "update": "load"},
        {"id": "p2", "source": "lib:mine:root", "title": "Mine", "update": "timer", "every": 60},
        {"id": "p3", "source": "layout:own"},
        {"id": "p4", "source": "lib:fetch:root"},  # Only when asked: nothing to list.
    ]
    source = {"id": "s1", "name": "Weather", "workflow": "lib:fetch:root"}
    source |= {"update": "timer", "every": 30}
    return package(
        {
            "workflows": {"fetch": doc("fetch", "Fetch")},
            "dashboards": {"board": {"id": "board", "name": "Board", "placements": placements}},
            "widgets": {"weather": {"id": "weather", "name": "Weather", "sources": [source]}},
        }
    )


def test_what_runs_when_shown_is_listed_and_runs_when_asked(tmp_path):
    c = client(tmp_path)
    here = {"data": own(), "keep_automations": True}
    assert c.post("/api/import", json={"allow_untrusted": True, **here}).status_code == 200
    acts = c.post("/api/import/inspect", json={"data": theirs()}).json()["acts"]
    shown = {a["id"]: a["shown"] for a in acts if "shown" in a}
    assert shown == {
        "board": [
            {"name": "Fetch", "runs": "Fetch", "every": None},
            {"name": "Mine", "runs": "Mine Flow", "every": 60},
            {"name": "Own", "runs": "Mine Flow", "every": None, "yours": True},
        ],
        "weather": [{"name": "Weather", "runs": "Fetch", "every": 30}],
    }
    done = c.post("/api/import", json={"allow_untrusted": True, "data": theirs()}).json()
    assert sorted(done["manual"], key=lambda x: x["id"]) == [
        {"kind": "dashboard", "id": "board", "count": 2},
        {"kind": "layout", "id": "weather", "count": 1},
    ]
    board = c.get("/api/dashboards/board").json()["placements"]
    assert [p["update"] for p in board] == ["manual"] * 4
    assert c.get("/api/layouts/weather").json()["sources"][0]["update"] == "manual"
    # The user's own widget is theirs: listed, and left as it is.
    assert c.get("/api/layouts/own").json()["sources"][0]["update"] == "load"
    # Made to run when asked is what importing does: the same file again is here as it is.
    again = c.post("/api/import/inspect", json={"data": theirs()}).json()
    assert {x["id"] for x in again["unchanged"]} >= {"board", "weather"}


def test_kept_they_run_when_shown(tmp_path):
    c = client(tmp_path)
    done = c.post(
        "/api/import", json={"allow_untrusted": True, "data": theirs(), "keep_automations": True}
    ).json()
    assert done["manual"] == []
    board = c.get("/api/dashboards/board").json()["placements"]
    assert [p["update"] for p in board] == ["load", "timer", "manual", "manual"]
    assert c.get("/api/layouts/weather").json()["sources"][0]["update"] == "timer"


def live_workspace() -> dict[str, Any]:
    """A workspace whose node editor shows the package's workflow with Live on, and an area
    showing another editor whose node editor's state has it on too."""
    node = {"workflow": "fetch", "live": True}
    tiled = {
        "kind": "split",
        "a": {"kind": "area", "id": "a1", "type": "node", "spaces": {"node": node}},
        "b": {"kind": "area", "id": "a2", "type": "files", "spaces": {"node": dict(node)}},
    }
    ws = sharing.workspace_document({"id": "ws-live", "name": "Live", "root": tiled})
    return package({"workflows": {"fetch": doc("fetch", "Fetch")}, "workspaces": {"ws-live": ws}})


def _lives(c, done) -> list[Any]:
    [ws] = done["workspaces"]
    return [s.get("live") for s in sharing.workspaces.live_editors(ws)] + [
        a["spaces"]["node"].get("live") for a in (ws["root"]["a"], ws["root"]["b"])
    ]


def test_a_workspaces_live_node_editors_are_listed_and_arrive_off(tmp_path):
    c = client(tmp_path)
    acts = c.post("/api/import/inspect", json={"data": live_workspace()}).json()["acts"]
    assert [a["live"] for a in acts if a["kind"] == "workspaces"] == [["Fetch", "Fetch"]]
    done = c.post("/api/import", json={"allow_untrusted": True, "data": live_workspace()}).json()
    assert [m["count"] for m in done["manual"] if m["kind"] == "workspace"] == [2]
    assert _lives(c, done) == [False, False]


def test_kept_a_workspaces_live_stays_on(tmp_path):
    c = client(tmp_path)
    body = {"allow_untrusted": True, "data": live_workspace(), "keep_automations": True}
    done = c.post("/api/import", json=body).json()
    assert done["manual"] == [] and _lives(c, done) == [True, True, True, True]


def test_a_restored_layouts_live_node_editors_arrive_off(tmp_path):
    c = client(tmp_path)
    node = {"workflow": "fetch", "live": True}
    area = {"kind": "area", "id": "a1", "type": "node", "spaces": {"node": node}}
    layout = {"version": 1, "workspaces": [{"id": "w", "name": "W", "root": area}]}
    backup = {**package({"layout": layout}), "kind": "backup"}
    body = {"allow_untrusted": True, "data": backup, "layout": True}
    assert c.post("/api/import", json=body).json()["layout"]
    saved = c.get("/api/layout").json()
    assert sharing.workspaces.live_editors(saved) == []
    assert c.post("/api/import", json={**body, "keep_automations": True}).json()["layout"]
    assert len(sharing.workspaces.live_editors(c.get("/api/layout").json())) == 1


def test_a_dashboards_node_editor_with_live_on_is_listed_and_arrives_off(tmp_path):
    c = client(tmp_path)
    node = {"workflow": "fetch", "live": True}
    area = {"kind": "area", "id": "a1", "type": "node", "spaces": {"node": node}}
    board = {"id": "board", "name": "Board", "placements": [{"id": "p1", "source": "area"}]}
    board["placements"][0]["area"] = area
    data = package({"workflows": {"fetch": doc("fetch", "Fetch")}, "dashboards": {"board": board}})
    acts = c.post("/api/import/inspect", json={"data": data}).json()["acts"]
    assert [a["live"] for a in acts if a["kind"] == "dashboards"] == [["Fetch"]]
    done = c.post("/api/import", json={"allow_untrusted": True, "data": data}).json()
    assert done["manual"] == [{"kind": "dashboard", "id": "board", "count": 1}]
    saved = c.get("/api/dashboards/board").json()
    assert saved["placements"][0]["area"]["spaces"]["node"]["live"] is False
    c = client(tmp_path / "kept")
    kept = {"allow_untrusted": True, "data": data, "keep_automations": True}
    assert c.post("/api/import", json=kept).status_code == 200
    assert len(sharing.workspaces.live_editors(c.get("/api/dashboards/board").json())) == 1
