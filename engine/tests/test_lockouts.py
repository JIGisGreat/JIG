"""Saved documents that would lock the window or every run out of them are refused when they're
written, and a layout that can't be used is set aside rather than saved over
(docs/editors/window/workspaces.md#a-layout-that-cant-be-read)."""

from __future__ import annotations

import json

from helpers import node, sock
from test_import_export import client, doc, linking

from jig.layout_file import MAX_NESTING


def sockets(*ids: str) -> list:
    return [sock(i, "string") for i in ids]


def test_a_workflow_with_a_socket_id_twice_is_refused(tmp_path):
    c = client(tmp_path)
    d = doc("w", outputs=sockets("so_1", "so_1"))
    res = c.put("/api/workflows/w", json=d)
    assert res.status_code == 400 and "output socket 'so_1' twice" in res.json()["detail"]
    d = doc("w", outputs=sockets("so_1", "so_2"))
    assert c.put("/api/workflows/w", json=d).status_code == 200


def test_a_workflow_with_a_node_id_twice_is_refused(tmp_path):
    c = client(tmp_path)
    d = doc("w", nodes=[node("a", "input.string"), node("a", "input.string")])
    res = c.put("/api/workflows/w", json=d)
    assert res.status_code == 400 and "node 'a' twice" in res.json()["detail"]


def test_a_group_inside_itself_is_refused_but_other_links_are_not(tmp_path):
    c = client(tmp_path)
    assert c.put("/api/workflows/tool", json=doc("tool", "Tool")).status_code == 200
    assert c.put("/api/workflows/main", json=linking("main", "Main", "tool")).status_code == 200
    # Tool now links its own root: it would contain itself.
    own = linking("tool", "Tool", "tool")
    res = c.put("/api/workflows/tool", json=own)
    assert res.status_code == 400 and "contain itself" in res.json()["detail"]
    # Through another: tool links main, which links tool.
    res = c.put("/api/workflows/tool", json=linking("tool", "Tool", "main"))
    assert res.status_code == 400 and "contain itself" in res.json()["detail"]
    # A local cycle of groups.
    d = doc("loop", nodes=[node("g", "core.group", group="other")])
    d["groups"]["other"] = {
        "name": "Other",
        "interface": {"inputs": [], "outputs": []},
        "nodes": [node("h", "core.group", group="root")],
        "links": [],
    }
    assert "contain itself" in c.put("/api/workflows/loop", json=d).json()["detail"]


def test_a_layout_that_isnt_json_is_set_aside_and_said(tmp_path):
    c = client(tmp_path)
    path = tmp_path / "config" / "layout.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"version": 1, "workspaces": [')
    got = c.get("/api/layout").json()
    assert got == {"set_aside": "layout.json.bad"}
    assert (path.parent / "layout.json.bad").read_text() == '{"version": 1, "workspaces": ['
    # A second one doesn't write over the first.
    path.write_text("[1]")
    assert c.get("/api/layout").json() == {"set_aside": "layout.json.bad-2"}
    assert (path.parent / "layout.json.bad").read_text().startswith('{"version"')


def test_set_aside_keeps_a_copy_and_startup_is_the_shipped_set(tmp_path, monkeypatch):
    from test_defaults import shipped

    from jig import sharing

    folder = tmp_path / "shipped"
    shipped(folder)
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", folder)
    c = client(tmp_path / "home")
    tmp_path = tmp_path / "home"
    (tmp_path / "config" / "layout.json").unlink()
    assert c.post("/api/layout/set-aside").json() == {"kept": None}
    layout = {"version": 2, "workspaces": [], "active": "x"}
    c.put("/api/layout", json=layout)
    kept = c.post("/api/layout/set-aside").json()["kept"]
    assert kept == "layout.json.bad"
    assert json.loads((tmp_path / "config" / kept).read_text()) == layout
    startup = c.get("/api/layout/startup").json()
    assert startup["version"] == 1 and startup["workspaces"]
    assert startup["active"] == startup["workspaces"][0]["id"]
    assert [w["name"] for w in startup["workspaces"]][-1] == "Layout"


def test_a_deep_layout_is_served_or_refused_never_saved_unservable(tmp_path):
    c = client(tmp_path)

    def tree(depth: int) -> dict:
        node: dict = {"kind": "area", "id": "leaf", "type": "info", "spaces": {}}
        for i in range(depth):
            node = {
                "kind": "split",
                "id": f"s{i}",
                "dir": "row",
                "ratio": 0.5,
                "a": node,
                "b": {"kind": "area", "id": f"b{i}", "type": "info", "spaces": {}},
            }
        return node

    def layout(depth: int) -> dict:
        return {
            "version": 1,
            "active": "w",
            "workspaces": [{"id": "w", "name": "W", "root": tree(depth)}],
        }

    ok = layout((MAX_NESTING - 4) // 2 - 1)
    assert c.put("/api/layout", json=ok).status_code == 200
    assert c.get("/api/layout").status_code == 200
    assert c.put("/api/layout", json=layout(MAX_NESTING)).status_code == 422
    assert c.get("/api/layout").status_code == 200


def test_a_deep_layout_already_on_disk_is_set_aside_not_a_500(tmp_path):
    c = client(tmp_path)
    path = tmp_path / "config" / "layout.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    for depth in (MAX_NESTING + 50, 5000):  # served by Python's parser, then past it
        path.write_text('{"a":' * depth + "1" + "}" * depth)
        res = c.get("/api/layout")
        assert res.status_code == 200 and res.json()["set_aside"].startswith("layout.json.bad")
