"""What exports leave out (docs/library/sharing/exporting.md#what-exports-leave-out): a workspace's
content view state, and the catalogues tool entries name unless *Include tools' catalogues*."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from helpers import link, node, sock, state, unzipped
from test_import_export import client, doc, linking, run

from jig import sharing
from jig.agents import Agent
from jig.sharing.views import CONTENT

ROOT = Path(__file__).resolve().parents[2]


def ok(res: Any) -> Any:
    assert res.status_code == 200, res.text
    return res.json()


def workspace() -> dict:
    """Two areas, each with where it was in its content and how it's presented."""
    node_area = {
        "kind": "area",
        "id": "a1",
        "type": "node",
        "spaces": {
            "node": {
                "workflow": "main",
                "toolbar": True,
                "tab": "node",
                "views": {"main:root": {"x": 1, "y": 2, "zoom": 3}},
                "paths": {"main": [{"group": "g"}]},
            },
            "files": {"path": "/home/someone/private", "selected": ["a.txt"], "sidebar": True},
        },
        "settings": {"node": {"header_hidden": True}},
        "back": [{"type": "files", "space": {"path": "/home/someone"}, "label": "Files"}],
    }
    chat_area = {
        "kind": "area",
        "id": "a2",
        "type": "chat",
        "spaces": {
            "chat": {
                "chat": "c1",
                "draft": "Dear diary",
                "files": ["Taxes/2026.pdf"],
                "agent": "agent:helper",
                "list": True,
            },
            "chats": {"selected": "c1", "search": "secret", "filter": "all", "closed": []},
        },
    }
    root = {"kind": "split", "id": "s", "dir": "row", "ratio": 0.5, "a": node_area}
    root["b"] = {**root, "id": "s2", "a": chat_area, "b": {**chat_area, "id": "a3"}}
    return {"id": "ws", "name": "Mine", "root": root}


def test_an_exported_workspace_leaves_out_where_its_editors_were(tmp_path):
    c = client(tmp_path)
    ok(c.put("/api/workflows/main", json=doc("main", "Main")))
    ws = workspace()
    pkg = unzipped(c.post("/api/export", json={"workflows": ["main"], "workspaces": [ws]}))
    root = pkg["contents"]["workspaces"]["ws"]["root"]
    a1 = root["a"]
    assert a1["spaces"]["node"] == {"workflow": "main", "toolbar": True, "tab": "node"}
    assert a1["spaces"]["files"] == {"sidebar": True}
    assert a1["settings"] == {"node": {"header_hidden": True}}
    assert "back" not in a1
    # Nested splits too.
    for a in (root["b"]["a"], root["b"]["b"]):
        assert a["spaces"]["chat"] == {"agent": "agent:helper", "list": True}
        assert a["spaces"]["chats"] == {"filter": "all", "closed": []}
    # What was sent is left as it was.
    assert ws["root"]["a"]["spaces"]["node"]["views"]

    # A backup keeps the window whole: it's the user's own.
    saved = {"version": 1, "workspaces": [ws], "active": "ws"}
    ok(c.put("/api/layout", json=saved))
    backup = unzipped(c.post("/api/backup", json={}))
    kept = backup["contents"]["layout"]["workspaces"][0]["root"]["a"]
    assert kept["spaces"]["files"]["path"] == "/home/someone/private"
    assert kept["back"]


def test_an_exported_canvas_leaves_out_where_each_windows_editors_were(tmp_path):
    """A canvas workspace (docs/editors/window/canvases.md): each window's tree, as a
    tiled workspace's; its rectangles and view go with it."""
    c = client(tmp_path)
    tiled = workspace()
    win = {"id": "cw1", "x": -40, "y": 10, "w": 900, "h": 500, "root": tiled["root"]}
    ws = {
        "id": "ws",
        "name": "Board",
        "canvas": {"windows": [win], "view": {"x": 1, "y": 2, "zoom": 0.5}},
    }
    pkg = unzipped(c.post("/api/export", json={"workspaces": [ws]}))
    sent = pkg["contents"]["workspaces"]["ws"]
    assert "root" not in sent
    assert sent["canvas"]["view"] == {"x": 1, "y": 2, "zoom": 0.5}
    shown = sent["canvas"]["windows"][0]
    assert (shown["id"], shown["x"], shown["y"], shown["w"], shown["h"]) == (
        "cw1",
        -40,
        10,
        900,
        500,
    )
    assert shown["root"]["a"]["spaces"]["node"] == {
        "workflow": "main",
        "toolbar": True,
        "tab": "node",
    }
    assert "back" not in shown["root"]["a"]
    assert win["root"]["a"]["spaces"]["node"]["views"]


