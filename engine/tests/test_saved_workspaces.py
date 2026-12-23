"""Saved workspaces (docs/library/assets.md#kinds): copies of the window's workspaces kept as the
`workspace` kind, listed, filed, marked as assets, carried by packages and asset libraries, and
the nodes over them."""

from __future__ import annotations

import io
import json
from pathlib import Path

from helpers import state, unzipped, uploaded
from test_agents import catalogue, client, resources
from test_resources import one_node, run_outputs

import jig
from jig import sharing
from jig.document import Asset
from jig.sharing.kinds import JSON_VERSION

NODE = {
    "kind": "area",
    "id": "a1",
    "type": "node",
    "spaces": {"node": {"workflow": "plain", "views": {"plain": {"zoom": 2}}, "sidebar": True}},
}
TILED = {"id": "w1", "name": "Writing", "icon": "lucide:pen-line", "root": NODE}
CANVAS = {
    "id": "w2",
    "name": "Board",
    "canvas": {"windows": [{"id": "cw", "x": 0, "y": 0, "w": 300, "h": 200, "root": NODE}]},
}
PLAIN = {"id": "plain", "name": "Plain", "root": "root", "groups": {"root": {"name": "Plain"}}}


def ok(res):
    assert res.status_code == 200, res.text
    return res.json()


def test_a_workspace_is_saved_as_a_copy_and_listed_as_a_resource(tmp_path):
    with client(tmp_path) as c:
        made = ok(c.post("/api/workspaces", json={"workspace": TILED}))
        key = made["key"]
        assert key.startswith("workspace:ws_") and made["id"] != "w1"
        # Its content view state is left out, as an export leaves it; the rest stays.
        space = made["root"]["spaces"]["node"]
        assert "views" not in space and space["workflow"] == "plain" and space["sidebar"]
        saved = json.loads((tmp_path / "data" / "workspaces" / f"{made['id']}.json").read_text())
        assert saved["format"] == "jig.workspace" and saved["name"] == "Writing"
        board = ok(c.post("/api/workspaces", json={"workspace": CANVAS}))
        # Listed, asset or not, a canvas told apart; and not among the assets yet.
        listed = resources(c)
        assert listed[key]["type"] == "workspace" and listed[key]["canvas"] is False
        assert listed[board["key"]]["canvas"] is True and not listed[key]["asset"]
        assert key not in {a["key"] for a in ok(c.get("/api/assets"))["assets"]}
        # The + menu's list has them after the templates, each with what F53b needs.
        menu = {w["key"]: w for w in ok(c.get("/api/workspaces"))["workspaces"]}
        assert menu[key]["asset"] is None and menu[key]["catalogue"] is None
        assert "canvas" in menu[board["key"]] and "root" in menu[key]
        # A name that's taken is kept apart.
        again = ok(c.post("/api/workspaces", json={"workspace": TILED}))
        assert again["name"] == "Writing.001"
        assert (
            c.post("/api/workspaces", json={"workspace": {"name": "No areas"}}).status_code == 400
        )


def test_update_rename_and_delete_with_the_id_kept_for_undo(tmp_path):
    with client(tmp_path) as c:
        made = ok(c.post("/api/workspaces", json={"workspace": TILED}))
        key, wid = made["key"], made["id"]
        cat = catalogue(c, "Mine")
        ok(c.put("/api/resources/catalogue", json={"key": key, "catalogue": cat}))
        ok(c.patch(f"/api/workspaces/{wid}", json={"asset": True, "description": "For words"}))
        # Update Saved Workspace takes the layout and icon; its name and metadata stay.
        other = {**TILED, "name": "Other", "icon": "lucide:book", "root": {**NODE, "type": "text"}}
        got = ok(c.put(f"/api/workspaces/{wid}", json={"workspace": other}))
        assert got["root"]["type"] == "text" and got["icon"] == "lucide:book"
        assert got["name"] == "Writing" and got["catalogue"] == cat and got["asset"] is not None
        assert got["description"] == "For words"
        # Rename, as undo would put it back.
        assert ok(c.patch(f"/api/workspaces/{key}", json={"name": "Prose"}))["name"] == "Prose"
        assert c.patch(f"/api/workspaces/{wid}", json={"colour": "x"}).status_code == 400
        # Delete, and undo: saved again under its id, as it was.
        doc = ok(c.get(f"/api/workspaces/{wid}"))
        assert ok(c.delete(f"/api/workspaces/{wid}"))["key"] == key
        assert key not in resources(c)
        assert c.get(f"/api/workspaces/{wid}").status_code == 404
        back = ok(c.post("/api/workspaces", json={"workspace": doc, "id": wid}))
        assert back["key"] == key and back["catalogue"] == cat and back["name"] == "Prose"
        assert back["asset"] == doc["asset"]
        assert c.post("/api/workspaces", json={"workspace": doc, "id": wid}).status_code == 400


