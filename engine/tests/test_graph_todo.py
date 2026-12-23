"""Microsoft To Do through Microsoft Graph (docs/communication/accounts.md#microsoft-graph): its
lists found as task lists, flagged email's only read; tasks read as VTODO by delta, with JIG's
status, priority and parent from its open extension while To Do's own fields agree; a change
sent as a PATCH of what changed, with the etag it was read at, and the extension written; a
conflict keeping To Do's copy; and at scale. `GraphServer` stands in for Microsoft."""

from __future__ import annotations

import json
import time

from test_caldav import passes
from test_graph import graph_server, signed_in  # noqa: F401
from test_graph_calendars import outlook_server, sent  # noqa: F401
from test_operations import client
from test_task_sync import lists, tasks_of

from jig import task_ical
from jig.accounts import graph_todo
from jig.calendar import ical
from jig.task_statuses import Statuses

EXT = "Microsoft.OutlookServices.OpenTypeExtension.ca.jig.task"
REPORT = {
    "title": "Quarterly report",
    "body": {"content": "<p>With the <b>numbers</b></p>", "contentType": "html"},
    "status": "inProgress",
    "importance": "high",
    "categories": ["work"],
    "dueDateTime": {"dateTime": "2026-11-10T05:00:00.0000000", "timeZone": "UTC"},
}


def read(t: dict) -> dict:
    """What JIG takes of a Graph task, in the default set of statuses."""
    todo = ical.parse(graph_todo.to_ical({"id": "x", **t})).walk("VTODO")[0]
    return task_ical.read(todo, Statuses(None))


def kept(**fields: str) -> list[dict]:
    return [{"id": EXT, "extensionName": graph_todo.EXTENSION, **fields}]


def setup(c) -> dict[str, dict]:
    signed_in(c, ["calendars"])
    passes(c)
    return lists(c)


def sync(c, list_id: str) -> dict:
    res = c.post(f"/api/task-lists/{list_id}/sync")
    assert res.status_code == 200, res.text
    return res.json()


def test_to_dos_tasks_as_vtodo_and_back(outlook):
    got = read(REPORT)
    assert got["title"] == "Quarterly report" and got["notes"] == "With the numbers"
    # Midnight in Toronto, given in UTC, is a day.
    assert got["due"] == "2026-11-10" and got["status"] == "doing"
    assert got["priority"] == "high" and got["tags"] == ["work"]
    # To Do's own states by category: deferred is planned, waiting is active, normal is none.
    assert read({"status": "deferred"})["status"] == "planned"
    assert read({"status": "waitingOnOthers"})["status"] == "doing"
    assert read({"importance": "normal"})["priority"] is None
    # JIG's extension is believed while To Do's own field agrees.
    ext = kept(status="on_hold", state="IN-PROCESS", priority="critical", parent="p1")
    got = read({**REPORT, "extensions": ext})
    assert got["status"] == "on_hold" and got["priority"] == "critical"
    assert got["parent_uid"] == "p1"
    got = read({**REPORT, "status": "notStarted", "importance": "low", "extensions": ext})
    assert got["status"] == "todo" and got["priority"] == "low"
    # Cancelled is done in To Do, and comes back cancelled.
    gone = {"status": "completed", "completedDateTime": {"dateTime": "2026-11-08T12:00:00"}}
    ext = kept(status="cancelled", state="CANCELLED")
    assert read({**gone, "extensions": ext})["status"] == "cancelled"
    assert read(gone)["status"] == "done" and read(gone)["completed"]

    # Back: every field, the due day in the user's zone by its Windows name.
    out = graph_todo.from_ical(graph_todo.to_ical({"id": "x", **REPORT}))
    assert out.fields["dueDateTime"] == {
        "dateTime": "2026-11-10T00:00:00",
        "timeZone": "Eastern Standard Time",
    }
    assert out.fields["status"] == "inProgress" and out.fields["importance"] == "high"
    assert out.fields["body"] == {"content": "With the numbers", "contentType": "text"}
    assert out.kept["uid"] == graph_todo.uid_of("x") and out.kept["state"] == "IN-PROCESS"


