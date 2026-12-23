"""Each list's statuses (docs/automation/tasks.md#statuses-per-list): the default set, a list's
own, categories in filters, moves and `completed`, a status named by id, name or category, and
the tasks of a status that goes moved first."""

from __future__ import annotations

import json

import pytest
from helpers import state
from test_automations import app_client
from test_operations import one

from jig.task_statuses import DEFAULT, Status, Statuses, checked
from jig.tasks import Task, TaskList

SHIP = [
    {"id": "idea", "name": "Idea", "category": "planned"},
    {"id": "ready", "name": "Ready", "category": "open"},
    {"id": "building", "name": "Building", "category": "active", "colour": "warning"},
    {"id": "shipped", "name": "Shipped", "category": "done", "icon": "lucide:rocket"},
    {"id": "dropped", "name": "Dropped", "category": "cancelled"},
]


def own_list(c, name: str = "Ship", statuses=SHIP) -> dict:
    lst = c.post("/api/task-lists", json={"name": name}).json()
    return c.patch(f"/api/task-lists/{lst['id']}", json={"statuses": statuses}).json()


def test_the_default_set_is_the_eight_with_every_category():
    assert [s.id for s in DEFAULT] == [
        "planned",
        "todo",
        "doing",
        "for_review",
        "approved",
        "done",
        "on_hold",
        "cancelled",
    ]
    assert checked(DEFAULT) and Statuses(None).items == DEFAULT
    active = [s.name for s in DEFAULT if s.category == "active"]
    assert active == ["Doing", "For Review", "Approved", "On Hold"]


def test_a_set_keeps_every_category_once_named_and_category_words_in_their_own():
    made = [Status.model_validate(s) for s in SHIP]
    assert checked(made) == made
    for bad, why in (
        (made[:-1], "cancelled has none"),
        ([*made, Status(id="idea", name="Other", category="planned")], "the id 'idea'"),
        ([*made, Status(id="x", name="ready", category="open")], "named “ready”"),
        ([*made, Status(id="y", name="Done", category="active")], "the done category"),
    ):
        with pytest.raises(ValueError, match=why):
            checked(bad)
    with pytest.raises(ValueError):
        Status(id="z", name="Z", category="open", colour="red")


def test_a_status_is_named_by_id_name_or_category_and_carried_by_id_name_or_category():
    own = Statuses([Status.model_validate(s) for s in SHIP])
    found = [own.find(r) for r in ("building", "BUILDING", "active", "done", "nope")]
    assert [s.id if s else None for s in found] == [
        "building",
        "building",
        "building",
        "shipped",
        None,
    ]
    default = Statuses(None)
    assert own.carry(default.get("done")).id == "shipped"  # by category
    assert own.carry(Status(id="x", name="ready", category="active")).id == "ready"  # by name
    assert default.carry(own.get("building")).id == "doing"
    assert [own.matches("building", w) for w in ("open", "active", "Building", "done")] == [
        True,
        True,
        True,
        False,
    ]
    assert own.matches("shipped", "any") and not own.matches("shipped", "open")


def test_a_task_with_a_status_its_list_lacks_takes_the_one_named_or_the_first_open():
    statuses = [Status.model_validate(s) for s in SHIP]
    lst = TaskList(
        statuses=statuses, tasks=[Task(id="a", status="done"), Task(id="b", status="todo")]
    )
    assert [t.status for t in lst.tasks] == ["shipped", "ready"]


def test_lists_give_their_statuses_and_tasks_their_names_and_categories(tmp_path):
    with app_client(tmp_path) as c:
        body = c.get("/api/tasks").json()
        inbox = body["lists"][0]
        assert inbox["own_statuses"] is False and len(inbox["statuses"]) == 8
        assert body["default_statuses"] == inbox["statuses"]
        assert inbox["statuses"][3] == {
            "id": "for_review",
            "name": "For Review",
            "icon": "lucide:circle-ellipsis",
            "colour": "warning",
            "category": "active",
        }
        lst = own_list(c)
        assert lst["own_statuses"] and [s["id"] for s in lst["statuses"]] == [s["id"] for s in SHIP]
        stored = json.loads((tmp_path / "data" / "tasks" / f"{lst['id']}.json").read_text())
        assert stored["statuses"][2] == SHIP[2]
        t = c.post("/api/tasks", json={"title": "Engine", "list": "Ship"}).json()
        assert (t["status"], t["status_name"], t["category"]) == ("ready", "Ready", "open")
        t = c.post("/api/tasks", json={"title": "Done", "list": "Ship", "status": "done"}).json()
        assert t["status"] == "shipped" and t["completed"]
        bad = c.post("/api/tasks", json={"title": "?", "list": "Ship", "status": "todo"})
        assert bad.status_code == 400 and "has no status 'todo'" in bad.json()["detail"]