def test_marked_filed_and_previewed_as_any_asset(tmp_path):
    from PIL import Image

    with client(tmp_path) as c:
        key = ok(c.post("/api/workspaces", json={"workspace": TILED}))["key"]
        ops = state(c).ops
        cat = catalogue(c, "Layouts/Mine")
        assert ops.set_catalogue(key, cat) == key
        assert ops.set_asset(key, Asset(author="Me", licence="MIT")) == key
        found = {a["key"]: a for a in ok(c.get("/api/assets"))["assets"]}
        assert found[key]["type"] == "workspace" and found[key]["author"] == "Me"
        assert found[key]["catalogue"] == cat
        meta = ops.asset_meta(key)
        assert meta.catalogue == cat and meta.licence == "MIT"
        # A preview, kept while it's named.
        pic = tmp_path / "files" / "p.png"
        pic.parent.mkdir(parents=True, exist_ok=True)
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), "red").save(buf, "PNG")
        pic.write_bytes(buf.getvalue())
        assert c.portal is not None
        done = c.portal.call(ops.set_asset_preview, key, str(pic))
        assert resources(c)[key]["preview"] == done["preview"]
        ops._sweep_previews()
        assert (tmp_path / "data" / "previews" / done["preview"]).is_file()
        # Cleared, it's a resource still, with its catalogue.
        ops.set_asset(key, None)
        assert not resources(c)[key]["asset"] and resources(c)[key]["catalogue"] == cat
        assert ops.asset_content(key)["content"] == "Its editors:\n- Node Editor"


def test_a_shared_package_carries_one_with_the_workflows_it_shows(tmp_path):
    with client(tmp_path) as c:
        ok(c.put("/api/workflows/plain", json=PLAIN))
        made = ok(c.post("/api/workspaces", json={"workspace": TILED}))
        key, wid = made["key"], made["id"]
        meta = {"asset": {"author": "Me", "licence": "MIT"}, "description": "Words"}
        ok(c.patch(f"/api/workspaces/{wid}", json=meta))
        pkg = unzipped(c.post("/api/export", json={"kind": "share", "items": [key]}))
        assert pkg["contents"]["workspaces"][wid]["description"] == "Words"
        assert "plain" in pkg["contents"]["workflows"]
        # Imported elsewhere, it's a saved workspace there, an asset with its details.
        other = tmp_path / "other"
        with client(other) as d:
            r = ok(d.post("/api/import/inspect", json=uploaded(d, pkg["zip"])))
            item = next(i for i in r["items"] if i["kind"] == "workspace")
            assert item["key"] == key and item["licence"] == "MIT" and item["picked"]
            ok(d.post("/api/import", json={"allow_untrusted": True, **uploaded(d, pkg["zip"])}))
            # Under an id of its own there: never a tab's.
            [there] = [r for r in resources(d).values() if r["type"] == "workspace"]
            assert there["id"].startswith("ws_")
            here = there
            assert here["asset"] and here["description"] == "Words"
            assert "lib:plain:root" in resources(d)
        # A backup carries saved workspaces too.
        backup = unzipped(c.post("/api/backup", json={"chats": False, "database": False}))
        assert wid in backup["contents"]["workspaces"]


