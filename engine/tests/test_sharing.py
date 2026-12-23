"""Shared packages, every kind in them, and starting over with the defaults
(docs/library/sharing/README.md). Backups and the Hash nodes have files of their own."""

import hashlib

from helpers import OUT, link, node, sock, state, unzipped, uploaded
from test_agents import client, save, wait_run
from test_assets import ADD_TEN, doc, grp
from test_backups import PNG, fill, ok
from test_dashboards import make_dashboard
from test_layouts import make_widget

from jig import sharing


def test_while_developing_delete_everything_wont_empty_a_files_folder_holding_home(
    tmp_path, monkeypatch
):
    # The files folder is the (test's own) home folder, as if set to `~`.
    monkeypatch.setenv("HOME", str(tmp_path / "files"))
    with client(tmp_path) as c:
        # The engine's tests protect home (conftest), and health says so for the scratch checks.
        assert c.get("/api/health").json()["home_protected"] is True
        (tmp_path / "files").mkdir(exist_ok=True)
        (tmp_path / "files" / "note.txt").write_text("hi")
        save(c, doc("mine", {"root": ADD_TEN}, name="Mine"))
        res = c.post(
            "/api/delete-everything",
            json={"confirm": "Delete Everything", "files": True},
        )
        assert res.status_code == 400 and "home folder" in res.text
        # Nothing went: it stops before it starts.
        assert (tmp_path / "files" / "note.txt").exists()
        assert c.get("/api/workflows/mine").status_code == 200
        # Without the files folder, it goes ahead and leaves the files.
        assert c.post("/api/delete-everything", json={"confirm": "Delete Everything"}).is_success
        assert (tmp_path / "files" / "note.txt").exists()
        assert c.get("/api/workflows/mine").status_code == 404


def test_delete_everything_starts_over_with_the_defaults(tmp_path, monkeypatch):
    from pathlib import Path

    from jig import sharing

    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")
    env: dict[str, str] = {}
    with client(tmp_path, environ=env) as c:
        shipped = {w["id"] for w in c.get("/api/workflows").json()}
        assert shipped
        automations = {a["id"] for a in c.get("/api/automations").json()["automations"]}
        assert automations
        save(c, doc("mine", {"root": ADD_TEN}, name="Mine"))
        make_widget(c)
        make_dashboard(c)
        c.delete("/api/layouts/welcome")
        assert c.post("/api/task-lists", json={"name": "Chores"}).status_code == 200
        assert c.post("/api/database/tables", json={"name": "notes"}).status_code == 200
        assert c.put("/api/environment/MY_KEY", json={"value": "x"}).status_code == 200
        c.put("/api/layout", json={"version": 1, "workspaces": [], "active": None})
        (tmp_path / "files").mkdir(exist_ok=True)
        (tmp_path / "files" / "note.txt").write_text("hi")
        ran = ok(c.post("/api/run", json={"workflow": doc("mine", {"root": ADD_TEN})}))
        wait_run(c, ran["run"])
        before = {r["id"] for r in c.get("/api/queue").json()["runs"]}
        assert ran["run"] in before

        # Only with the words typed.
        assert c.post("/api/delete-everything", json={"confirm": "yes"}).status_code == 400
        assert c.get("/api/layouts").json()["layouts"]

        res = c.post(
            "/api/delete-everything",
            json={"confirm": "Delete Everything", "variables": True, "files": True},
        )
        assert res.status_code == 200, res.text
        assert {w["id"] for w in c.get("/api/workflows").json()} == shipped
        # The queue's finished runs are gone with the workflows they ran (the shipped
        # automations' start-up runs come after).
        assert not before & {r["id"] for r in c.get("/api/queue").json()["runs"]}
        # Only the shipped ones are left.
        widgets = [w["id"] for w in c.get("/api/layouts").json()["layouts"]]
        shipped_layouts = sorted(f.stem for f in (sharing.DEFAULTS_DIR / "layouts").glob("*.json"))
        assert sorted(widgets) == shipped_layouts
        assert [d["id"] for d in c.get("/api/dashboards").json()["dashboards"]] == ["home"]
        # The shipped automations too, though they were never changed.
        assert {a["id"] for a in c.get("/api/automations").json()["automations"]} == automations
        lists = c.get("/api/task-lists").json()
        assert "Chores" not in str(lists)
        tables = c.get("/api/database").json()
        assert "notes" not in str(tables)
        assert "MY_KEY" not in env
        assert not (tmp_path / "files" / "note.txt").exists()
        # The layout is the defaults' again, and the log says what happened.
        assert c.get("/api/layout").json().get("workspaces")
        assert any("Deleted everything" in e["message"] for e in state(c).log.entries)
        # Chats still work: their tables are defined again.
        assert c.get("/api/chats").status_code == 200