def test_completed_follows_the_done_category(tmp_path):
    with app_client(tmp_path) as c:
        own_list(c, statuses=[*SHIP, {"name": "Archived", "category": "done"}])
        t = c.post("/api/tasks", json={"title": "A", "list": "Ship"}).json()
        shipped = c.patch(f"/api/tasks/{t['id']}", json={"status": "Shipped"}).json()
        assert shipped["completed"] and shipped["history"][0]["text"] == "Set to “Shipped”"
        archived = c.patch(f"/api/tasks/{t['id']}", json={"status": "archived"}).json()
        assert archived["completed"] == shipped["completed"]  # done to done
        # Complete Task leaves a done status as it is.
        assert state(c).ops.complete_task(t["id"])["status"] == "archived"
        back = c.patch(f"/api/tasks/{t['id']}", json={"status": "open"}).json()
        assert back["completed"] is None and back["history"][0]["text"] == "Reopened"


def test_a_task_moved_to_another_list_keeps_its_status_by_id_name_or_category(tmp_path):
    with app_client(tmp_path) as c:
        released = {"id": "released", "name": "Approved", "category": "done"}
        doing = {"id": "doing", "name": "Doing", "category": "active"}
        ship = own_list(c, statuses=[*SHIP, doing, released])
        t = c.post("/api/tasks", json={"title": "T", "status": "for_review"}).json()
        sub = c.post("/api/tasks", json={"title": "S", "parent": t["id"], "status": "done"}).json()
        sub2 = c.post("/api/tasks", json={"title": "S2", "parent": t["id"], "status": "approved"})
        moved = c.patch(f"/api/tasks/{t['id']}", json={"list": ship["id"]}).json()
        assert moved["status"] == "building"  # For Review: its category's first
        kid = c.get(f"/api/tasks/{sub['id']}").json()
        assert kid["status"] == "shipped" and kid["completed"] == sub["completed"]
        # A subtask carried by name into the done category is finished, and its history says.
        kid = c.get(f"/api/tasks/{sub2.json()['id']}").json()
        assert kid["status"] == "released" and kid["completed"]
        assert kid["history"][0]["text"] == "Set to approved"
        c.patch(f"/api/tasks/{t['id']}", json={"status": "doing"})
        back = c.patch(f"/api/tasks/{t['id']}", json={"list": "inbox"}).json()
        assert back["status"] == "doing"  # the same id
        named = c.patch(f"/api/tasks/{t['id']}", json={"list": "Ship", "status": "idea"}).json()
        assert named["status"] == "idea"  # a status named with the move is the new list's


def test_filters_take_open_any_a_category_or_a_status(tmp_path):
    with app_client(tmp_path) as c:
        own_list(c)
        for title, where, status in (
            ("A", "inbox", "doing"),
            ("B", "inbox", "on_hold"),
            ("C", "Ship", "building"),
            ("D", "Ship", "shipped"),
            ("E", "inbox", "cancelled"),
        ):
            c.post("/api/tasks", json={"title": title, "list": where, "status": status})
        ops = state(c).ops

        def pick(status):
            return [t["title"] for t in ops.find_tasks({"status": status})]

        assert pick("open") == ["A", "B", "C"] and pick("any") == list("ABECD")
        assert pick("active") == ["A", "B", "C"] and pick("done") == ["D"]
        assert pick("On Hold") == ["B"] and pick(["building", "cancelled"]) == ["E", "C"]


def test_statuses_that_go_move_their_tasks_first(tmp_path):
    with app_client(tmp_path) as c:
        lst = own_list(c)
        made = {
            s: c.post("/api/tasks", json={"title": s, "list": "Ship", "status": s}).json()
            for s in ("idea", "building", "shipped")
        }
        kept = [{**s, "name": "Live"} if s["id"] == "shipped" else s for s in SHIP]
        kept = [s for s in kept if s["id"] not in ("idea", "building")]
        kept.insert(0, {"name": "Someday", "category": "planned"})
        kept.insert(2, {"name": "Testing", "category": "active"})
        changed = c.patch(
            f"/api/task-lists/{lst['id']}",
            json={"statuses": kept, "moves": {"idea": "ready"}},
        ).json()
        assert [s["id"] for s in changed["statuses"]] == [
            "someday",
            "ready",
            "testing",
            "shipped",
            "dropped",
        ]
        tasks = {t["title"]: t for t in changed["tasks"]}
        assert tasks["idea"]["status"] == "ready"  # where it was told to go
        assert tasks["building"]["status"] == "testing"  # its category's first
        assert tasks["building"]["history"][0]["text"] == "Set to “Testing”"
        assert tasks["shipped"]["status_name"] == "Live"  # renamed, kept by id
        assert tasks["shipped"]["completed"] == made["shipped"]["completed"]
        log = state(c).ops.log.entries[-1]["message"]
        assert log == "Changed the task list “Ship”, and moved 2 tasks to other statuses"
        missing = c.patch(f"/api/task-lists/{lst['id']}", json={"statuses": kept[1:]})
        assert missing.status_code == 400 and "planned has none" in missing.json()["detail"]
        nowhere = c.patch(
            f"/api/task-lists/{lst['id']}", json={"statuses": kept, "moves": {"x": "nope"}}
        )
        assert nowhere.status_code == 400
        default = c.patch(f"/api/task-lists/{lst['id']}", json={"statuses": None}).json()
        assert default["own_statuses"] is False
        assert {t["status"] for t in default["tasks"]} == {"todo", "doing", "done"}


