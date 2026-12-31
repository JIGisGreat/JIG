"""Making, changing and deleting many tasks at once (docs/automation/tasks.md#operations-and-nodes):
one request, one write per list and one entry in the log."""

from __future__ import annotations

import json
import time

from helpers import state
from test_automations import app_client
from test_tasks import titles

from jig.operations import tasks as task_ops


def written(c) -> list[str]:
    """The lists written from now on, by id; and the log emptied, for `logged`."""
    ops = state(c).ops
    out: list[str] = []
    save = ops.tasks.save

    def saving(lst):
        out.append(lst.id)
        save(lst)

    ops.tasks.save = saving
    ops.log.entries.clear()
    return out


def logged(c) -> list[str]:
    """The operations in the log."""
    return [e["message"] for e in state(c).ops.log.entries if "by" in e]


def made(c, *names: str, **fields) -> list[dict]:
    return c.post("/api/tasks", json=[{"title": n, **fields} for n in names]).json()


def test_many_tasks_are_changed_with_one_write_and_one_entry(tmp_path):
    with app_client(tmp_path) as c:
        tasks = made(c, *"abcde")
        assert titles(c) == list("abcde") and all(t["list"] == "inbox" for t in tasks)
        writes = written(c)
        done = c.patch("/api/tasks", json=[{"id": t["id"], "status": "done"} for t in tasks])
        assert [t["status"] for t in done.json()] == ["done"] * 5
        assert all(t["history"][0]["text"] == "Marked done" for t in done.json())
        assert writes == ["inbox"] and logged(c) == ["Changed 5 tasks: Marked done"]
        # Changed alike or not, one entry; a change that changes nothing isn't counted.
        mixed = [{"id": tasks[0]["id"], "priority": "high"}, {"id": tasks[1]["id"], "tags": "x"}]
        c.patch("/api/tasks", json=[*mixed, {"id": tasks[2]["id"], "status": "done"}])
        assert writes == ["inbox", "inbox"] and logged(c)[-1:] == ["Changed 2 tasks"]


def test_moved_tasks_keep_their_order_and_subtasks(tmp_path):
    with app_client(tmp_path) as c:
        a, b, k = made(c, "a", "b", "c")
        sub = c.post("/api/tasks", json={"title": "a1", "parent": a["id"]}).json()
        work = c.post("/api/task-lists", json={"name": "Work"}).json()
        w = c.post("/api/tasks", json={"title": "w", "list": work["id"]}).json()
        writes = written(c)
        moves = [{"id": x["id"], "list": work["id"], "before": w["id"]} for x in (k, a)]
        moved = c.patch("/api/tasks", json=moves).json()
        assert [t["list"] for t in moved] == [work["id"]] * 2
        assert titles(c) == ["b"] and titles(c, work["id"]) == ["c", "a", "a1", "w"]
        assert c.get(f"/api/tasks/{sub['id']}").json()["parent"] == a["id"]
        assert (
            set(writes) == {"inbox", work["id"]}
            and len(writes) == 2
            and logged(c) == ["Changed 2 tasks: Moved to “Work”"]
        )
        # Made subtasks of the task above, in one go.
        under = [{"id": x["id"], "parent": w["id"]} for x in (k, a)]
        c.patch("/api/tasks", json=under)
        assert [c.get(f"/api/tasks/{x['id']}").json()["parent"] for x in (k, a)] == [w["id"]] * 2


def test_a_refused_change_refuses_them_all(tmp_path):
    with app_client(tmp_path) as c:
        a, b = made(c, "a", "b")
        writes = written(c)
        changes = [{"id": a["id"], "status": "done"}, {"id": "nope", "status": "done"}]
        assert c.patch("/api/tasks", json=changes).status_code == 404
        bad = [{"id": a["id"], "status": "done"}, {"id": b["id"], "due": "someday"}]
        assert c.patch("/api/tasks", json=bad).status_code == 400
        assert c.get(f"/api/tasks/{a['id']}").json()["status"] == "todo"
        assert writes == [] and logged(c) == []


def test_many_tasks_are_deleted_and_made_again_at_once(tmp_path):
    with app_client(tmp_path) as c:
        a, b, k = made(c, "a", "b", "c")
        sub = c.post("/api/tasks", json={"title": "a1", "parent": a["id"]}).json()
        order = titles(c)
        saved = [c.get(f"/api/tasks/{x['id']}").json() for x in (a, sub, b)]
        writes = written(c)
        # A subtask given after its parent went with it, and isn't refused.
        gone = c.request("DELETE", "/api/tasks", json=[a["id"], sub["id"], b["id"]]).json()
        assert gone["ids"] == [a["id"], sub["id"], b["id"]] and titles(c) == ["c"]
        assert writes == ["inbox"] and logged(c) == ["Deleted 2 tasks and 1 subtask"]
        # Undo's way back: in order, each before the task it was before.
        back = [{**saved[0], "before": k["id"]}, saved[1], {**saved[2], "before": k["id"]}]
        again = c.post("/api/tasks", json=back).json()
        assert [t["id"] for t in again] == [a["id"], sub["id"], b["id"]]
        assert titles(c) == order and again[0]["history"] == saved[0]["history"]
        assert writes == ["inbox", "inbox"] and logged(c)[-1:] == ["Created 3 tasks"]
        assert c.post("/api/tasks", json=[saved[2]]).status_code == 400  # its id is taken


