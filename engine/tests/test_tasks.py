"""Tasks, their lists, nodes and history (docs/automation/tasks.md)."""

from __future__ import annotations

import json
from datetime import datetime

from helpers import IN, OUT, group, link, sock, state
from test_automations import app_client, doubler, queue, save, wait_done

from jig.task_filters import due_bucket, matches
from jig.task_statuses import DEFAULT
from jig.tasks import Task, TaskList, TaskStore


def titles(c, list_id: str = "inbox") -> list[str]:
    lists = {x["id"]: x for x in c.get("/api/tasks").json()["lists"]}
    return [t["title"] for t in lists[list_id]["tasks"]]


def test_subtasks_are_walked_in_order_at_any_depth_without_recursion():
    tasks = [Task(id="t0", title="0")]
    tasks += [Task(id=f"t{i}", title=str(i), parent=f"t{i - 1}") for i in range(1, 3000)]
    tasks.append(Task(id="other", title="Other"))
    lst = TaskList(id="l", name="L", tasks=tasks)
    tree = lst.tree()
    assert tree[-1] == (tasks[-1], 0) and tree[2999][1] == 2999
    assert len(lst.subtree("t2990")) == 10


def test_a_cycle_written_by_hand_still_shows_its_tasks():
    lst = TaskList(tasks=[Task(id="a", parent="b"), Task(id="b", parent="a")])
    assert {t.id for t, _ in lst.tree()} == {"a", "b"}


def test_fields_are_tidied_and_checked():
    t = Task.model_validate(
        {
            "title": "  Buy   milk ",
            "tags": "home, errands, home",
            "assignee": "me",
            "due": "2026-10-06",
        }
    )
    assert (t.title, t.tags, t.assignee) == ("Buy milk", ["home", "errands"], "user")
    assert Task(due="2026-10-06T17:00:00").due == "2026-10-06T17:00"
    for bad in ({"due": "tomorrow"}, {"due": "2026-02-30"}, {"assignee": "bob"}):
        try:
            Task.model_validate(bad)
        except ValueError:
            continue
        raise AssertionError(f"{bad} was taken")


def test_filters():
    now = datetime(2026, 10, 5, 12, 0)
    late = Task(title="Late", due="2026-10-04")
    today = Task(title="Today", due="2026-10-05T18:00", tags=["Work"])
    soon = Task(title="Soon", due="2026-10-09", assignee="agent:writer")
    done = Task(title="Done", status="done", assignee=None)
    assert [due_bucket(t, now) for t in (late, today, soon, done)] == [
        "overdue",
        "today",
        "week",
        "none",
    ]
    tasks = [late, today, soon, done]

    def pick(**f):
        return [t.title for t in tasks if matches(t, f, now)]

    assert pick() == ["Late", "Today", "Soon"]
    assert pick(status="any", assignee="nobody") == ["Done"]
    assert pick(assignee="agents") == ["Soon"]
    assert pick(due="today") == ["Late", "Today"]
    assert pick(due="week") == ["Late", "Today", "Soon"]
    assert pick(tag="work") == ["Today"]
    held = [Task(title=s.id, status=s.id) for s in DEFAULT]
    assert [t.title for t in held if matches(t, {}, now)] == [
        "planned",
        "todo",
        "doing",
        "for_review",
        "approved",
        "on_hold",
    ]
    assert pick(query="soo") == ["Soon"]
    # Each word on its own, in any field: "work" is Today's tag.
    assert pick(query="work tod") == ["Today"]
    assert pick(query="work soon") == []


def test_the_inbox_is_always_there_and_unreadable_lists_are_left_alone(tmp_path):
    (tmp_path / "bad.json").write_text("{nope")
    store = TaskStore(tmp_path)
    assert [x.id for x in store.ordered()] == ["inbox"] and "bad" in store.broken