def test_essentials_offers_the_shipped_workspaces_and_an_asset_library_its_own(
    tmp_path, monkeypatch
):
    shipped = Path(jig.__file__).parent / "defaults"
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", shipped)
    lib = tmp_path / "shared"
    (lib / "workspaces").mkdir(parents=True)
    (lib / "workflows").mkdir()
    (lib / "workflows" / "plain.json").write_text(json.dumps(PLAIN))
    doc = {**sharing.workspace_document(TILED), "asset": {"author": "Me"}}
    (lib / "workspaces" / "w1.json").write_text(json.dumps(doc))
    (lib / "workspaces" / "not-asset.json").write_text(
        json.dumps({**sharing.workspace_document({**CANVAS, "id": "w3"})})
    )
    with client(tmp_path) as c:
        listed = ok(c.get("/api/asset-libraries"))["assets"]
        essentials = [a for a in listed if a["library"] == "essentials"]
        names = {a["name"] for a in essentials if a["type"] == "workspace"}
        assert {"Chat", "Tasks", "Workflows"} <= names
        chat = next(a for a in essentials if a["key"] == "workspace@essentials:ws-chat")
        assert chat["author"] and chat["description"] and chat["canvas"] is False
        # + offers the copies seeded here, workspace assets of this install's own.
        menu = ok(c.get("/api/workspaces"))["workspaces"]
        assert "workspace:ws-chat" in [w["key"] for w in menu]
        assert all(w["asset"] for w in menu)
        assert resources(c)["workspace:ws-chat"]["asset"]
        # An asset library's workspaces, only the assets, appended with what they show.
        ok(c.post("/api/asset-libraries", json={"name": "Shared", "path": str(lib)}))
        mine = [a for a in ok(c.get("/api/asset-libraries"))["assets"] if a["library"] == "shared"]
        assert [a["key"] for a in mine if a["type"] == "workspace"] == ["workspace@shared:w1"]
        got = ok(c.post("/api/asset-libraries/append", json={"key": "workspace@shared:w1"}))
        # Appended under an id of its own, never a window tab's (Show's `workspace:` names a tab).
        assert got["key"].startswith("workspace:ws_") and got["key"] != "workspace:w1"
        assert resources(c)[got["key"]]["asset"] and "lib:plain:root" in resources(c)
        # A shipped one, already here as it shipped, is the copy here.
        tab = ok(
            c.post("/api/asset-libraries/append", json={"key": "workspace@essentials:ws-chat"})
        )
        assert tab["key"] == "workspace:ws-chat"
        assert len([w for w in resources(c).values() if w["name"] == "Chat"]) == 1


def test_the_saved_workspace_nodes(tmp_path):
    with client(tmp_path) as c:
        layout = {"version": 1, "workspaces": [TILED, CANVAS], "active": "w1"}
        ok(c.put("/api/layout", json=layout))
        saved = run_outputs(
            c, one_node("workspaces.save", {"workspace": "writing"}, "key", "string")
        )
        key = saved["o"]
        assert resources(c)[key]["name"] == "Writing"
        update = {"saved": key, "workspace": "Board"}
        assert run_outputs(c, one_node("workspaces.update", update, "key", "string"))["o"] == key
        assert resources(c)[key]["canvas"] and resources(c)[key]["name"] == "Writing"
        rename = {"saved": key, "name": "Plans"}
        named = run_outputs(c, one_node("workspaces.rename", rename, "named", "string"))
        assert named["o"] == "Plans"
        listed = run_outputs(c, one_node("workspaces.list", {}, "workspaces", "json"))["o"]
        assert [(w["key"], w["name"]) for w in listed] == [(key, "Plans")]
        # The asset nodes take its key.
        marked = run_outputs(c, one_node("assets.mark", {"asset": key}, "key", "string"))
        assert marked["o"] == key and resources(c)[key]["asset"]
        meta = {"asset": key, "author": "Me", "catalogue": "Spaces"}
        run_outputs(c, one_node("assets.set_metadata", meta, "key", "string"))
        moved = {"resource": key, "catalogue": "Spaces/Mine"}
        run_outputs(c, one_node("assets.move_to_catalogue", moved, "key", "string"))
        paths = {x["id"]: x["path"] for x in ok(c.get("/api/resources"))["catalogues"]}
        assert paths[resources(c)[key]["catalogue"]] == "Spaces/Mine"
        assert resources(c)[key]["author"] == "Me"
        gone = run_outputs(c, one_node("workspaces.delete", {"saved": key}, "key", "string"))
        assert gone["o"] == key and key not in resources(c)
        # The window's own workspaces were never touched.
        assert [w["name"] for w in ok(c.get("/api/layout"))["workspaces"]] == ["Writing", "Board"]


def _shared(c, wid):
    """A saved workspace's package, as the document an import takes."""
    meta = {"asset": {"author": "Me", "licence": "MIT"}, "description": "Words"}
    ok(c.patch(f"/api/workspaces/{wid}", json=meta))
    got = unzipped(c.post("/api/export", json={"kind": "share", "items": [f"workspace:{wid}"]}))
    return {"format": "jig.package", "version": JSON_VERSION, "contents": got["contents"]}