def test_update_tasks_and_delete_tasks_nodes(tmp_path):
    from test_operations import one

    with app_client(tmp_path) as c:
        a, b, k = made(c, "a", "b", "c")
        ids = f"{a['id']}, {b['id']}"
        changed = one(
            c, "tasks.update_many", {"tasks": ids, "changes": {"status": "doing"}}, "ids", "json"
        )
        assert changed["outputs"]["r"] == [a["id"], b["id"]]
        statuses = [c.get(f"/api/tasks/{x['id']}").json()["status"] for x in (a, b, k)]
        assert statuses == ["doing", "doing", "todo"]
        t = c.get(f"/api/tasks/{a['id']}").json()
        assert t["history"][0]["by"]["kind"] == "run"
        # List Tasks' output names them as well as ids do.
        listed = [c.get(f"/api/tasks/{x['id']}").json() for x in (a, k)]
        gone = one(c, "tasks.delete_many", {"tasks": listed}, "ids", "json")
        assert gone["outputs"]["r"] == [a["id"], k["id"]] and titles(c) == ["b"]


def test_a_big_batch_goes_through_each_list_once(tmp_path, monkeypatch):
    """Changing, deleting or making thousands of tasks in a list of thousands looks each task up
    in the batch's own index, and works out the subtasks once, rather than going through the list
    for each task (QA-155): 10,000 tasks took 18 s to delete half of. Writing the list makes the
    text of only the tasks changed."""
    from jig import task_store
    from jig.tasks import TaskList

    calls = {"index": 0, "children": 0, "subtree": 0, "_task_text": 0}

    def counted(name, owner):
        real = getattr(owner, name)

        def call(*args, **kwargs):
            calls[name] += 1
            return real(*args, **kwargs)

        monkeypatch.setattr(owner, name, call)

    with app_client(tmp_path) as c:
        top = made(c, *(f"t{i}" for i in range(300)))
        subs = [{"title": f"s{i}", "parent": t["id"]} for i, t in enumerate(top[:100])]
        c.post("/api/tasks", json=subs)
        for name in ("index", "children", "subtree"):
            counted(name, TaskList)
        counted("_task_text", task_store)
        done = c.patch("/api/tasks", json=[{"id": t["id"], "status": "done"} for t in top])
        assert len(done.json()) == 300 and calls == counts(0, 300)
        gone = state(c).ops.delete_tasks([t["id"] for t in top[:200]])
        assert len(gone) == 300 and calls == counts(0, 300)
        c.post("/api/tasks", json=[{"title": f"n{i}"} for i in range(300)])
        assert calls == counts(0, 600) and len(titles(c)) == 400
        c.patch(f"/api/tasks/{top[250]['id']}", json={"title": "One"})
        assert calls == counts(0, 601)


def counts(walks: int, texts: int) -> dict[str, int]:
    return {"index": walks, "children": walks, "subtree": walks, "_task_text": texts}


def test_moving_thousands_of_tasks_at_once_stays_quick(tmp_path):
    """Each move went through its list several times, so moving thousands was quadratic: 2,000
    moves in a list of 10,000 took 14 s (QA-155). Moved to another list with their subtasks,
    before a task, and under another, in one batch."""
    with app_client(tmp_path) as c:
        ops = state(c).ops
        top = [t["id"] for t in ops.create_tasks([{"title": f"t{i}"} for i in range(3000)])]
        kids = [{"title": f"s{i}", "parent": t} for i, t in enumerate(top[:1000])]
        subs = [t["id"] for t in ops.create_tasks(kids)]
        work = ops.create_task_list({"name": "Work"})["id"]
        moves = [{"id": t, "list": work} for t in top[:1000]]
        moves += [{"id": t, "before": top[1000]} for t in top[2000:2999]]
        moves += [{"id": t, "parent": top[2999]} for t in top[1000:2000]]
        started = time.monotonic()
        assert len(ops.update_tasks(moves)) == 2999
        assert time.monotonic() - started < 10  # 0.7 s on the machine it was written on
        lists = ops.tasks.lists
        pairs = zip(top[:1000], subs, strict=True)
        assert [t.id for t in lists[work].tasks] == [x for pair in pairs for x in pair]
        assert [t.id for t in lists["inbox"].tasks] == [*top[2000:], *top[1000:2000]]
        assert {t.parent for t in lists["inbox"].tasks[1000:]} == {top[2999]}
        assert {t.parent for t in lists[work].tasks[1::2]} == set(top[:1000])
        stored = json.loads((ops.paths.tasks / f"{work}.json").read_text())
        assert [t["id"] for t in stored["tasks"]] == [t.id for t in lists[work].tasks]