def test_tasks_are_created_changed_moved_and_deleted(tmp_path):
    with app_client(tmp_path) as c:
        t = c.post("/api/tasks", json={"title": "Report", "tags": "work"}).json()
        assert t["list"] == "inbox" and t["by"]["kind"] == "user"
        assert t["history"][0]["text"] == "Created"
        kid = c.post("/api/tasks", json={"title": "Outline", "parent": t["id"]}).json()
        c.post("/api/tasks", json={"title": "First", "before": t["id"]})
        assert titles(c) == ["First", "Report", "Outline"]
        stored = json.loads((tmp_path / "data" / "tasks" / "inbox.json").read_text())
        assert stored["name"] == "Inbox" and len(stored["tasks"]) == 3

        done = c.patch(f"/api/tasks/{t['id']}", json={"status": "done", "notes": "x"}).json()
        assert done["completed"] and done["history"][0]["text"] == "Marked done, changed the notes"
        back = c.patch(f"/api/tasks/{t['id']}", json={"status": "todo"}).json()
        assert back["completed"] is None and back["history"][0]["text"] == "Reopened"
        held = c.patch(f"/api/tasks/{t['id']}", json={"status": "on_hold"}).json()
        assert held["history"][0]["text"] == "Set to on hold"

        work = c.post("/api/task-lists", json={"name": "Work"}).json()
        moved = c.patch(f"/api/tasks/{t['id']}", json={"list": work["id"]}).json()
        assert moved["list"] == work["id"] and moved["history"][0]["text"] == "Moved to “Work”"
        assert titles(c) == ["First"] and titles(c, work["id"]) == ["Report", "Outline"]
        assert c.get(f"/api/tasks/{kid['id']}").json()["parent"] == t["id"]

        inside = c.patch(f"/api/tasks/{t['id']}", json={"parent": kid["id"]})
        assert inside.status_code == 400 and "inside itself" in inside.json()["detail"]
        assert c.post("/api/tasks", json={"title": "?", "parent": "nope"}).status_code == 400

        gone = c.delete(f"/api/tasks/{t['id']}").json()
        assert gone["ids"] == [t["id"], kid["id"]] and titles(c, work["id"]) == []
        assert c.get(f"/api/tasks/{kid['id']}").status_code == 404


def test_a_deleted_task_comes_back_with_its_id_and_history(tmp_path):
    with app_client(tmp_path) as c:
        t = c.post("/api/tasks", json={"title": "Keep"}).json()
        c.post("/api/tasks", json={"title": "After"})
        c.patch(f"/api/tasks/{t['id']}", json={"status": "doing"})
        saved = c.get(f"/api/tasks/{t['id']}").json()
        after = c.get("/api/tasks").json()["lists"][0]["tasks"][1]["id"]
        c.delete(f"/api/tasks/{t['id']}")
        back = c.post("/api/tasks", json={**saved, "before": after}).json()
        assert back["id"] == t["id"] and back["history"] == saved["history"]
        assert titles(c) == ["Keep", "After"]
        assert c.post("/api/tasks", json=saved).status_code == 400  # the id is taken


def test_lists_are_renamed_and_deleted_with_their_tasks_but_not_the_inbox(tmp_path):
    with app_client(tmp_path) as c:
        lst = c.post("/api/task-lists", json={"name": "Home"}).json()
        c.post("/api/tasks", json={"title": "Dishes", "list": "Home"})  # by name
        renamed = c.patch(f"/api/task-lists/{lst['id']}", json={"name": "House"}).json()
        assert renamed["name"] == "House" and renamed["open"] == 1
        assert [x["name"] for x in c.get("/api/tasks").json()["lists"]] == ["Inbox", "House"]
        assert c.delete("/api/task-lists/inbox").status_code == 400
        assert c.delete(f"/api/task-lists/{lst['id']}").json() == {"id": lst["id"]}
        assert not (tmp_path / "data" / "tasks" / f"{lst['id']}.json").exists()


def test_a_tasks_workflow_runs_with_the_task_as_its_source(tmp_path):
    with app_client(tmp_path) as c:
        echo = group(
            [IN, OUT],
            [link("in", "t", "out", "r")],
            inputs=[sock("t", "string", "T", "none")],
            outputs=[sock("r", "string", "R")],
        )
        key = save(c, "echo", "Echo", echo)
        t = c.post(
            "/api/tasks",
            json={
                "title": "Say hi",
                "run": {"workflow": key},
                "inputs": {"t": {"kind": "event", "field": "title"}},
            },
        ).json()
        assert t["target"]["name"] == "Echo" and t["target"]["inputs"][0]["id"] == "t"
        started = c.post(f"/api/tasks/{t['id']}/run").json()
        assert wait_done(c, started["run"])["status"] == "succeeded"
        run = queue(c)[started["run"]]
        assert run["source"] == {"kind": "task", "id": t["id"], "title": "Say hi", "list": "inbox"}
        results = [e for e in state(c).log.entries if e["level"] == "result"]
        assert results[-1]["outputs"][0]["value"] == "Say hi"
        history = c.get(f"/api/tasks/{t['id']}").json()["history"]
        assert history[0]["text"] == "Ran “Echo”: it succeeded"

        other = save(c, "dbl", "Doubler", doubler())
        changed = c.patch(f"/api/tasks/{t['id']}", json={"run": {"workflow": other}}).json()
        assert changed["inputs"] == {}  # they belonged to the old workflow's sockets
        wrong = c.patch(f"/api/tasks/{t['id']}", json={"run": {"workflow": "lib:dbI:root"}})
        assert wrong.status_code == 400 and f"Did you mean '{other}'?" in wrong.json()["detail"]
        lost = c.post("/api/tasks", json={"title": "Lost", "run": {"workflow": "lib:no:root"}})
        assert lost.status_code == 400 and "nothing was saved" in lost.json()["detail"]

        nothing = c.post("/api/tasks", json={"title": "Plain"}).json()
        failed = c.post(f"/api/tasks/{nothing['id']}/run").json()
        assert failed["run"] is None and state(c).log.entries[-1]["notify"] is True