def test_dashboards_and_widgets_are_defaults_and_view_state_isnt_a_change(tmp_path, monkeypatch):
    from pathlib import Path

    from jig import sharing

    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")
    with client(tmp_path) as c:

        def status(kind: str, did: str) -> str:
            found = c.get("/api/defaults").json()["defaults"]
            return next(d["status"] for d in found if d["kind"] == kind and d["id"] == did)

        assert status("dashboard", "home") == status("layout", "welcome") == "unchanged"
        # Using an area widget saves its editor's state: not a change to the default.
        area = {"type": "tasks", "spaces": {"tasks": {"view": "list"}}, "settings": {}}
        assert c.put("/api/dashboards/home/placements/tasks/area", json=area).status_code == 200
        assert status("dashboard", "home") == "unchanged"
        # Removing the welcome note is.
        board = c.get("/api/dashboards/home").json()
        kept = [p for p in board["placements"] if p["id"] != "welcome"]
        for p in kept:
            p.pop("target", None)
        c.patch("/api/dashboards/home", json={"placements": kept})
        assert status("dashboard", "home") == "changed"
        c.delete("/api/layouts/welcome")
        assert status("layout", "welcome") == "deleted"
        assert c.post("/api/defaults/home/restore").status_code == 200
        assert c.post("/api/defaults/welcome/restore").status_code == 200
        assert status("dashboard", "home") == status("layout", "welcome") == "unchanged"


def test_a_shared_package_takes_documented_assets_and_what_they_use(tmp_path):
    with client(tmp_path) as c:
        made = fill(c, tmp_path)
        key = made["layout"]["key"]
        res = c.post("/api/export", json={"kind": "share", "items": [key]})
        assert res.status_code == 400 and "isn't an asset" in res.json()["detail"]
        wid = made["layout"]["id"]
        ok(c.patch(f"/api/layouts/{wid}", json={"description": "Adds", "asset": True}))
        res = c.post("/api/export", json={"kind": "share", "items": [key]})
        assert "no author and licence" in res.json()["detail"]
        ok(c.patch(f"/api/layouts/{wid}", json={"asset": {"author": "Ada", "licence": "MIT"}}))
        pkg = unzipped(c.post("/api/export", json={"kind": "share", "items": [key], "name": "Kit"}))
        assert pkg["kind"] == "share" and pkg["items"] == [key]
        got = pkg["contents"]
        # What it uses goes with it, and the catalogues they're in; nothing that isn't shared.
        assert list(got["layouts"]) == [made["layout"]["id"]]
        assert list(got["workflows"]) == ["addten"]
        assert {x["path"] for x in got["catalogues"]} == {"Kit"}
        assert not got["chats"] and not got["database"] and not got["layout"]
        assert not got["automations"] and not got["tasks"]

        seen = ok(c.post("/api/import/inspect", json=uploaded(c, pkg["zip"])))
        assert seen["fingerprint"] == hashlib.sha256(pkg["zip"]).hexdigest()
        picked = [i for i in seen["items"] if i["picked"]]
        assert [(i["name"], i["author"], i["licence"]) for i in picked] == [("Adder", "Ada", "MIT")]
        assert {i["kind"] for i in seen["items"] if not i["picked"]} == {"workflow"}