def _import(c, pkg, conflict="ask"):
    body = {"allow_untrusted": True, "conflict": conflict, "data": pkg}
    return ok(c.post("/api/import", json=body))


def _saved(c):
    return {r["id"]: r["name"] for r in resources(c).values() if r["type"] == "workspace"}


def test_an_imported_workspace_gets_an_id_of_its_own(tmp_path):
    # A package from a window tab carries the tab's id, such as a template's.
    with client(tmp_path) as c:
        tab = {**TILED, "id": "ws-chat"}
        zipped = _package_of(tab)
        done = _import(c, zipped)
        [one] = _saved(c)
        assert one.startswith("ws_") and one != "ws-chat"
        assert done["imported"]["workspaces"][0]["id"] == one


def _package_of(ws):
    doc = sharing.workspace_document(ws)
    return {
        "format": "jig.package",
        "version": JSON_VERSION,
        "contents": {"workspaces": {ws["id"]: doc}},
    }


def test_importing_a_workspace_that_is_here_replaces_keeps_both_or_skips(tmp_path):
    with client(tmp_path) as c:
        made = ok(c.post("/api/workspaces", json={"workspace": TILED}))
        wid = made["id"]
        zipped = _shared(c, wid)
        # As it is here: nothing to write, and nothing to ask.
        assert _import(c, zipped)["imported"].get("workspaces") in (None, [])
        assert _saved(c) == {wid: "Writing"}
        # Changed here since, so the package's is a clash.
        ok(c.put(f"/api/workspaces/{wid}", json={"workspace": {**TILED, "icon": "lucide:book"}}))
        asked = _import(c, zipped)
        assert [x["id"] for x in asked["conflicts"]] == [wid]
        skipped = _import(c, zipped, "skip")
        assert [x["id"] for x in skipped["skipped"]] == [wid] and list(_saved(c)) == [wid]
        # Replace: the same one, its icon back, still one.
        _import(c, zipped, "replace")
        assert list(_saved(c)) == [wid]
        assert ok(c.get(f"/api/workspaces/{wid}"))["icon"] == "lucide:pen-line"
        # Keep Both, once it's changed again: a new id, its name made apart.
        ok(c.put(f"/api/workspaces/{wid}", json={"workspace": {**TILED, "icon": "lucide:book"}}))
        _import(c, zipped, "keep_both")
        saved = _saved(c)
        [new] = [i for i in saved if i != wid]
        assert new.startswith("ws_") and saved[new] == "Writing.001" and saved[wid] == "Writing"


def test_remove_import_deletes_the_workspace_it_added(tmp_path):
    with client(tmp_path) as c:
        _import(c, _package_of({**TILED, "id": "ws-chat"}))
        [imp] = ok(c.get("/api/imports"))["imports"]
        [one] = _saved(c)
        done = ok(c.delete(f"/api/imports/{imp['id']}"))
        assert [t["id"] for t in done["removed"]] == [one]
        assert _saved(c) == {}


def test_undoing_an_update_puts_the_layout_and_icon_back(tmp_path):
    with client(tmp_path) as c:
        made = ok(c.post("/api/workspaces", json={"workspace": {**TILED, "icon": ""}}))
        wid = made["id"]
        before = {k: made.get(k) for k in ("root", "icon")}
        assert not before["icon"]
        updated = {**TILED, "icon": "lucide:book", "root": {**NODE, "type": "text"}}
        got = ok(c.put(f"/api/workspaces/{wid}", json={"workspace": updated}))
        assert got["icon"] == "lucide:book" and got["root"]["type"] == "text"
        # The editor's undo: the earlier document, PUT back.
        back = ok(c.put(f"/api/workspaces/{wid}", json={"workspace": made}))
        assert back["root"] == before["root"] and not back.get("icon")
        # An icon it had comes back as it was, too.
        ok(c.patch(f"/api/workspaces/{wid}", json={"icon": "lucide:pen"}))
        with_icon = ok(c.get(f"/api/workspaces/{wid}"))
        ok(c.put(f"/api/workspaces/{wid}", json={"workspace": {**updated, "icon": "lucide:x"}}))
        again = ok(c.put(f"/api/workspaces/{wid}", json={"workspace": with_icon}))
        assert again["icon"] == "lucide:pen" and again["root"] == with_icon["root"]
