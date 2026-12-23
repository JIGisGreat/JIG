"""Sharing an app (docs/editors/dashboard/apps.md#sharing-an-app): a dashboard's package carries
what its wires run, its nested dashboards too, and trust at import lists what its wires run when
it's shown, after what runs by itself."""

from __future__ import annotations

from typing import Any

from helpers import unzipped
from test_import_export import client, doc
from test_never_by_any_route import package


def test_a_package_of_an_app_carries_what_its_wires_run(tmp_path):
    c = client(tmp_path)
    for wid, name in (("fetch", "Fetch"), ("save", "Save"), ("inner", "Inner Flow")):
        c.put(f"/api/workflows/{wid}", json=doc(wid, name))
    inner = c.post(
        "/api/dashboards",
        json={"name": "Inner", "placements": [{"id": "i", "source": "lib:inner:root"}]},
    ).json()
    nested = {"type": "dashboard", "spaces": {"dashboard": {"dashboard": inner["key"]}}}
    finished = {"event": "finished", "placement": "b", "do": "run"}
    placements = [
        {"id": "a", "source": "lib:fetch:root", "actions": [finished]},
        {"id": "b", "source": "lib:save:root", "x": 4},
        {"id": "n", "source": "area", "area": nested, "x": 8},
    ]
    outer = c.post("/api/dashboards", json={"name": "Outer", "placements": placements})
    assert outer.status_code == 200, outer.text

    pkg = unzipped(c.post("/api/export", json={"items": [outer.json()["key"]]}))
    got = pkg["contents"]
    assert set(got["workflows"]) == {"fetch", "save", "inner"}
    assert set(got["dashboards"]) == {outer.json()["id"], inner["id"]}


SEND = {"event": "done", "placement": "b", "input": "x", "value": {"kind": "static", "value": 1}}


def app() -> dict[str, Any]:
    """A dashboard whose form runs when shown, its Finished wired to run another form, whose
    Finished asks a chat to send; a widget here whose source runs when shown, its event wired to
    refresh the package's widget (one of whose sources runs nothing) and to send a form a value;
    and a press, the viewer's, wired to run a form."""
    theirs = {"id": "s1", "name": "Theirs", "workflow": "lib:save:root"}
    empty = {"id": "s2", "name": "Empty", "workflow": ""}
    done = [{"id": "done", "source": "s1"}]
    chat = {"type": "chat", "spaces": {}, "settings": {}}
    placements = [
        {"id": "a", "source": "lib:fetch:root", "title": "Start", "update": "load"}
        | {"actions": [{"event": "finished", "placement": "b", "do": "run"}]},
        {"id": "b", "source": "lib:save:root"}
        | {"actions": [{"event": "finished", "placement": "c", "do": "send"}]},
        {"id": "c", "source": "area", "title": "Talk", "area": chat},
        {"id": "w", "source": "layout:own"}
        | {"actions": [{"event": "done", "placement": "t", "do": "refresh"}, SEND]},
        {"id": "t", "source": "layout:theirs"},
        {"id": "press", "source": "layout:theirs"}
        | {"actions": [{"event": "pressed", "placement": "b", "do": "run"}]},
    ]
    return package(
        {
            "workflows": {"fetch": doc("fetch", "Fetch"), "save": doc("save", "Save")},
            "dashboards": {"app": {"id": "app", "name": "App", "placements": placements}},
            "widgets": {
                "theirs": {"id": "theirs", "name": "Theirs", "sources": [theirs, empty]}
                | {"events": done}
            },
        }
    )


def with_own_widget(tmp_path):
    """An engine with a widget of its own whose data source runs when shown."""
    c = client(tmp_path)
    own = {"id": "s1", "name": "Mine", "workflow": "lib:fetch:root", "update": "load"}
    done = [{"id": "done", "source": "s1"}]
    widget = {"id": "own", "name": "Own", "sources": [own], "events": done}
    here = package({"workflows": {"fetch": doc("fetch", "Fetch")}, "widgets": {"own": widget}})
    assert (
        c.post(
            "/api/import", json={"allow_untrusted": True, "data": here, "keep_automations": True}
        ).status_code
        == 200
    )
    return c


def test_what_wires_run_when_shown_is_listed(tmp_path):
    c = with_own_widget(tmp_path)

    acts = c.post("/api/import/inspect", json={"data": app()}).json()["acts"]
    shown = next(a["shown"] for a in acts if a["id"] == "app")
    assert shown == [
        {"name": "Start", "runs": "Fetch", "every": None},
        {"name": "Own", "runs": "Fetch", "every": None, "yours": True},
        {"name": "Save", "after": "Start", "every": None, "runs": "Save"},
        {"name": "Talk", "after": "Save", "every": None, "editor": "chat", "does": "send"},
        {"name": "Theirs", "after": "Own", "every": None, "yours": True, "runs": "Save"},
    ]


def test_the_wires_after_a_widget_here_are_removed_unless_kept(tmp_path):
    """The user's widget runs when shown as it is, so the package's wires after it would run
    the package's workflows unasked; what they send runs nothing, and stays."""
    c = with_own_widget(tmp_path)
    res = c.post(
        "/api/import", json={"allow_untrusted": True, "data": app(), "conflict": "replace"}
    )
    assert res.status_code == 200, res.text
    got = {p["id"]: p for p in c.get("/api/dashboards/app").json()["placements"]}
    assert got["w"]["actions"] == [SEND]
    assert got["a"]["update"] == "manual" and got["a"]["actions"]
    assert got["press"]["actions"]

    kept = {"data": app(), "conflict": "replace", "keep_automations": True}
    res = c.post("/api/import", json={"allow_untrusted": True, **kept})
    assert res.status_code == 200, res.text
    w = next(p for p in c.get("/api/dashboards/app").json()["placements"] if p["id"] == "w")
    assert w["actions"] == app_placement("w")["actions"]


def app_placement(pid: str) -> dict[str, Any]:
    return next(p for p in app()["contents"]["dashboards"]["app"]["placements"] if p["id"] == pid)