def test_an_agent_carries_its_behaviour_and_a_workflow_its_prompt(tmp_path):
    with client(tmp_path) as c:
        made = fill(c, tmp_path)
        pkg = unzipped(c.post("/api/export", json={"items": [made["agent"]["key"]]}))
        assert set(pkg["contents"]["workflows"]) == {"agentwf"}
        assert any(p.startswith("agents/") for p in pkg["files"])
        pkg = unzipped(c.post("/api/export", json={"workflows": ["user"]}))
        assert set(pkg["contents"]["prompts"]) == {made["prompt"]["key"].removeprefix("prompt:")}


def test_references_and_renames():
    d = {
        "behaviour": "lib:wf1:root",
        "values": {"tools": [{"key": "agent:a1"}, {"key": "skill:s1"}]},
        "groups": {"lib:wf2:g": {"link": {"workflow": "wf2", "group": "g"}}},
        "catalogue": "c-old",
        "note": "agent:a1 is not a key in text",
    }
    assert sharing.references(d) == {
        ("workflows", "wf1"),
        ("workflows", "wf2"),
        ("agents", "a1"),
        ("skills", "s1"),
    }
    r = sharing.Renames()
    r.ids["workflows"]["wf2"] = "wf9"
    r.ids["agents"]["a1"] = "a9"
    r.catalogues["c-old"] = "c-new"
    out = r.document(d)
    assert out["groups"] == {"lib:wf9:g": {"link": {"workflow": "wf9", "group": "g"}}}
    assert out["values"]["tools"][0] == {"key": "agent:a9"} and out["catalogue"] == "c-new"
    assert out["behaviour"] == "lib:wf1:root" and out["note"] == d["note"]
    text = "---\ntools:\n  - lib:wf2:root\ncatalogue: c-old\n---\nAsk agent:a1, not agent:a10."
    assert (
        r.text(text)
        == "---\ntools:\n  - lib:wf9:root\ncatalogue: c-new\n---\nAsk agent:a9, not agent:a10."
    )
    assert sharing.references(text) == {("workflows", "wf2"), ("agents", "a1"), ("agents", "a10")}


def test_merging_keeps_what_is_here():
    text = (
        "OPTION IMPORT;\nDEFINE TABLE notes TYPE ANY SCHEMALESS;\n  DEFINE FIELD t ON notes;\n"
        "DEFINE TABLE mine; define field v ON mine; DEFINE INDEX u ON TABLE mine FIELDS v UNIQUE;\n"
        "DEFINE INDEX i ON mine FIELDS v;\n"
        "DEFINE PARAM IF NOT EXISTS $p VALUE 1;\n"
        "INSERT INTO notes [];\nINSERT RELATION INTO knows [];"
    )
    assert sharing.merged(text, {"mine"}, ignore=True) == (
        "OPTION IMPORT;\n"
        "DEFINE TABLE IF NOT EXISTS notes TYPE ANY SCHEMALESS;\n"
        "DEFINE FIELD IF NOT EXISTS t ON notes;\n"
        "DEFINE TABLE IF NOT EXISTS mine;\n"
        "DEFINE INDEX IF NOT EXISTS i ON mine FIELDS v;\n"
        "DEFINE PARAM IF NOT EXISTS $p VALUE 1;\n"
        "INSERT IGNORE INTO notes [];\nINSERT RELATION IGNORE INTO knows [];\n"
    )
    assert "INSERT INTO notes []" in sharing.merged(text, set())