def test_an_exported_canvas_keeps_its_own_areas_settings(tmp_path):
    """A canvas's own area (docs/editors/window/canvases.md#the-canvass-header): its header and view
    options go with it; anything that isn't a canvas's area is dropped."""
    c = client(tmp_path)
    win = {"id": "cw1", "x": 0, "y": 0, "w": 900, "h": 500, "root": workspace()["root"]}
    settings = {"canvas": {"header_bottom": True, "view": {"grid": False}}}
    area = {"kind": "area", "id": "a_c", "type": "canvas", "spaces": {}, "settings": settings}
    area["back"] = [{"type": "canvas", "space": None, "label": "Canvas"}]
    boards = [
        {"id": "ws", "name": "Board", "canvas": {"windows": [win], "view": {}, "area": area}},
        {
            "id": "ws2",
            "name": "Other",
            "canvas": {"windows": [win], "view": {}, "area": {**area, "type": "node"}},
        },
    ]
    pkg = unzipped(c.post("/api/export", json={"workspaces": boards}))
    sent = pkg["contents"]["workspaces"]
    assert sent["ws"]["canvas"]["area"]["settings"] == settings
    assert "back" not in sent["ws"]["canvas"]["area"]
    assert "area" not in sent["ws2"]["canvas"]


def test_every_editor_type_names_what_it_leaves_out():
    """`CONTENT` has every editor type the window has (src/lib/app/layout.svelte.ts)."""
    text = (ROOT / "src/lib/app/layout.svelte.ts").read_text()
    union = re.search(r"export type EditorType = ([^;]+);", text)
    assert union
    types = set(re.findall(r"'([a-z0-9]+)'", union.group(1)))
    assert types == set(CONTENT)


def agent_with_catalogue(c: Any, ops: Any) -> str:
    """An agent whose tools are a catalogue, AI, holding a workflow asset in AI/Text that
    links another; and one asset elsewhere."""
    cat = ok(c.post("/api/catalogues", json={"path": "AI/Text"}))["catalogue"]
    other = ok(c.post("/api/catalogues", json={"path": "Elsewhere"}))["catalogue"]
    ok(c.put("/api/workflows/helper", json=doc("helper", "Helper")))
    tool = linking("tool", "Tool", "helper")
    tool["groups"]["root"]["asset"] = {"catalogue": cat["id"]}
    ok(c.put("/api/workflows/tool", json=tool))
    far = doc("far", "Far")
    far["groups"]["root"]["asset"] = {"catalogue": other["id"]}
    ok(c.put("/api/workflows/far", json=far))
    ai = ops.library.catalogue("AI")["id"]
    tools = [{"kind": "catalogue", "ref": ai}]
    # Saved as it is: its behaviour, a default, isn't here.
    ops.agents.put(Agent(id="writer", name="Writer", values={"agent_tools": tools}))
    return "agent:writer"


def test_tools_catalogues_go_only_when_ticked(tmp_path):
    c = client(tmp_path)
    ops = state(c).ops
    key = agent_with_catalogue(c, ops)

    plain = unzipped(c.post("/api/export", json={"items": [key]}))
    assert plain["contents"]["workflows"] == {}
    ticked = unzipped(c.post("/api/export", json={"items": [key], "tool_catalogues": True}))
    # The catalogue's workflows, those under it, and what each uses; not those elsewhere.
    assert set(ticked["contents"]["workflows"]) == {"tool", "helper"}
    assert [x["path"] for x in ticked["contents"]["catalogues"]] == ["AI", "AI/Text"]

    # Without its sub-catalogues, AI holds none.
    ai = ops.library.catalogue("AI")["id"]
    narrow = [{"kind": "catalogue", "ref": ai, "children": False}]
    ops.agents.put(Agent(id="writer", name="Writer", values={"agent_tools": narrow}))
    alone = unzipped(c.post("/api/export", json={"items": [key], "tool_catalogues": True}))
    assert alone["contents"]["workflows"] == {}

    # A skill's tools, in its front matter, are followed the same way.
    skill = ok(c.post("/api/skills", json={"name": "Notes"}))
    sid = skill["key"].removeprefix("skill:")
    ok(c.patch(f"/api/skills/{sid}", json={"tools": [{"kind": "catalogue", "ref": ai}]}))
    got = unzipped(c.post("/api/export", json={"items": [skill["key"]], "tool_catalogues": True}))
    assert set(got["contents"]["workflows"]) == {"tool", "helper"}


def test_the_export_nodes_include_tools_catalogues(tmp_path):
    c = client(tmp_path)
    ops = state(c).ops
    key = agent_with_catalogue(c, ops)
    # A workflow naming the agent.
    named = node("a", "input.string", values={"string": key})
    ok(c.put("/api/workflows/main", json=doc("main", "Main", [named])))

    def exported(type_: str, values: dict) -> set[str]:
        d = doc(
            "w",
            "W",
            [node("n", type_, values=values)],
            [link("n", "path", "out", "r")],
            [sock("r", "string", "R")],
        )
        got = run(c, d)["outputs"]
        assert "error" not in got, got
        with sharing.open_file(Path(got["r"])) as pkg:
            return set(pkg.contents["workflows"])

    base = {"workflow": "main", "path": "out/main.jig"}
    assert exported("workflows.export", base) == {"main"}
    ticked = {**base, "tool_catalogues": True}
    assert exported("workflows.export", ticked) == {"main", "tool", "helper"}
    # Share Assets has it too, off.
    share = next(n for n in ok(c.get("/api/nodes"))["nodes"] if n["id"] == "sharing.share")
    [given] = [i for i in share["inputs"] if i["id"] == "tool_catalogues"]
    assert given["default"] is False
