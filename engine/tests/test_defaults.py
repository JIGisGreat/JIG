"""The default content (docs/library/sharing/defaults.md): seeded, kept up to date, and valid
as shipped."""

from __future__ import annotations

from pathlib import Path

from helpers import node, state
from test_import_export import client, doc


def shipped(folder, version: str = "one") -> None:
    import json

    (folder / "workflows").mkdir(parents=True, exist_ok=True)
    (folder / "workspaces").mkdir(parents=True, exist_ok=True)
    d = doc("d_chat", "Chat", [node("s", "input.string", values={"string": version})])
    (folder / "workflows" / "chat.json").write_text(json.dumps(d))
    (folder / "catalogues.json").write_text(
        json.dumps({"catalogues": [{"id": "c_ai", "path": "AI"}]})
    )
    ws = {
        "format": "jig.workspace",
        "version": 1,
        "id": "ws_layout",
        "name": "Layout",
        "startup": True,
        "root": {"kind": "area", "id": "a1", "type": "node", "spaces": {}},
    }
    (folder / "workspaces" / "layout.json").write_text(json.dumps(ws))


def test_defaults_are_seeded_on_first_start_and_kept_up_to_date(tmp_path, monkeypatch):
    from jig import sharing

    folder = tmp_path / "shipped"
    shipped(folder)
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", folder)
    home = tmp_path / "home"
    c = client(home)
    assert [w["name"] for w in c.get("/api/workflows").json()] == ["Chat"]
    assert c.get("/api/workflows").json()[0]["default"] == "unchanged"
    assert [x["path"] for x in c.get("/api/assets").json()["catalogues"]] == ["AI"]
    assert c.get("/api/layout").json()["workspaces"][0]["name"] == "Layout"
    # The shipped workspace is seeded as a workspace asset, which the startup tab remembers.
    assert c.get("/api/workspaces").json()["workspaces"][0]["key"] == "workspace:ws_layout"
    assert c.get("/api/layout").json()["workspaces"][0]["saved"] == "workspace:ws_layout"

    # A newer version of JIG ships a newer Chat: the unchanged copy follows it.
    shipped(folder, "two")
    c = client(home)
    nodes = c.get("/api/workflows/d_chat").json()["groups"]["root"]["nodes"]
    assert nodes[0]["values"] == {"string": "two"}

    # Once the user changes it, it's theirs: updates leave it, and it's listed as changed.
    mine = doc("d_chat", "My Chat")
    c.put("/api/workflows/d_chat", json=mine)
    shipped(folder, "three")
    c = client(home)
    assert c.get("/api/workflows/d_chat").json()["name"] == "My Chat"
    states = {d["id"]: d["status"] for d in c.get("/api/defaults").json()["defaults"]}
    assert states == {"d_chat": "changed", "ws_layout": "unchanged", "c_ai": "unchanged"}

    # Revert to Default, then delete it: not brought back on start, listed as deleted.
    assert c.post("/api/defaults/d_chat/restore").json()["name"] == "Chat"
    assert c.get("/api/workflows/d_chat").json()["groups"]["root"]["nodes"][0]["values"] == {
        "string": "three"
    }
    c.delete("/api/workflows/d_chat")
    c = client(home)
    assert c.get("/api/workflows").json() == []
    assert {d["id"]: d["status"] for d in c.get("/api/defaults").json()["defaults"]}[
        "d_chat"
    ] == "deleted"
    # A locked default isn't reverted.
    c.post("/api/defaults/d_chat/restore")
    c.post("/api/workflows/d_chat/lock")
    assert c.post("/api/defaults/d_chat/restore").status_code == 423


