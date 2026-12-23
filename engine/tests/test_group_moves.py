"""Move to New Workflow (docs/graph/groups.md#move-to-new-workflow): a group moved out into a
saved workflow of its own, and linked where it was."""

from __future__ import annotations

from helpers import OUT, link, node, sock
from test_assets import INNER, WRAP, client, doc, grp, run, save, user

from jig.library import link_key


def source() -> dict:
    """Root runs Wrapped Double (which holds Double) on 3, and Double alone on 5."""
    root = grp(
        [
            node("a", "core.group", group="g_wrap", values={"x": 3}),
            node("b", "core.group", group="g_inner", values={"x": 5}),
            OUT,
        ],
        [link("a", "y", "out", "r1"), link("b", "y", "out", "r2")],
        outputs=[sock("r1", "float", "R1"), sock("r2", "float", "R2")],
        name="Source",
    )
    return doc("src", {"root": root, "g_wrap": WRAP, "g_inner": INNER}, "Source")


def test_a_group_moves_out_and_is_linked_where_it_was(tmp_path):
    c = client(tmp_path)
    save(c, source())
    asset = {"description": "Doubles", "tags": ["math"]}
    r = c.post("/api/workflows/src/groups/g_wrap/move", json={"name": "Doubler", "asset": asset})
    assert r.status_code == 200, r.text
    moved = r.json()
    key = moved["key"]
    assert key == link_key(moved["workflow"], "g_wrap")

    # The new workflow: the group as its root, an asset with the metadata given, and the group
    # nested in it, copied, no asset of its own.
    made = c.get(f"/api/workflows/{moved['workflow']}").json()
    assert (made["name"], made["root"]) == ("Doubler", "g_wrap")
    assert set(made["groups"]) == {"g_wrap", "g_inner"}
    assert made["groups"]["g_wrap"]["asset"]["description"] == "Doubles"
    assert made["groups"]["g_wrap"]["asset"]["catalogue"] is None
    assert made["groups"]["g_inner"]["asset"] is None
    assert key in {a["key"] for a in c.get("/api/assets").json()["assets"]}

    # The source links it, its links kept, and keeps Double, which it uses too.
    src = c.get("/api/workflows/src").json()
    assert src == moved["source"]
    assert set(src["groups"]) == {"root", "g_inner", key}
    assert src["groups"][key]["link"] == {"workflow": moved["workflow"], "group": "g_wrap"}
    assert src["groups"][key]["name"] == "Doubler"
    a = next(n for n in src["groups"]["root"]["nodes"] if n["id"] == "a")
    assert a["group"] == key
    assert len(src["groups"]["root"]["links"]) == 2
    done = run(c, src)
    assert done["status"] == "succeeded", done
    assert done["outputs"] == {"r1": 6, "r2": 10}


def test_moving_takes_nested_groups_used_nowhere_else(tmp_path):
    c = client(tmp_path)
    d = source()
    root = d["groups"]["root"]
    d["groups"]["root"] = {
        **root,
        "nodes": [n for n in root["nodes"] if n["id"] != "b"],
        "links": root["links"][:1],
    }
    save(c, d)
    moved = c.post("/api/workflows/src/groups/g_wrap/move", json={}).json()
    src = c.get("/api/workflows/src").json()
    assert set(src["groups"]) == {"root", moved["key"]}
    made = c.get(f"/api/workflows/{moved['workflow']}").json()
    # Named after the group when no name is given; Double moved, so keeps nothing to lose.
    assert made["name"] == "Wrapped Double"
    assert set(made["groups"]) == {"g_wrap", "g_inner"}
    assert run(c, src)["outputs"]["r1"] == 6


def test_what_cant_move(tmp_path):
    c = client(tmp_path)
    save(c, source())
    move = lambda gid: c.post(f"/api/workflows/src/groups/{gid}/move", json={})  # noqa: E731
    assert move("root").status_code == 400
    assert move("nope").status_code == 404
    assert c.post("/api/workflows/none/groups/g/move", json={}).status_code == 404

    # Something else links a group that would leave: Wrapped Double itself, or Double once
    # nothing in the source uses it.
    save(c, user(link_key("src", "g_wrap")))
    r = move("g_wrap")
    assert r.status_code == 400 and "user" in r.json()["detail"]
    c.delete("/api/workflows/user")
    linked = user(link_key("src", "g_inner"))
    save(c, linked)
    assert move("g_wrap").status_code == 200  # Double stays: the root still uses it
    assert c.get("/api/workflows/src").json()["groups"].get("g_inner")

    # A linked group is made local first; a locked workflow isn't changed.
    key = next(k for k in c.get("/api/workflows/src").json()["groups"] if k.startswith("lib:"))
    assert c.post(f"/api/workflows/src/groups/{key}/move", json={}).status_code == 400
    c.post("/api/workflows/src/lock")
    assert move("g_inner").status_code == 423


def test_the_node_moves_a_group_named(tmp_path):
    c = client(tmp_path)
    save(c, source())
    mover = grp(
        [
            node("m", "workflows.move_group", values={"workflow": "src", "group": "Double"}),
            OUT,
        ],
        [link("m", "key", "out", "k")],
        outputs=[sock("k", "string", "K")],
    )
    done = run(c, doc("m", {"root": mover}))
    assert done["status"] == "succeeded", done
    key = done["outputs"]["k"]
    src = c.get("/api/workflows/src").json()
    assert key in src["groups"] and "g_inner" not in src["groups"]
    # Inside Wrapped Double too.
    assert src["groups"]["g_wrap"]["nodes"][1]["group"] == key
    assert run(c, src)["outputs"] == {"r1": 6, "r2": 10}

    nameless = grp(
        [node("m", "workflows.move_group", values={"workflow": "src", "group": "Nope"}), OUT],
        [link("m", "key", "out", "k")],
        outputs=[sock("k", "string", "K")],
    )
    assert run(c, doc("n", {"root": nameless}))["status"] == "failed"
