"""A canvas workspace as it's shared (docs/editors/window/canvases.md): its windows,
notes, frames, annotations and view, as the window reads them, through an export and an import."""

from __future__ import annotations

from helpers import unzipped, uploaded
from test_import_export import client


def test_a_canvas_workspace_imports_with_its_windows(tmp_path):
    """A canvas (docs/editors/window/canvases.md) keeps its windows and view; what isn't
    a window is dropped, and so is a second window with an id already used; a zoom out of range is
    brought into it, and a window keeps its name and whether it's a widget's."""
    c = client(tmp_path)
    area = {"kind": "area", "id": "a", "type": "node", "spaces": {}}
    windows = [
        {"id": "cw1", "x": 10, "y": 20, "w": 300, "h": 200, "root": area, "name": " Plans "},
        {"id": "cw2", "x": "far", "root": area, "name": 7, "widget": "yes"},
        {"id": "cw3", "root": area, "widget": True},
        {"x": 0, "root": area},
        {"id": "cw1", "x": 99, "root": area},
        "not a window",
    ]
    ws = {"id": "ws_c", "name": "Board", "canvas": {"windows": windows, "view": {"zoom": 99}}}
    pkg = unzipped(c.post("/api/export", json={"workspaces": [ws]}))
    r = c.post("/api/import", json={"allow_untrusted": True, **uploaded(c, pkg["zip"])}).json()
    canvas = r["workspaces"][0]["canvas"]
    assert [w["id"] for w in canvas["windows"]] == ["cw1", "cw2", "cw3"]
    assert canvas["windows"][2]["widget"] is True and "widget" not in canvas["windows"][1]
    assert canvas["windows"][1]["x"] == 0 and canvas["windows"][1]["w"] == 800
    assert canvas["windows"][0]["name"] == "Plans" and "name" not in canvas["windows"][1]
    assert canvas["view"] == {"x": 0, "y": 0, "zoom": 4}
    listed = c.get("/api/workspaces").json()["workspaces"]
    assert listed[0]["canvas"]["windows"][0]["root"]["type"] == "node"
    # A canvas with nothing on it is still one, as + › Canvas makes it (c858).
    empty = {"id": "ws_e", "name": "Empty", "canvas": {"windows": [], "view": {}}}
    pkg = unzipped(c.post("/api/export", json={"workspaces": [empty]}))
    r = c.post("/api/import", json={"allow_untrusted": True, **uploaded(c, pkg["zip"])}).json()
    assert r["workspaces"][0]["canvas"]["windows"] == []


def test_a_canvas_carries_its_notes_and_annotations(tmp_path):
    """A canvas's notes, texts, pictures and frames
    (docs/editors/window/canvas-items.md#notes-on-a-canvas), the frame each is in, its strokes and
    their pen (docs/editors/annotations.md) and the order they're stacked in go with it, as the
    window reads them; what isn't one is dropped, a frame that isn't a frame of the canvas too. A
    picture carries its image's reference, not the image."""
    c = client(tmp_path)
    image = "image:" + "a" * 16
    notes = [
        {
            "id": "n1",
            "x": 1,
            "y": 2,
            "w": 200,
            "h": 160,
            "text": "**Hi**",
            "colour": "blue",
            "frame": "n7",
        },
        {
            "id": "n2",
            "x": 0,
            "y": 0,
            "w": 90,
            "h": 30,
            "text": "Title",
            "kind": "text",
            "frame": "n1",
        },
        {"id": "n3", "kind": "text", "size": 48, "fixed": True, "text": 5, "w": -3},
        {"id": "n4", "kind": "picture", "image": image, "w": 320, "h": 240, "text": ""},
        {"id": "n5", "kind": "picture", "image": "../etc/passwd"},
        {"id": "n1", "text": "again"},
        {"text": "no id"},
        {"id": "n6", "kind": "text", "size": 1e9, "text": "x" * 100_001},
        {
            "id": "n7",
            "kind": "frame",
            "w": 900,
            "h": 600,
            "text": "Inputs",
            "size": 9,
            "frame": "n7",
        },
    ]
    strokes = [
        {"id": "s1", "points": [0, 0, 10, 5], "colour": "red", "thickness": 6},
        {"id": "s2", "points": [0, 0, 1]},
        {"id": "s3", "points": [0, 0], "thickness": -1},
        {"id": "s4", "points": [3, 4]},
    ]
    canvas = {
        "windows": [],
        "notes": notes,
        "strokes": strokes,
        "order": ["n2", "gone", 7, "n1", "n2"],
        "pen": {"colour": "green", "thickness": "thick"},
        "maximized": "cw1",
        "view": {},
    }
    ws = {"id": "ws_n", "name": "Ideas", "canvas": canvas}
    pkg = unzipped(c.post("/api/export", json={"workspaces": [ws]}))
    r = c.post("/api/import", json={"allow_untrusted": True, **uploaded(c, pkg["zip"])}).json()
    got = r["workspaces"][0]["canvas"]
    assert got["windows"] == [] and "maximized" not in got
    assert [n["id"] for n in got["notes"]] == ["n1", "n2", "n3", "n4", "n6", "n7"]
    # What the editor can't draw is brought within its bounds.
    assert got["notes"][4]["size"] == 2000 and len(got["notes"][4]["text"]) == 100_000
    assert got["notes"][0] == {
        "id": "n1",
        "x": 1,
        "y": 2,
        "w": 200,
        "h": 160,
        "text": "**Hi**",
        "colour": "blue",
        "frame": "n7",
    }
    assert got["notes"][2] == {
        "id": "n3",
        "x": 0,
        "y": 0,
        "w": 1,
        "h": 160,
        "text": "",
        "kind": "text",
        "size": 48,
        "fixed": True,
    }
    assert got["notes"][3]["kind"] == "picture" and got["notes"][3]["image"] == image
    # A note names its frame only when that's a frame here, and not itself.
    assert "frame" not in got["notes"][1]
    assert got["notes"][5] == {
        "id": "n7",
        "x": 0,
        "y": 0,
        "w": 900,
        "h": 600,
        "text": "Inputs",
        "kind": "frame",
    }
    assert got["strokes"] == [
        {"id": "s1", "points": [0, 0, 10, 5], "colour": "red", "thickness": 6},
        {"id": "s4", "points": [3, 4]},
    ]
    assert got["pen"] == {"colour": "green"}
    # The stack's order keeps what's there, each once
    # (docs/editors/window/canvas-items.md#order-on-a-canvas).
    assert got["order"] == ["n2", "n1"]


def test_a_canvas_pen_is_kept_to_blenders_thickness(tmp_path):
    """A pen's thickness comes in between 1 and 10, as the editor sets it."""
    c = client(tmp_path)
    got = []
    for i, thickness in enumerate((0.2, 50)):
        canvas = {
            "windows": [],
            "notes": [{"id": "n", "text": "x"}],
            "pen": {"thickness": thickness},
            "view": {},
        }
        pkg = unzipped(
            c.post(
                "/api/export",
                json={"workspaces": [{"id": f"ws_p{i}", "name": "P", "canvas": canvas}]},
            )
        )
        r = c.post("/api/import", json={"allow_untrusted": True, **uploaded(c, pkg["zip"])}).json()
        got.append(r["workspaces"][0]["canvas"]["pen"]["thickness"])
    assert got == [1, 10]
