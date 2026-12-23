"""Making, changing and deleting many tasks at once (docs/automation/tasks.md#operations-and-nodes):
one request, one write per list and one entry in the log."""

from __future__ import annotations

from helpers import state
from test_automations import app_client
from test_tasks import titles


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
    in the batch's own index, and works out the list's subtasks once, rather than going through
    the list for each task (QA-155): 10,000 tasks took 18 s to delete half of."""
    from jig.operations import task_batches
    from jig.tasks import TaskList

    calls = {"index": 0, "children": 0, "put": 0}

    def counted(name, cls):
        real = getattr(cls, name)

        def call(*args, **kwargs):
            calls[name] += 1
            return real(*args, **kwargs)

        monkeypatch.setattr(cls, name, call)

    with app_client(tmp_path) as c:
        top = made(c, *(f"t{i}" for i in range(300)))
        subs = [{"title": f"s{i}", "parent": t["id"]} for i, t in enumerate(top[:100])]
        c.post("/api/tasks", json=subs)
        counted("index", TaskList)
        counted("children", TaskList)
        counted("put", task_batches._Lists)
        done = c.patch("/api/tasks", json=[{"id": t["id"], "status": "done"} for t in top])
        assert len(done.json()) == 300 and calls == {"index": 0, "children": 0, "put": 1}
        gone = state(c).ops.delete_tasks([t["id"] for t in top[:200]])
        assert len(gone) == 300 and calls == {"index": 0, "children": 1, "put": 2}
        c.post("/api/tasks", json=[{"title": f"n{i}"} for i in range(300)])
        assert calls == {"index": 0, "children": 1, "put": 3} and len(titles(c)) == 400