def shipped_kinds(folder, version: str = "one") -> None:
    """A prompt, a skill with a file of its own, the Inbox with a task, and an agent with its
    avatar, as defaults."""
    import json

    for sub in ("prompts", "skills/helper/scripts", "tasks", "agents/helper"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    (folder / "prompts" / "greet.md").write_text(f"---\nname: Greet\n---\nSay {version}.\n")
    skill = f"---\nname: Helper\ndescription: Helps {version}\n---\nHelp.\n"
    (folder / "skills" / "helper" / "SKILL.md").write_text(skill)
    (folder / "skills" / "helper" / "scripts" / "run.py").write_text("print(1)\n")
    inbox = {"id": "inbox", "name": "Inbox", "tasks": [{"id": "t1", "title": f"Try {version}"}]}
    (folder / "tasks" / "inbox.json").write_text(json.dumps(inbox))
    agent = {"id": "helper", "name": "Helper", "avatar": "avatar-0123456789ab.png"}
    (folder / "agents" / "helper.json").write_text(json.dumps(agent))
    (folder / "agents" / "helper" / "avatar-0123456789ab.png").write_bytes(b"\x89PNG")


def test_prompts_skills_task_lists_and_pictures_are_defaults_too(tmp_path, monkeypatch):
    from jig import sharing

    folder = tmp_path / "shipped"
    shipped_kinds(folder)
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", folder)
    home = tmp_path / "home"
    c = client(home)
    assert c.get("/api/prompts/greet").json()["template"].strip() == "Say one."
    assert c.get("/api/skills/helper").json()["files"] == ["scripts/run.py"]
    # The shipped Inbox replaces the empty one the task store makes.
    assert [t["title"] for t in c.get("/api/tasks").json()["lists"][0]["tasks"]] == ["Try one"]
    avatar = c.get("/api/agents/helper").json()["avatar"]
    assert c.get(f"/api/agents/helper/pictures/{avatar}").content == b"\x89PNG"
    states = {(d["kind"], d["id"]): d for d in c.get("/api/defaults").json()["defaults"]}
    assert states[("prompt", "greet")]["name"] == "Greet"
    assert {d["status"] for d in states.values()} == {"unchanged"}

    # Unchanged ones follow a newer version; a ticked task makes the list the user's.
    shipped_kinds(folder, "two")
    c = client(home)
    assert c.get("/api/prompts/greet").json()["template"].strip() == "Say two."
    assert "Helps two" in c.get("/api/skills/helper").json()["description"]
    task = c.get("/api/tasks").json()["lists"][0]["tasks"][0]
    assert task["title"] == "Try two"
    c.patch(f"/api/tasks/{task['id']}", json={"status": "done"})
    shipped_kinds(folder, "three")
    c = client(home)
    assert c.get("/api/tasks").json()["lists"][0]["tasks"][0]["title"] == "Try two"
    states = {d["id"]: d["status"] for d in c.get("/api/defaults").json()["defaults"]}
    assert states["inbox"] == "changed" and states["greet"] == "unchanged"

    # A deleted prompt is listed so, and comes back when asked.
    c.delete("/api/prompts/greet")
    assert {d["id"]: d["status"] for d in c.get("/api/defaults").json()["defaults"]}[
        "greet"
    ] == "deleted"
    assert c.post("/api/defaults/greet/restore").json() == {
        "kind": "prompt",
        "id": "greet",
        "name": "Greet",
    }
    assert c.get("/api/prompts/greet").json()["template"].strip() == "Say three."
    assert c.post("/api/defaults/inbox/restore").status_code == 200
    assert c.get("/api/tasks").json()["lists"][0]["tasks"][0]["title"] == "Try three"


def test_restoring_a_list_carries_the_users_tasks_to_its_statuses(tmp_path, monkeypatch):
    """A set of the list's own goes with Restore Default, its tasks taking the shipped set's."""
    from jig import sharing

    folder = tmp_path / "shipped"
    shipped_kinds(folder)
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", folder)
    c = client(tmp_path / "home")
    statuses = [*c.get("/api/tasks").json()["lists"][0]["statuses"]]
    statuses.insert(-2, {"id": "shipped", "name": "Shipped", "category": "done"})
    c.patch("/api/task-lists/inbox", json={"statuses": statuses})
    mine = c.post("/api/tasks", json={"title": "Mine", "status": "shipped"}).json()
    assert c.post("/api/defaults/inbox/restore").status_code == 200
    lst = c.get("/api/tasks").json()["lists"][0]
    assert not lst["own_statuses"]
    back = next(t for t in lst["tasks"] if t["id"] == mine["id"])
    assert back["status"] == "done" and back["completed"] == mine["completed"]
    assert back["history"][0]["text"] == "Marked done"


def test_a_shipped_task_moved_to_another_list_stays_there(tmp_path, monkeypatch):
    """B55: Restore leaves out a shipped task the user moved to another list, so no two lists
    hold it, and Defaults counts the moved one as there, so the list isn't offered for it."""
    import json

    from jig import sharing

    folder = tmp_path / "shipped"
    shipped_kinds(folder)
    two = {"id": "t2", "title": "Stay"}
    inbox = json.loads((folder / "tasks" / "inbox.json").read_text())
    (folder / "tasks" / "inbox.json").write_text(
        json.dumps({**inbox, "tasks": [*inbox["tasks"], two]})
    )
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", folder)
    home = tmp_path / "home"
    c = client(home)
    work = c.post("/api/task-lists", json={"name": "Work"}).json()
    c.patch("/api/tasks/t1", json={"list": work["id"]})

    def lists():
        return {x["id"]: [t["id"] for t in x["tasks"]] for x in c.get("/api/tasks").json()["lists"]}

    def status():
        return {d["id"]: d["status"] for d in c.get("/api/defaults").json()["defaults"]}["inbox"]

    assert lists() == {"inbox": ["t2"], work["id"]: ["t1"]}
    assert status() == "unchanged"
    # Changed by its own task, Restore puts that back and leaves the moved one where it is.
    c.patch("/api/tasks/t2", json={"title": "Mine"})
    assert status() == "changed"
    assert c.post("/api/defaults/inbox/restore").status_code == 200
    assert lists() == {"inbox": ["t2"], work["id"]: ["t1"]}
    assert status() == "unchanged"
    # With every shipped task moved, the list is still the default, and starting again adds none.
    c.patch("/api/tasks/t2", json={"list": work["id"]})
    assert status() == "unchanged"
    c = client(home)
    assert lists() == {"inbox": [], work["id"]: ["t1", "t2"]}


def test_an_install_from_v0_1_gets_what_its_updated_defaults_use(tmp_path, monkeypatch):
    """v0.1's defaults (the browser suite's, e2e/defaults/), then this version's: an unchanged
    Assistant, Home and Summarize Text follow it, with the prompts, skills, widgets and
    catalogues they now use; the Inbox the install had is the user's, and stays theirs."""
    from jig import sharing

    shipped = Path(sharing.__file__).parents[1] / "defaults"
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", shipped.parents[2] / "e2e" / "defaults")
    home = tmp_path / "home"
    c = client(home)
    c.post("/api/tasks", json={"list": "inbox", "title": "My own task"})
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", shipped)
    c = client(home)
    assert c.get("/api/agents/assistant").json()["prompt"] == "prompt:core"
    for key in ("prompts/core", "prompts/summarize", "skills/skill-architect"):
        assert c.get(f"/api/{key}").status_code == 200, key
    for p in c.get("/api/dashboards/home").json()["placements"]:
        if p["source"].startswith("widget:"):
            assert c.get(f"/api/layouts/{p['source'][7:]}").status_code == 200, p["source"]
    states = {d["id"]: d["status"] for d in c.get("/api/defaults").json()["defaults"]}
    # Filed where they were shipped; what nothing uses is offered, not added.
    assert states["2bf6b4d4-bf25-44b8-b577-79f93b084107"] == "unchanged"
    assert states["inbox"] == "new" and states["proofreader"] == "new"
    # Adding the Inbox's tasks keeps the user's own, and they don't make it changed.
    assert c.post("/api/defaults/inbox/restore").status_code == 200
    titles = [t["title"] for t in c.get("/api/tasks").json()["lists"][0]["tasks"]]
    assert "Explore JIG" in titles and titles[-1] == "My own task"
    states = {d["id"]: d["status"] for d in c.get("/api/defaults").json()["defaults"]}
    assert states["inbox"] == "unchanged"
    done = [t for t in c.get("/api/tasks").json()["lists"][0]["tasks"] if t["status"] == "done"]
    assert done and all(t["completed"] for t in done)


def test_the_shipped_defaults_are_valid(tmp_path, monkeypatch):
    """Every default workflow compiles, links only defaults, and the workspaces are trees."""
    from jig import sharing
    from jig.compiler import compile_workflow
    from jig.document import Workflow
    from jig.registry import default_registry

    real = Path(sharing.__file__).parents[1] / "defaults"
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", real)
    c = client(tmp_path)  # entered already
    reg = default_registry()
    ids = {w["id"] for w in c.get("/api/workflows").json()}
    assert len(ids) >= 4
    for wid in ids:
        wf, missing = state(c).library.resolve_workflow(
            Workflow.model_validate(c.get(f"/api/workflows/{wid}").json())
        )
        plan = compile_workflow(wf, reg, missing=missing)
        assert not missing and not [i for i in plan.issues if i.severity == "error"], (
            wid,
            plan.issues,
        )
    assert all(d["status"] == "unchanged" for d in c.get("/api/defaults").json()["defaults"])
    # Their ids are unique across kinds: Restore Default names one by its id alone.
    listed = [d["id"] for d in c.get("/api/defaults").json()["defaults"]]
    assert len(listed) == len(set(listed))
    kinds = {d["kind"] for d in c.get("/api/defaults").json()["defaults"]}
    assert kinds >= {"prompt", "skill", "task", "agent", "layout", "dashboard", "workspace"}
    names = [
        "Chat",
        "Tasks",
        "Automation",
        "Resources",
        "Workflows",
        "Agents",
        "Layouts",
        "Sites",
        "Database",
        "Files",
        "Terminal",
    ]
    closed = ["Calendar", "Contacts", "Mail", "Images", "Media", "3D", "Canvas"]
    # Every shipped workspace is a workspace asset to add from +, the closed ones too.
    listed = c.get("/api/workspaces").json()["workspaces"]
    assert sorted(w["name"] for w in listed) == sorted(names + closed)
    # Home first, showing the default Home dashboard and the tab it opens on, then the startup
    # workspaces, whose areas' ids are unique across the window.
    layout = c.get("/api/layout").json()
    assert [w["name"] for w in layout["workspaces"]] == ["Home", *names]
    home = layout["workspaces"][0]
    assert home["home"] and layout["active"] == home["id"]
    assert home["root"]["spaces"]["dashboard"]["dashboard"] == "dashboard:home"
    ids, stack = [], [w["root"] for w in layout["workspaces"]]
    while stack:
        n = stack.pop()
        ids.append(n["id"])
        stack += [n[k] for k in ("a", "b") if k in n]
    assert len(ids) == len(set(ids))
    # Home: Welcome, a chat and the Inbox, and none of the testers' feedback tooling.
    board = c.get("/api/dashboards/home").json()
    assert [p["id"] for p in board["placements"]] == ["welcome", "chat", "tasks"]
    assert [p["area"]["type"] for p in board["placements"][1:]] == ["chat", "tasks"]
    # Prompts, skills and the Inbox's tasks are seeded too; the agents have no pictures.
    for pid in ("core", "summarize", "proofreader-prompt", "jig-help-prompt"):
        assert c.get(f"/api/prompts/{pid}").status_code == 200, pid
    assert c.get("/api/skills/prompt-architect").status_code == 200
    inbox = c.get("/api/tasks").json()["lists"][0]
    assert inbox["id"] == "inbox" and any(t["title"] == "Explore JIG" for t in inbox["tasks"])
    assert not any("eedback" in t["title"] for t in inbox["tasks"])
    assistant = c.get("/api/agents/assistant").json()
    assert assistant["values"]["agent_model"] == "" and assistant["prompt"] == "prompt:core"
    assert assistant["avatar"] is None and assistant["background"] is None
    helper = c.get("/api/agents/jig-help").json()
    assert helper["prompt"] == "prompt:jig-help-prompt" and helper["values"]["agent_model"] == ""


def test_shipped_workspaces_are_workspace_assets_seeded_once(tmp_path, monkeypatch):
    """The shipped workspaces are seeded as saved workspaces: the startup ones open, the rest
    closed in +. One shipped later, or to an install from before they were assets, is added at
    start-up; one the user deleted stays deleted; Restore Default brings it back."""
    import json

    from jig import sharing

    folder = tmp_path / "shipped"
    shipped(folder)
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", folder)
    home = tmp_path / "home"
    c = client(home)
    assert [w["name"] for w in c.get("/api/workspaces").json()["workspaces"]] == ["Layout"]
    later = {
        "format": "jig.workspace",
        "version": 1,
        "id": "ws_mail",
        "name": "Mail",
        "catalogue": "c_ai",
        "asset": {"author": "JIG", "licence": "CC0-1.0"},
        "root": {"kind": "area", "id": "m1", "type": "mail", "spaces": {}},
    }
    (folder / "workspaces" / "mail.json").write_text(json.dumps(later))
    c = client(home)
    listed = {w["name"]: w for w in c.get("/api/workspaces").json()["workspaces"]}
    assert set(listed) == {"Layout", "Mail"}
    assert listed["Mail"]["asset"]["licence"] == "CC0-1.0"
    assert listed["Mail"]["catalogue"] == "c_ai"
    # Added closed: the window's layout is the user's.
    assert [w["name"] for w in c.get("/api/layout").json()["workspaces"]] == ["Layout"]
    c.delete("/api/workspaces/ws_mail")
    c = client(home)
    assert [w["name"] for w in c.get("/api/workspaces").json()["workspaces"]] == ["Layout"]
    states = {d["id"]: d["status"] for d in c.get("/api/defaults").json()["defaults"]}
    assert states["ws_mail"] == "deleted"
    assert c.post("/api/defaults/ws_mail/restore").json()["kind"] == "workspace"
    assert c.get("/api/workspaces/ws_mail").json()["name"] == "Mail"