def test_to_do_lists_come_in_by_delta(tmp_path, outlook):
    outlook.collections["/me/todo/lists"].append(
        {"id": "l2", "displayName": "Flagged email", "wellknownListName": "flaggedEmails"}
    )
    outlook.todo["l2"], outlook.todo_log["l2"] = {}, []
    outlook.add_task(REPORT, id="r")
    outlook.add_task(
        {"title": "Collect numbers", "status": "completed", "extensions": kept(parent="")},
        id="n",
    )
    with client(tmp_path) as c:
        got = setup(c)
        assert {"Tasks", "Flagged email"} <= set(got)
        assert got["Tasks"]["read_only"] is False and got["Flagged email"]["read_only"] is True
        tasks = tasks_of(c, "Tasks")
        report = tasks["Quarterly report"]
        assert report["status"] == "doing" and report["due"] == "2026-11-10"
        assert report["id"] == graph_todo.uid_of("r") and tasks["Collect numbers"]["completed"]
        assert report["history"][0]["text"] == "Added on the server"

        # Changed, added and removed in To Do: the delta since its link brings them.
        lid = got["Tasks"]["id"]
        outlook.seen.clear()
        outlook.change_task("r", {"title": "Q4 report", "extensions": kept(parent="")})
        outlook.add_task({"title": "Call Ana"}, id="a")
        outlook.remove_task("n")
        counts = sync(c, lid)
        assert (counts["added"], counts["changed"], counts["removed"]) == (1, 1, 1)
        deltas = [r for r in outlook.seen if r.url.path.endswith("/delta")]
        assert "$deltatoken" in str(deltas[0].url)
        assert sorted(tasks_of(c, "Tasks")) == ["Call Ana", "Q4 report"]
        # A delta link Graph has forgotten: everything again, nothing changed.
        outlook.forget_delta = True
        assert sync(c, lid)["changed"] == 0


def test_a_change_in_jig_is_a_patch_and_the_extension_keeps_the_rest(tmp_path, outlook):
    outlook.add_task(REPORT, id="r")
    with client(tmp_path) as c:
        lid = setup(c)["Tasks"]["id"]
        rid = graph_todo.uid_of("r")
        read_at = outlook.todo["l1"]["r"]["@odata.etag"]
        outlook.seen.clear()
        c.patch(f"/api/tasks/{rid}", json={"status": "on_hold", "priority": "medium"})
        assert sync(c, lid)["sent"] == 1
        [patch, ext] = sent(outlook, "PATCH") + sent(outlook, "POST")
        # On Hold is still active: only the importance changed, and the HTML body stays.
        assert json.loads(patch.content) == {"importance": "normal"}
        assert patch.headers["if-match"] == read_at
        assert outlook.todo["l1"]["r"]["body"]["contentType"] == "html"
        assert json.loads(ext.content)["status"] == "on_hold"
        assert ext.url.path.endswith("/tasks/r/extensions")
        assert sync(c, lid)["changed"] == 0
        report = tasks_of(c, "Tasks")["Quarterly report"]
        assert report["status"] == "on_hold" and report["priority"] == "medium"
        assert not report["not_synced"]

        # Made in JIG under it: posted, its parent and UID in its extension.
        outlook.seen.clear()
        made = c.post("/api/tasks", json={"title": "Plan", "list": lid, "parent": rid}).json()
        c.patch(f"/api/tasks/{rid}", json={"status": "cancelled"})
        sync(c, lid)
        [post, ext] = [r for r in sent(outlook, "POST")]
        assert json.loads(post.content)["title"] == "Plan"
        assert json.loads(ext.content)["parent"] == rid
        assert json.loads(ext.content)["uid"] == made["id"]
        assert outlook.todo["l1"]["r"]["status"] == "completed"
        assert sync(c, lid)["changed"] == 0
        got = tasks_of(c, "Tasks")
        assert got["Plan"]["parent"] == rid and got["Quarterly report"]["status"] == "cancelled"

        # Deleted in JIG, with the etag it was read at.
        outlook.seen.clear()
        c.delete(f"/api/tasks/{made['id']}")
        sync(c, lid)
        [gone] = sent(outlook, "DELETE")
        assert gone.headers["if-match"] and list(outlook.todo["l1"]) == ["r"]


def test_both_changed_keeps_to_dos_copy(tmp_path, outlook):
    outlook.add_task(REPORT, id="r")
    with client(tmp_path) as c:
        lid = setup(c)["Tasks"]["id"]
        c.patch(f"/api/tasks/{graph_todo.uid_of('r')}", json={"title": "Mine"})
        outlook.change_task("r", {"title": "Theirs"})
        outlook.seen.clear()
        assert sync(c, lid)["conflicts"] == 1
        assert not sent(outlook, "PATCH")
        theirs = tasks_of(c, "Tasks")["Theirs"]
        assert not theirs["not_synced"]


def test_many_tasks_come_by_delta_then_batches(tmp_path, outlook):
    outlook.page = 500
    for i in range(2000):
        outlook.add_task({**REPORT, "title": f"Task {i}"}, id=f"t{i}")
    with client(tmp_path) as c:
        signed_in(c, ["calendars"])
        took = time.perf_counter()
        passes(c)
        took = time.perf_counter() - took
        listed = lists(c)["Tasks"]
        assert len(listed["tasks"]) == 2000
        # To Do's delta can't expand the extensions, so each task is read again, 20 to a request.
        assert len([r for r in outlook.seen if r.url.path == "/v1.0/$batch"]) == 100
        outlook.seen.clear()
        again = time.perf_counter()
        assert sync(c, listed["id"])["changed"] == 0
        again = time.perf_counter() - again
        print(f"2,000 tasks: first sync {took:.2f}s, again {again:.2f}s")
        assert took < 30 and again < 5