def test_announcements_carry_what_a_view_follows_them_by(tmp_path, monkeypatch):
    """A change to tasks in place is announced with them, a delete with the ids gone, so the
    editor needn't read every list again; what changes a list's order isn't (H190)."""
    monkeypatch.setattr(task_ops, "PATCHED_MOST", 3)
    with app_client(tmp_path) as c:
        a, b, k = made(c, "a", "b", "c")
        sub = c.post("/api/tasks", json={"title": "a1", "parent": a["id"]}).json()
        work = c.post("/api/task-lists", json={"name": "Work"}).json()
        heard: list[dict] = []
        state(c).ops.listeners.add(heard.append)

        def said() -> dict[str, dict]:
            out = {e["list"]: e for e in heard if e["what"] == "tasks"}
            heard.clear()
            return out

        changes = [{"id": b["id"], "title": "B"}, {"id": k["id"], "status": "done"}]
        c.patch("/api/tasks", json=changes)
        inbox = said()["inbox"]
        assert inbox["order"] is False and inbox["ids"] == [b["id"], k["id"]]
        assert [t["title"] for t in inbox["tasks"]] == ["B", "c"]
        assert inbox["tasks"][1]["category"] == "done"
        assert (inbox["open"], inbox["count"]) == (3, 4)

        # Moved: both lists' order changed; the one it left says so, the other carries it with
        # its place.
        c.patch("/api/tasks", json=[{"id": b["id"], "list": work["id"]}])
        both = said()
        assert set(both) == {"inbox", work["id"]}
        assert all(e["order"] is True for e in both.values())
        assert both["inbox"]["removed"] == [b["id"]] and both["inbox"]["tasks"] == []
        assert [t["id"] for t in both[work["id"]]["tasks"]] == [b["id"]]
        assert both[work["id"]]["after"] == {b["id"]: None}
        assert (both[work["id"]]["count"], both["inbox"]["count"]) == (1, 3)
        # In place in one list, moved in another: each as it is.
        changes = [{"id": a["id"], "priority": "high"}, {"id": b["id"], "parent": None}]
        c.patch("/api/tasks", json=changes)
        each = said()
        assert each["inbox"]["order"] is False and each["inbox"]["tasks"][0]["id"] == a["id"]
        assert each[work["id"]]["order"] is True and each[work["id"]]["after"] == {b["id"]: None}
        # Moved with its subtask, before the first: both, in their places.
        c.patch("/api/tasks", json=[{"id": k["id"], "before": a["id"]}])
        c.patch("/api/tasks", json=[{"id": a["id"], "before": k["id"], "title": "A"}])
        moved = said()["inbox"]
        assert [t["id"] for t in moved["tasks"]] == [a["id"], sub["id"]]
        assert moved["after"] == {a["id"]: None, sub["id"]: a["id"]} and moved["removed"] == []
        assert moved["tasks"][0]["title"] == "A"
        # Made: the order changed, the task carried with its place, after the last.
        d = made(c, "d")[0]
        new = said()["inbox"]
        assert new["order"] is True and new["after"] == {d["id"]: k["id"]}
        # More than PATCHED_MOST changed in place: only that the order is the same, for the lists
        # to be read again; and more made or moved, only that it changed.
        c.patch("/api/tasks", json=[{"id": x["id"], "notes": "n"} for x in (a, k, sub, d)])
        many = said()["inbox"]
        assert many["order"] is False and "tasks" not in many and len(many["ids"]) == 4
        made(c, "e", "f", "g", "h")
        assert "after" not in said()["inbox"]

        # Deleted with its subtask: the ids gone and the counts.
        c.delete(f"/api/tasks/{a['id']}")
        gone = said()["inbox"]
        assert gone["action"] == "deleted" and gone["removed"] == [a["id"], sub["id"]]
        assert gone["order"] is True and (gone["count"], gone["open"]) == (6, 5)

        # A run's entry in a task's history: the task, with it.
        state(c).ops._task_history(k["id"], {"run": "r1", "text": "Ran", "at": 1})
        ran = said()["inbox"]
        assert ran["action"] == "ran" and ran["tasks"][0]["history"][0]["run"] == "r1"