def test_packages_from_a_newer_jig_and_strange_files_are_refused(tmp_path):
    with client(tmp_path) as c:
        newer = {"format": "jig.package", "version": sharing.SIGNED_PACKAGE_VERSION + 1}
        res = c.post("/api/import/inspect", json={"data": newer})
        assert res.status_code == 400 and "newer" in res.json()["detail"]
        bad = {"format": "jig.package", "version": 2, "files": {"../x/y": "AA=="}}
        res = c.post("/api/import", json={"allow_untrusted": True, "data": bad, "conflict": "skip"})
        assert res.status_code == 400 and "strange path" in res.json()["detail"]
        res = c.post("/api/import/inspect", json={"text": "{nope"})
        assert res.status_code == 400 and "isn't JSON" in res.json()["detail"]


def test_backup_share_and_inspect_nodes(tmp_path):
    with client(tmp_path) as c:
        fill(c, tmp_path)
        wf = doc(
            "nodes",
            {
                "root": grp(
                    [
                        node("b", "sharing.backup", values={"path": "n.jig.json"}),
                        node("i", "sharing.inspect"),
                        OUT,
                    ],
                    [
                        link("b", "path", "i", "path"),
                        link("i", "kind", "out", "kind"),
                        link("b", "fingerprint", "out", "fp"),
                    ],
                    outputs=[sock("kind", "string"), sock("fp", "string")],
                )
            },
        )
        run = ok(c.post("/api/run", json={"workflow": wf}))
        events = wait_run(c, run["run"])
        done = next(e for e in events if e["type"] == "done")
        assert done["status"] == "succeeded", events
        result = next(e for e in events if e["type"] == "result")
        # A .jig, whatever the name given ends in.
        written = (tmp_path / "files" / "n.jig").read_bytes()
        assert result["outputs"] == {"kind": "backup", "fp": hashlib.sha256(written).hexdigest()}


def test_background_pictures_go_in_a_package_unless_left_out(tmp_path):
    pic = tmp_path / "sky.png"
    pic.write_bytes(PNG)
    with client(tmp_path) as c:
        shown = ok(c.post("/api/backgrounds", json={"path": str(pic)}))["picture"]
        area = {
            "type": "tasks",
            "settings": {"tasks": {"background": {"picture": shown, "dim": 20}}},
        }
        board = ok(
            c.post(
                "/api/dashboards",
                json={"name": "B", "placements": [{"id": "p", "source": "area", "area": area}]},
            )
        )
        ok(c.put(f"/api/dashboards/{board['id']}/picture", json={"path": str(pic)}))
        key = f"dashboard:{board['id']}"

        # With them: the dashboard's own, and the window's its area widget names.
        pkg = unzipped(c.post("/api/export", json={"items": [key]}))
        assert any(p.startswith(f"dashboards/{board['id']}/background-") for p in pkg["files"])
        assert f"window/backgrounds/{shown}" in pkg["files"]
        assert ok(c.post("/api/import/inspect", json=uploaded(c, pkg["zip"])))["backgrounds"] == 2

        # Without: no pictures, and nothing names one; the rest of the setting stays.
        bare = unzipped(c.post("/api/export", json={"items": [key], "backgrounds": False}))
        assert not bare.get("files")
        doc = bare["contents"]["dashboards"][board["id"]]
        assert not doc["background"].get("picture")
        kept = doc["placements"][0]["area"]["settings"]["tasks"]["background"]
        assert kept == {"dim": 20}


def test_an_import_can_leave_background_pictures_out(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    with client(old) as c:
        made = fill(c, old)
        pkg = unzipped(c.post("/api/backup", json={}))
        assert ok(c.post("/api/import/inspect", json=uploaded(c, pkg["zip"])))["backgrounds"] == 3
    with client(new) as c:
        ok(
            c.post(
                "/api/import",
                json={"allow_untrusted": True, **uploaded(c, pkg["zip"]), "backgrounds": False},
            )
        )
        assert ok(c.get(f"/api/chats/{made['chat']['id']}"))["background"] is None
        assert ok(c.get(f"/api/dashboards/{made['board']['id']}"))["background"]["picture"] is None
        # An avatar isn't a background: it still comes.
        assert ok(c.get(f"/api/agents/{made['agent']['id']}"))["avatar"]
        assert not (new / "config" / "backgrounds").exists()