def test_operation_nodes_manage_tasks_and_say_who_did_it(tmp_path):
    from test_operations import one

    with app_client(tmp_path) as c:
        made = one(c, "tasks.create_list", {"name": "Bot"}, "id")
        list_id = made["outputs"]["r"]
        made = one(c, "tasks.create", {"title": "Filed", "list": "Bot", "due": "2026-10-06"}, "id")
        task_id = made["outputs"]["r"]
        sub = one(c, "tasks.create", {"title": "Step", "parent": task_id}, "id")
        assert c.get(f"/api/tasks/{sub['outputs']['r']}").json()["list"] == list_id
        t = c.get(f"/api/tasks/{task_id}").json()
        assert t["by"]["kind"] == "run" and "Ops" in t["by"]["text"]
        changed = one(c, "tasks.update", {"id": task_id, "changes": {"priority": "high"}}, "id")
        done = one(c, "tasks.complete", {"id": task_id, "note": "All done"}, "id")
        assert changed["outputs"]["r"] == done["outputs"]["r"] == task_id
        t = c.get(f"/api/tasks/{task_id}").json()
        assert t["priority"] == "high" and t["status"] == "done"
        assert t["history"][0]["text"] == "Marked done: All done"
        listed = one(c, "tasks.list", {"list": "Bot", "status": "any"}, "tasks", "json")
        depths = [(x["title"], x["depth"]) for x in listed["outputs"]["r"]]
        assert depths == [("Filed", 0), ("Step", 1)]
        title = one(c, "tasks.get", {"id": task_id}, "title")
        assert title["outputs"]["r"] == "Filed"
        lists = one(c, "tasks.list_lists", {}, "lists", "json")["outputs"]["r"]
        assert [x["name"] for x in lists] == ["Inbox", "Bot"]
        one(
            c,
            "tasks.update_list",
            {"list": list_id, "changes": {"name": "Robot"}},
            "list_out",
            "json",
        )
        one(c, "tasks.delete", {"id": task_id}, "id")
        assert titles(c, list_id) == []
        one(c, "tasks.delete_list", {"list": "Robot"}, "id")
        assert [x["id"] for x in c.get("/api/tasks").json()["lists"]] == ["inbox"]


def test_create_task_suggests_who_and_picks_a_date(tmp_path):
    from test_agents import client, make_agent

    with client(tmp_path) as c:
        make_agent(c)
        values = [x["value"] for x in c.get("/api/suggest/assignees").json()["items"]]
        assert values[:2] == ["user", "me"] and values[2].startswith("agent:")
        create = next(n for n in c.get("/api/nodes").json()["nodes"] if n["id"] == "tasks.create")
        inputs = {i["id"]: i for i in create["inputs"]}
        assert inputs["assignee"]["suggest"] == "assignees"
        assert inputs["due"]["subtype"] == "date"


def test_update_task_changes_the_fields_picked_as_sockets(tmp_path):
    from helpers import node
    from test_operations import doc, root, run

    with app_client(tmp_path) as c:
        made = c.post(
            "/api/tasks",
            json={"title": "Write", "notes": "Kept", "due": "2026-10-06", "tags": "a, b"},
        ).json()
        fields = [
            {"id": f, "name": f.title(), "type": "string"} for f in ("due", "assignee", "tags")
        ]
        changes = {"due": "2026-12-01", "priority": "high"}
        values = {"id": made["id"], "changes": changes, "due": "2026-11-02", "assignee": ""}
        d = doc(
            "ops",
            "Ops",
            root(
                [node("n", "tasks.update", values=values, items={"fields": fields})],
                [link("n", "task", "out", "r")],
                [sock("r", "json", "R")],
            ),
        )
        assert run(c, d)["status"] == "succeeded"
        t = c.get(f"/api/tasks/{made['id']}").json()
        # The socket wins over Changes, Changes' other fields apply, a picked field left empty
        # clears it, and one not picked is left as it is.
        assert (t["due"], t["priority"]) == ("2026-11-02", "high")
        assert (t["assignee"], t["tags"], t["notes"]) == (None, [], "Kept")


