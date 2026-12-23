"""Backups: exported to a file and imported from one, everything brought back on a new install,
and imported again by the conflict rule
(docs/library/sharing/exporting.md#backups-and-shared-packages)."""

import hashlib
import io

from fastapi.testclient import TestClient
from helpers import OUT, group, state, workflow
from PIL import Image
from test_agents import client, make_agent, save
from test_assets import ADD_TEN, doc
from test_prompts import make_prompt, user

from jig import sharing
from jig.app import create_app
from jig.paths import Paths


def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (2, 2), "teal").save(out, "PNG")
    return out.getvalue()


# A real picture: a window background is kept only if it's one (`sharing.save_picture`).
PNG = _png()


def restore(c, body: dict):
    """A backup imported as File › Import does, once the user has seen it: it isn't signed
    (docs/library/sharing/signing.md#checked-at-import)."""
    return c.post("/api/import", json={"allow_untrusted": True, **body})


def ok(res):
    assert res.status_code == 200, res.text
    return res.json()


def fill(c, tmp_path) -> dict:
    """An install with one of everything: a catalogue, a prompt and the workflow that links it, an
    agent with a picture, a skill with a file, a widget running a workflow, a dashboard placing it
    with a background picture, an automation, a task list, a chat in a folder with a picture of
    its own, a database table, a saved workspace and the window's layout, showing a picture."""
    cat = ok(c.post("/api/catalogues", json={"path": "Kit"}))["catalogue"]["id"]
    prompt = make_prompt(c)
    save(c, user(prompt["key"], {}))
    add = doc("addten", {"root": dict(ADD_TEN)})
    add["groups"]["root"]["asset"] = {"catalogue": cat, "description": "Adds ten"}
    save(c, add)
    agent = make_agent(c)
    pic = tmp_path / "face.png"
    pic.write_bytes(PNG)
    ok(c.put(f"/api/agents/{agent['id']}/pictures/avatar", json={"path": str(pic)}))
    skill = ok(c.post("/api/skills", json={"name": "Notes", "description": "Take notes"}))
    skill["id"] = skill["key"].removeprefix("skill:")
    sdir = tmp_path / "data" / "skills" / skill["id"]
    (sdir / "scripts").mkdir(parents=True)
    (sdir / "scripts" / "go.sh").write_bytes(b"echo hi\n")
    widget = ok(
        c.post(
            "/api/layouts",
            json={
                "name": "Adder",
                "catalogue": cat,
                "sources": [{"id": "sum", "name": "Sum", "workflow": "lib:addten:root"}],
                "components": [{"id": "t", "type": "text"}],
            },
        )
    )
    board = ok(
        c.post(
            "/api/dashboards",
            json={
                "name": "Board",
                "placements": [{"id": "p", "source": widget["key"], "x": 0, "y": 0}],
            },
        )
    )
    ok(c.put(f"/api/dashboards/{board['id']}/picture", json={"path": str(pic)}))
    auto = ok(
        c.post(
            "/api/automations",
            json={"name": "Nightly", "run": {"workflow": "lib:addten:root"}, "enabled": False},
        )
    )
    lst = ok(c.post("/api/task-lists", json={"name": "Chores"}))
    parent = ok(c.post("/api/tasks", json={"title": "Clean", "list": lst["id"]}))
    ok(
        c.post(
            "/api/tasks",
            json={
                "title": "Sweep",
                "list": lst["id"],
                "parent": parent["id"],
                "assignee": agent["key"],
            },
        )
    )
    folder = ok(c.post("/api/chat-folders", json={"name": "Work"}))
    chat = ok(c.post("/api/chats", json={"agent": agent["key"], "title": "Hello"}))
    ok(c.patch(f"/api/chats/{chat['id']}", json={"folder": folder["id"]}))
    ok(c.put(f"/api/chats/{chat['id']}/picture", json={"path": str(pic)}))
    ok(c.post(f"/api/chats/{chat['id']}/messages", json={"role": "user", "content": "Hi"}))
    ok(c.post(f"/api/chats/{chat['id']}/messages", json={"role": "assistant", "content": "Hey"}))
    # A second version of the reply, on a branch of its own.
    assert c.portal is not None
    c.portal.call(state(c).ops.chats.fork, chat["id"], 2)
    ok(c.post(f"/api/chats/{chat['id']}/messages", json={"role": "assistant", "content": "Yo"}))
    ok(c.post("/api/database/tables", json={"name": "notes"}))
    ok(c.post("/api/database/records", json={"table": "notes", "key": "a", "data": {"t": 1}}))
    ok(c.post("/api/database/records", json={"table": "notes", "key": "b", "data": {"t": 2}}))
    ws = {"format": "jig.workspace", "version": 1, "id": "ws_mine", "name": "Mine"}
    ws["root"] = {"kind": "area", "id": "a1", "type": "node"}
    ok(c.post("/api/workspaces", json={"workspace": ws, "id": "ws_mine"}))
    shown = ok(c.post("/api/backgrounds", json={"path": str(pic)}))["picture"]
    ok(c.put("/api/layout", json={"workspaces": [{"id": "w1", "name": "Mine"}], "bg": shown}))
    return {
        "cat": cat,
        "prompt": prompt,
        "agent": agent,
        "skill": skill,
        "layout": widget,
        "board": board,
        "auto": auto,
        "list": lst,
        "chat": chat,
        "folder": folder,
    }


