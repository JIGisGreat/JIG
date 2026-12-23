"""Withdrawn defaults (docs/library/sharing/defaults.md#withdrawn-defaults): what an earlier
version shipped and this one doesn't is removed at start-up while it's as shipped, and kept once
the user has changed it; a shipped list's withdrawn tasks go with an update of the list."""

from __future__ import annotations

import json

from test_import_export import client, doc

TESTING = "c_testing"


def ship(folder, version: int) -> None:
    """Version 1 ships a workflow filed in Testing, a prompt, a widget and an Inbox with a task
    version 2 withdraws; version 2 lists them in `retired.json`."""
    for sub in ("workflows", "prompts", "layouts", "tasks"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
        for p in (folder / sub).glob("*"):
            p.unlink()
    cats = [{"id": "c_ai", "path": "AI"}]
    tasks = [{"id": "t_keep", "title": "Explore"}]
    if version == 1:
        cats.append({"id": TESTING, "path": "Testing"})
        tasks.append({"id": "t_old", "title": "Submit feedback"})
        old = doc("d_old", "Feedback")
        old["groups"]["root"]["asset"] = {"catalogue": TESTING}
        (folder / "workflows" / "d_old.json").write_text(json.dumps(old))
        prompt = "---\nid: p_old\nname: Clean Up\n---\nClean up.\n"
        (folder / "prompts" / "p_old.md").write_text(prompt)
        widget = {"format": "jig.layout", "id": "w_old", "name": "Setup", "type": "widget"}
        (folder / "layouts" / "w_old.json").write_text(json.dumps(widget))
    else:
        retired = {
            "documents": {"workflows": ["d_old"], "prompts": ["p_old"], "layouts": ["w_old"]},
            "tasks": {"inbox": ["t_old"]},
            "catalogues": [{"id": TESTING, "path": "Testing"}],
        }
        (folder / "retired.json").write_text(json.dumps(retired))
    (folder / "catalogues.json").write_text(json.dumps({"catalogues": cats}))
    inbox = {"id": "inbox", "name": "Inbox", "tasks": tasks}
    (folder / "tasks" / "inbox.json").write_text(json.dumps(inbox))


def _start(tmp_path, monkeypatch):
    from jig import sharing

    folder = tmp_path / "shipped"
    ship(folder, 1)
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", folder)
    home = tmp_path / "home"
    return folder, home, client(home)


def _states(c) -> dict[str, str]:
    return {d["id"]: d["status"] for d in c.get("/api/defaults").json()["defaults"]}


def _seeded(c, kind: str) -> dict[str, str]:
    from helpers import state

    return state(c).ops.defaults.state()[kind]


def test_withdrawn_defaults_as_shipped_are_removed(tmp_path, monkeypatch):
    folder, home, c = _start(tmp_path, monkeypatch)
    assert c.get("/api/workflows/d_old").status_code == 200
    ship(folder, 2)
    c = client(home)
    assert c.get("/api/workflows/d_old").status_code == 404
    assert c.get("/api/prompts/p_old").status_code == 404
    assert c.get("/api/layouts/w_old").status_code == 404
    paths = [x["path"] for x in c.get("/api/assets").json()["catalogues"]]
    assert paths == ["AI"]
    assert "d_old" not in _seeded(c, "workflows") and "p_old" not in _seeded(c, "prompts")
    # The untouched Inbox follows the new one, without the withdrawn task.
    titles = [t["title"] for t in c.get("/api/tasks").json()["lists"][0]["tasks"]]
    assert titles == ["Explore"]
    assert _states(c)["inbox"] == "unchanged"


def test_withdrawn_defaults_the_user_changed_are_kept(tmp_path, monkeypatch):
    folder, home, c = _start(tmp_path, monkeypatch)
    mine = c.get("/api/workflows/d_old").json()
    mine["name"] = "My Feedback"
    assert c.put("/api/workflows/d_old", json=mine).status_code == 200
    c.patch("/api/prompts/p_old", json={"template": "Mine.\n"})
    c.patch("/api/tasks/t_old", json={"status": "done"})
    ship(folder, 2)
    c = client(home)
    assert c.get("/api/workflows/d_old").json()["name"] == "My Feedback"
    assert c.get("/api/prompts/p_old").json()["template"].strip() == "Mine."
    # The unchanged widget goes; Testing stays, as the kept workflow is filed in it.
    assert c.get("/api/layouts/w_old").status_code == 404
    paths = [x["path"] for x in c.get("/api/assets").json()["catalogues"]]
    assert "Testing" in paths
    # Kept ones are the user's now: forgotten, so a later start doesn't look at them again.
    assert "d_old" not in _seeded(c, "workflows")
    # The changed Inbox is the user's: left alone, listed as changed.
    titles = [t["title"] for t in c.get("/api/tasks").json()["lists"][0]["tasks"]]
    assert titles == ["Explore", "Submit feedback"]
    assert _states(c)["inbox"] == "changed"


def test_a_shipped_workspace_is_named_apart_from_the_users_own(tmp_path, monkeypatch):
    """Seeded later, a shipped workspace whose name the user's own has takes a free one, and
    reads as unchanged."""
    folder, home, c = _start(tmp_path, monkeypatch)
    ws = {"name": "Mail", "root": {"kind": "area", "id": "x1", "type": "node", "spaces": {}}}
    assert c.post("/api/workspaces", json={"workspace": ws}).status_code == 200
    (folder / "workspaces").mkdir(exist_ok=True)
    shipped = {
        "format": "jig.workspace",
        "version": 1,
        "id": "ws_mail",
        "name": "Mail",
        "root": {"kind": "area", "id": "m1", "type": "mail", "spaces": {}},
    }
    (folder / "workspaces" / "mail.json").write_text(json.dumps(shipped))
    c = client(home)
    names = sorted(w["name"] for w in c.get("/api/workspaces").json()["workspaces"])
    assert names == ["Mail", "Mail.001"]
    assert c.get("/api/workspaces/ws_mail").json()["name"] == "Mail.001"
    assert _states(c)["ws_mail"] == "unchanged"


def test_the_files_tab_on_docker_s_files_folder_opens_the_files_folder(tmp_path, monkeypatch):
    """A Files tab from before the shipped one opened the files folder, still at `/files` on an
    install without one, opens the files folder; any other File Browser stays where it is."""
    from pathlib import Path

    import pytest
    from helpers import state

    if Path("/files").is_dir():
        pytest.skip("this machine has a /files folder")
    _, home, c = _start(tmp_path, monkeypatch)

    def browser(path):
        return {"kind": "area", "id": "x", "type": "files", "spaces": {"files": {"path": path}}}

    layout = {
        "version": 1,
        "workspaces": [
            {"id": "ws-files", "name": "Files", "root": browser("/files")},
            {"id": "ws-mine", "name": "Mine", "root": browser("/files")},
        ],
    }
    (state(c).ops.paths.layout).write_text(json.dumps(layout))
    c = client(home)
    shown = c.get("/api/layout").json()["workspaces"]
    paths = [w["root"]["spaces"]["files"]["path"] for w in shown]
    assert paths == [None, "/files"]