def test_a_move_to_a_status_added_without_an_id_means_it_by_name(tmp_path):
    # The editor names a status it added by its name, which can be another's id.
    with app_client(tmp_path) as c:
        lst = own_list(c)
        c.post("/api/tasks", json={"title": "Wiring", "list": "Ship", "status": "building"})
        kept = [{**s, "name": "Queued"} if s["id"] == "ready" else s for s in SHIP]
        kept = [
            {"name": "ready", "category": "active"} if s["id"] == "building" else s for s in kept
        ]
        changed = c.patch(
            f"/api/task-lists/{lst['id']}", json={"statuses": kept, "moves": {"building": "ready"}}
        ).json()
        (task,) = changed["tasks"]
        assert task["status"] == "ready_2" and task["status_name"] == "ready"


def test_undoing_edit_statuses_moves_each_task_back_in_one_change(tmp_path):
    with app_client(tmp_path) as c:
        lst = own_list(c)
        ids = {
            s: c.post("/api/tasks", json={"title": s, "list": "Ship", "status": s}).json()["id"]
            for s in ("idea", "building", "ready")
        }
        kept = [s for s in SHIP if s["id"] not in ("idea", "building")]
        kept[:0] = [
            {"name": "Someday", "category": "planned"},
            {"name": "Doing", "category": "active"},
        ]
        moves = {"idea": "ready", "building": "ready"}
        url = f"/api/task-lists/{lst['id']}"
        after = c.patch(url, json={"statuses": kept, "moves": moves}).json()
        assert {t["status"] for t in after["tasks"]} == {"ready"}
        entries = len(state(c).ops.log.entries)
        # Undo: the set as it was, and each task's own status, though "ready" is in both.
        back = {ids["idea"]: "idea", ids["building"]: "building", ids["ready"]: "ready"}
        undone = c.patch(url, json={"statuses": SHIP, "task_moves": back}).json()
        tasks = {t["id"]: t for t in undone["tasks"]}
        assert {i: t["status"] for i, t in tasks.items()} == back
        assert [len(tasks[ids[s]]["history"]) for s in ("idea", "building", "ready")] == [3, 3, 1]
        assert len(state(c).ops.log.entries) == entries + 1
        wrong = c.patch(url, json={"statuses": SHIP, "task_moves": {ids["idea"]: "nope"}})
        assert wrong.status_code == 400


def test_a_task_brought_back_after_its_status_went_is_carried(tmp_path):
    with app_client(tmp_path) as c:
        lst = own_list(c)
        made = c.post("/api/tasks", json={"title": "Wiring", "list": "Ship", "status": "building"})
        doc = {k: v for k, v in made.json().items() if k not in ("target", "list")}
        assert c.request("DELETE", "/api/tasks", json=[doc["id"]]).status_code == 200
        kept = [s for s in SHIP if s["id"] != "building"] + [
            {"name": "Testing", "category": "active"}
        ]
        c.patch(f"/api/task-lists/{lst['id']}", json={"statuses": kept})
        (back,) = c.post("/api/tasks", json=[{**doc, "list": lst["id"]}]).json()
        assert back["id"] == doc["id"] and back["status"] == "testing"  # its category's first
        # Without one, a new task still names a status its list has.
        missing = c.post("/api/tasks", json={"title": "New", "list": "Ship", "status": "building"})
        assert missing.status_code == 400


def test_nodes_name_statuses_and_suggest_each_lists(tmp_path):
    with app_client(tmp_path) as c:
        own_list(c)
        values = {"title": "N", "list": "Ship", "status": "Building"}
        made = one(c, "tasks.create", values, "task", "json")
        assert made["outputs"]["r"]["status"] == "building"
        listed = one(c, "tasks.list", {"status": "active"}, "tasks", "json")["outputs"]["r"]
        assert [(t["title"], t["category"]) for t in listed] == [("N", "active")]
        lists = one(c, "tasks.list_lists", {}, "lists", "json")["outputs"]["r"]
        assert [s["name"] for s in lists[1]["statuses"]][:2] == ["Idea", "Ready"]
        values = [x["value"] for x in c.get("/api/suggest/task_statuses").json()["items"]]
        assert values[:2] == ["planned", "todo"] and "building" in values
        assert {"open", "active"} <= set(values) and values.count("done") == 1
        filters = c.get("/api/suggest/task_status_filters").json()["items"]
        assert [x["value"] for x in filters[:2]] == ["open", "any"]
        # The engine's words come with their messages, for the editor to translate.
        assert filters[0]["label_said"] == {"id": "Open", "values": {}}
        assert filters[0]["detail_said"] == {"id": "Not done or cancelled", "values": {}}
        building = next(x for x in filters if x["value"] == "building")
        assert building["label"] == "Building" and "label_said" not in building
        assert building["detail_said"]["id"] == "Active" and building["group"] == "Statuses"
        assert building["group_said"] == {"id": "Statuses", "values": {}}