def change(c, made) -> None:
    """Change what `fill` made, so a backup made before is a different version of each: a clash,
    not what's here already (docs/library/sharing/importing.md)."""
    ok(c.patch(f"/api/agents/{made['agent']['id']}", json={"greeting": "Changed"}))
    for path in (
        f"/api/layouts/{made['layout']['id']}",
        f"/api/dashboards/{made['board']['id']}",
        f"/api/automations/{made['auto']['id']}",
    ):
        ok(c.patch(path, json={"description": "Changed"}))
    ok(c.post("/api/tasks", json={"title": "Dust", "list": made["list"]["id"]}))
    wf = ok(c.get("/api/workflows/addten"))
    wf["groups"]["root"]["asset"]["description"] = "Adds ten, changed"
    save(c, wf)


def counts(c) -> dict:
    tables = {t["name"]: t["count"] for t in ok(c.get("/api/database"))["tables"]["user"]}
    return {
        "workflows": len(ok(c.get("/api/workflows"))),
        "agents": len(ok(c.get("/api/agents"))["agents"]),
        "layouts": len(ok(c.get("/api/layouts"))["layouts"]),
        "dashboards": len(ok(c.get("/api/dashboards"))["dashboards"]),
        "automations": len(ok(c.get("/api/automations"))["automations"]),
        "chats": ok(c.get("/api/chats"))["total"],
        "notes": tables.get("notes", 0),
    }


def test_export_to_a_file_and_import_from_one(tmp_path):
    """The File menu's dialogs pick paths in the File Browser; the engine writes and reads them
    (docs/library/sharing/README.md)."""
    paths = Paths.under(tmp_path)
    c = TestClient(
        create_app(static_dir=tmp_path / "none", paths=paths, environ={}, log_stderr=False)
    )
    tool = {**workflow({"root": group([OUT], [])}).dump(), "id": "tool", "name": "Tool"}
    c.put("/api/workflows/tool", json=tool)
    r = c.post("/api/export", json={"workflows": ["tool"], "path": "out/tool.jig"}).json()
    assert r["path"] == str(paths.files / "out" / "tool.jig")
    r = restore(c, {"path": r["path"]}).json()
    # Here already as it is: nothing to ask, and nothing written.
    assert r["conflicts"] == [] and [x["id"] for x in r["unchanged"]] == ["tool"]
    tool["groups"]["root"]["nodes"][0]["position"] = [40, 40]
    c.put("/api/workflows/tool", json=tool)
    r = restore(c, {"path": "out/tool.jig"}).json()
    assert [x["id"] for x in r["conflicts"]] == ["tool"]
    r = restore(c, {"path": "out/tool.jig", "conflict": "keep_both"}).json()
    assert [w["name"] for w in r["workflows"]] == ["Tool.001"]
    (paths.files / "bad.json").write_text("{")
    assert restore(c, {"path": "bad.json"}).status_code == 400
    assert restore(c, {"path": "missing.json"}).status_code == 404