def chat_turn(c, agent: dict, *texts: str, chat: dict | None = None) -> dict:
    from test_agents import replied, send, wait_run

    chat = chat or c.post("/api/chats", json={"agent": agent["key"]}).json()
    for text in texts:
        sent = send(c, chat["id"], text)
        wait_run(c, sent["run"])
        replied(c, chat["id"], sent["run"])
    return chat


def test_a_turns_tasks_go_to_the_chats_own_list(tmp_path, monkeypatch):
    from test_agents import Model, call, client, make_agent, say

    model = Model(
        monkeypatch,
        call("list_tasks", list="this"),
        call("create_task", title="Find the files"),
        call("create_task", title="Buy milk", list="Inbox"),
        call("list_tasks", list="this"),
        say("Planned"),
    )
    with client(tmp_path) as c:
        tools = [
            {"kind": "node", "ref": ref, "approval": "never"}
            for ref in ("tasks.create", "tasks.list")
        ]
        agent = make_agent(c, tools=tools)
        chat = chat_turn(c, agent, "Tidy my photos")
        lists = c.get("/api/tasks").json()["lists"]
        # Made when first used, named after the chat, after the user's lists; Inbox when named.
        assert [(x["name"], x["chat"]) for x in lists] == [
            ("Inbox", None),
            ("Tidy my photos", chat["id"]),
        ]
        mine = lists[1]["id"]
        assert titles(c, mine) == ["Find the files"] and titles(c) == ["Buy milk"]
        # “this” found nothing before the list was made, then the chat's tasks alone.
        assert json.loads(model.requests[1]["messages"][-1]["content"])["Count"] == 0
        found = json.loads(model.requests[4]["messages"][-1]["content"])["Tasks"]
        assert [t["title"] for t in found] == ["Find the files"]

        # Renamed with the chat; a package doesn't carry it.
        c.patch(f"/api/chats/{chat['id']}", json={"title": "Photos"})
        assert {x["id"]: x["name"] for x in c.get("/api/tasks").json()["lists"]}[mine] == "Photos"
        assert mine not in state(c).ops._package_ids("tasks")

        # Deleted with the chat.
        assert c.delete(f"/api/chats/{chat['id']}").status_code == 200
        assert [x["id"] for x in c.get("/api/tasks").json()["lists"]] == ["inbox"]
        assert not (state(c).ops.tasks.folder / f"{mine}.json").exists()


def test_a_chats_list_is_made_once_when_two_nodes_ask_at_once(tmp_path):
    import asyncio

    from test_agents import client, make_agent
    from test_branches import on_loop

    with client(tmp_path) as c:
        ops = state(c).ops
        chat = c.post("/api/chats", json={"agent": make_agent(c)["key"]}).json()

        async def both():
            return await asyncio.gather(*(ops.chat_task_list(chat["id"]) for _ in range(2)))

        # Two Create Task nodes side by side in a turn: the second finds the first's list.
        one, two = on_loop(c, both)
        assert one == two == f"chat-{chat['id']}"
        assert [x["chat"] for x in c.get("/api/tasks").json()["lists"]] == [None, chat["id"]]


def test_this_is_only_a_chats_turn(tmp_path):
    from test_agents import client, wait_run
    from test_resources import one_node

    with client(tmp_path) as c:
        doc = one_node("tasks.create", {"title": "A", "list": "this"}, "id", "string")
        events = wait_run(c, c.post("/api/run", json={"workflow": doc}).json()["run"])
        assert "this run isn't one" in json.dumps(events)
        assert titles(c) == []


def test_an_imported_list_never_reuses_a_task_id_another_list_has(tmp_path):
    with app_client(tmp_path) as c:
        mine = c.post("/api/tasks", json={"title": "Mine"}).json()
        pkg = {
            "format": "jig.package",
            "version": 1,
            "kind": "share",
            "contents": {
                "tasks": {
                    "theirs": {
                        "id": "theirs",
                        "name": "Theirs",
                        "tasks": [
                            {"id": mine["id"], "title": "Imported"},
                            {"id": "kid", "title": "Kid", "parent": mine["id"]},
                        ],
                    }
                }
            },
        }
        r = c.post(
            "/api/import", json={"data": pkg, "conflict": "replace", "allow_untrusted": True}
        )
        assert r.status_code == 200, r.text
        assert c.get(f"/api/tasks/{mine['id']}").json()["title"] == "Mine"
        assert c.patch(f"/api/tasks/{mine['id']}", json={"title": "Still mine"}).json()["list"] == (
            "inbox"
        )
        lists = {x["id"]: x for x in c.get("/api/tasks").json()["lists"]}
        theirs = {t["title"]: t for t in lists["theirs"]["tasks"]}
        assert theirs["Imported"]["id"] != mine["id"] and theirs["Kid"]["id"] == "kid"
        assert theirs["Kid"]["parent"] == theirs["Imported"]["id"]