def test_a_backup_brings_everything_back_on_a_new_install(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    with client(old) as c:
        made = fill(c, old)
        done = ok(c.post("/api/backup", json={"path": "backup.jig"}))
        written = (old / "files" / "backup.jig").read_bytes()
        # Its fingerprint is the file's SHA-256, as sha256sum and Hash File give it.
        assert done["fingerprint"] == hashlib.sha256(written).hexdigest()
        with sharing.open_file(old / "files" / "backup.jig") as opened:
            pkg = {**opened.meta, "contents": opened.contents, "files": list(opened.files)}
        assert pkg["kind"] == "backup" and pkg["version"] == sharing.PACKAGE_VERSION
        assert pkg["database"] == {"tables": ["notes"]}
        assert {k for k, v in pkg["contents"].items() if v} >= {
            "workflows",
            "prompts",
            "skills",
            "agents",
            "layouts",
            "dashboards",
            "automations",
            "tasks",
            "chats",
            "database",
            "layout",
            "workspaces",
            "catalogues",
        }
        # Pictures and a skill's files go in as themselves, by their path in the data folder.
        agent_id, skill_id, board_id = made["agent"]["id"], made["skill"]["id"], made["board"]["id"]
        assert any(p.startswith(f"agents/{agent_id}/avatar-") for p in pkg["files"])
        assert f"skills/{skill_id}/scripts/go.sh" in pkg["files"]
        assert any(p.startswith(f"dashboards/{board_id}/") for p in pkg["files"])
        assert any(p.startswith(f"chats/{made['chat']['id']}/background-") for p in pkg["files"])
        assert any(p.startswith("window/backgrounds/background-") for p in pkg["files"])
        want = counts(c)
        assert want["notes"] == 2 and want["chats"] == 1

    with client(new) as c:
        target = new / "files" / "backup.jig"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(written)
        seen = ok(c.post("/api/import/inspect", json={"path": "backup.jig"}))
        assert seen["kind"] == "backup" and seen["fingerprint"] == done["fingerprint"]
        assert seen["chats"] == 1 and seen["database"] == ["notes"] and seen["layout"]
        assert seen["files"] == 5 and seen["conflicts"] == []
        got = ok(restore(c, {"path": "backup.jig", "layout": True}))
        assert got["layout"] and not got["skipped"]
        assert counts(c) == want
        agent = ok(c.get(f"/api/agents/{agent_id}"))
        assert (new / "data" / "agents" / agent_id / agent["avatar"]).read_bytes() == PNG
        assert (new / "data" / "skills" / skill_id / "scripts" / "go.sh").read_bytes() == (
            b"echo hi\n"
        )
        chat = ok(c.get(f"/api/chats/{made['chat']['id']}"))
        assert chat["folder"] == made["folder"]["id"]
        assert c.get(f"/api/chats/{chat['id']}/pictures/{chat['background']}").content == PNG
        assert [m["content"] for m in chat["messages_list"]] == ["Hi", "Yo"]
        versions = chat["messages_list"][1]["versions"]
        ok(c.patch(f"/api/chats/{chat['id']}", json={"branch": versions[0]}))
        back = ok(c.get(f"/api/chats/{chat['id']}"))["messages_list"]
        assert [m["content"] for m in back] == ["Hi", "Hey"]
        lists = {lst["name"]: lst for lst in ok(c.get("/api/tasks"))["lists"]}
        sweep = next(t for t in lists["Chores"]["tasks"] if t["title"] == "Sweep")
        assert sweep["assignee"] == made["agent"]["key"]
        layout = ok(c.get("/api/layout"))
        assert layout["workspaces"] == [{"id": "w1", "name": "Mine"}]
        assert c.get(f"/api/backgrounds/{layout['bg']}").content == PNG
        assert any(w["id"] == "ws_mine" for w in ok(c.get("/api/workspaces"))["workspaces"])
        cats = {x["id"] for x in ok(c.get("/api/assets"))["catalogues"]}
        assert made["cat"] in cats


def test_importing_a_backup_again_follows_the_conflict_rule(tmp_path):
    with client(tmp_path) as c:
        made = fill(c, tmp_path)
        ok(c.post("/api/backup", json={"path": "b.jig"}))
        change(c, made)
        before = counts(c)

        asked = ok(restore(c, {"path": "b.jig"}))
        kinds = {x["kind"] for x in asked["conflicts"]}
        assert {"workflow", "agent", "layout", "dashboard", "chat", "database"} <= kinds
        assert counts(c) == before  # asking imports nothing

        skipped = ok(restore(c, {"path": "b.jig", "conflict": "skip"}))
        assert skipped["skipped"] and counts(c) == before

        ok(restore(c, {"path": "b.jig", "conflict": "replace"}))
        assert counts(c) == before

        change(c, made)  # Replace put the backup's versions back
        before = counts(c)
        both = ok(restore(c, {"path": "b.jig", "conflict": "keep_both"}))
        after = counts(c)
        assert after["agents"] == 2 * before["agents"]
        assert after["layouts"] == 2 and after["dashboards"] == 2 and after["chats"] == 2
        # A database can't be kept twice: Keep Both adds only records that aren't here.
        assert after["notes"] == 2
        # The copies use each other, not the originals: references follow new ids.
        board = next(d for d in both["imported"]["dashboards"])
        widget = next(w for w in both["imported"]["layouts"])
        got = ok(c.get(f"/api/dashboards/{board['id']}"))
        assert got["placements"][0]["source"] == f"layout:{widget['id']}"
        assert board["name"] == "Board.001" and widget["id"] != made["layout"]["id"]
        agent = next(a for a in both["imported"]["agents"])
        copy = ok(c.get(f"/api/agents/{agent['id']}"))
        # Its behaviour is here as it is, so the copy uses the one here.
        assert copy["avatar"] and copy["behaviour"] == made["agent"]["behaviour"]
        # A copied task list gets new task ids, its subtasks following.
        lists = [
            lst for lst in ok(c.get("/api/tasks"))["lists"] if lst["name"].startswith("Chores")
        ]
        assert len(lists) == 2
        ids = [{t["id"] for t in lst["tasks"]} for lst in lists]
        assert not ids[0] & ids[1]
        for lst in lists:
            sweep = next(t for t in lst["tasks"] if t["title"] == "Sweep")
            assert sweep["parent"] in {t["id"] for t in lst["tasks"]}


def test_a_restored_automation_arrives_off(tmp_path):
    """It could run a command at its next trigger, so the user turns it on once they've looked
    (docs/library/sharing/importing.md)."""
    with client(tmp_path) as c:
        made = fill(c, tmp_path)
        nightly = next(a for a in ok(c.get("/api/automations"))["automations"])
        ok(c.patch(f"/api/automations/{nightly['id']}", json={"enabled": True}))
        ok(c.post("/api/backup", json={"path": "b.jig"}))
        change(c, made)
        # A copy beside it, and the one here replaced: both off.
        for conflict, name in (("keep_both", "Nightly.001"), ("replace", "Nightly")):
            got = ok(restore(c, {"path": "b.jig", "conflict": conflict}))
            assert [a["name"] for a in got["turned_off"]] == [name], conflict
        autos = ok(c.get("/api/automations"))["automations"]
        assert len(autos) == 2 and not any(a["enabled"] for a in autos)


def test_what_is_here_already_isnt_a_clash(tmp_path):
    """Q4: the same id and content is already here, its files too, so importing the same backup
    asks nothing and writes nothing, and Keep Both makes no copies; whether an automation is on
    doesn't count (docs/library/sharing/importing.md)."""
    with client(tmp_path) as c:
        made = fill(c, tmp_path)
        ok(c.post("/api/backup", json={"path": "b.jig"}))
        ok(c.patch(f"/api/automations/{made['auto']['id']}", json={"enabled": True}))
        before = counts(c)
        asked = ok(restore(c, {"path": "b.jig"}))
        kinds = {x["kind"] for x in asked["unchanged"]}
        assert {"workflow", "agent", "skill", "layout", "dashboard", "automation"} <= kinds
        assert {x["kind"] for x in asked["conflicts"]} <= {"chat", "database"}
        ok(restore(c, {"path": "b.jig", "conflict": "keep_both"}))
        after = counts(c)
        assert {k: after[k] for k in after if k not in ("chats", "notes")} == {
            k: before[k] for k in before if k not in ("chats", "notes")
        }
        auto = ok(c.get(f"/api/automations/{made['auto']['id']}"))
        assert auto["enabled"]  # not written, so not turned off either
        # A skill whose script changed is a different version.
        script = tmp_path / "data" / "skills" / made["skill"]["id"] / "scripts" / "go.sh"
        script.write_bytes(b"echo bye\n")
        asked = ok(restore(c, {"path": "b.jig"}))
        assert made["skill"]["id"] in {x["id"] for x in asked["conflicts"]}
