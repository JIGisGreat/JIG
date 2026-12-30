"""Task lists synced over CalDAV (docs/communication/calendar.md#tasks-over-caldav): an account's
calendars of tasks found as task lists, their VTODOs read and written by category, changes sent
with their ETags, the server's copy kept in a conflict, and lists left out. `test_caldav`'s server
stands in, with a calendar of both events and tasks besides."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx2 as httpx
import pytest
from helpers import state
from test_caldav import CalDav, about, answer, connected, passes, setup

from jig.accounts import http
from jig.operations.caldav import CalDavOps


def todo(uid: str, title: str, *lines: str) -> str:
    body = "".join(f"{x}\r\n" for x in lines)
    return (
        "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Other//EN\r\nBEGIN:VTODO\r\n"
        f"UID:{uid}\r\nDTSTAMP:20261101T000000Z\r\nSUMMARY:{title}\r\n{body}"
        "X-OTHER-APP:kept\r\nEND:VTODO\r\nEND:VCALENDAR\r\n"
    )


class Both(CalDav):
    """`test_caldav`'s server, with a calendar of events and tasks (`/cal/home/`) and one of
    tasks only read (`/cal/shared/`)."""

    def __init__(self) -> None:
        super().__init__()
        self.cals |= {"/cal/home/": {}, "/cal/shared/": {}}

    def propfind(self, path: str, body: str) -> httpx.Response:
        if path == "/cal/" and "calendar-home-set" not in body:
            both = about("/cal/home/", "Home", "", True, "VEVENT").replace(
                '<c:comp name="VEVENT"/>', '<c:comp name="VEVENT"/><c:comp name="VTODO"/>'
            )
            return answer(
                about("/cal/work/", "Work", "#33B679FF", True, "VEVENT")
                + about("/cal/tasks/", "Tasks", "", True, "VTODO")
                + about("/cal/shared/", "Shared", "", False, "VTODO")
                + both
            )
        return super().propfind(path, body)

    def __call__(self, r: httpx.Request) -> httpx.Response:
        if r.method in ("PUT", "DELETE") and r.url.path.startswith("/cal/shared/"):
            self.seen.append(r)
            return httpx.Response(403)
        return super().__call__(r)


@pytest.fixture(name="server")
def both_server(monkeypatch):
    found = Both()
    monkeypatch.setattr(http, "TRANSPORT", httpx.MockTransport(found))

    async def held(self) -> None:
        await asyncio.Event().wait()

    monkeypatch.setattr(CalDavOps, "sync_account_calendars", held)
    return found


def lists(c) -> dict[str, dict[str, Any]]:
    return {x["name"]: x for x in c.get("/api/tasks").json()["lists"]}


def tasks_of(c, name: str) -> dict[str, dict[str, Any]]:
    return {t["title"]: t for t in lists(c)[name]["tasks"]}


def sent(server: CalDav, method: str) -> list[httpx.Request]:
    return [r for r in server.seen if r.method == method]


def test_an_accounts_calendars_of_tasks_are_found_and_read_as_task_lists(tmp_path, server):
    server.put(
        "/cal/tasks/report.ics",
        todo(
            "report",
            "Quarterly report",
            "STATUS:IN-PROCESS",
            "PRIORITY:1",
            "DUE;TZID=Europe/London:20261110T170000",
            "CATEGORIES:work,numbers",
            "DESCRIPTION:With the **numbers**",
        ),
    )
    server.put(
        "/cal/tasks/numbers.ics",
        todo("Numbers 1@other.app", "Collect numbers", "RELATED-TO:report", "STATUS:COMPLETED"),
    )
    server.put("/cal/tasks/old.ics", todo("old", "Old one", "STATUS:CANCELLED", "PRIORITY:7"))
    with connected(tmp_path) as c:
        setup(c)
        # One of tasks only is a list; one of events and tasks waits, offered, in left_out.
        found = lists(c)
        assert {"Tasks", "Shared"} <= set(found) and "Home" not in found
        listed = found["Tasks"]
        assert listed["account_name"] == "Work" and listed["url"].endswith("/cal/tasks/")
        assert listed["read_only"] is False and found["Shared"]["read_only"] is True
        [a] = c.get("/api/accounts").json()["accounts"]
        assert [x["name"] for x in a["left_out"] if x.get("what") == "tasks"] == ["Home"]

        got = tasks_of(c, "Tasks")
        report, numbers = got["Quarterly report"], got["Collect numbers"]
        assert report["id"] == "report" and report["status"] == "doing"
        assert report["priority"] == "critical" and report["tags"] == ["work", "numbers"]
        assert report["due"] == "2026-11-10T12:00" and report["notes"] == "With the **numbers**"
        assert report["history"][0]["text"] == "Added on the server"
        assert "remote" not in report and report["not_synced"] is False
        # A UID that won't do as an id gets one of its own; its parent found by UID.
        assert numbers["id"] != "Numbers 1@other.app" and numbers["parent"] == "report"
        assert numbers["status"] == "done" and numbers["completed"]
        assert got["Old one"]["status"] == "cancelled" and got["Old one"]["priority"] == "low"

        # Changed on the server: what changed is in its history, JIG's own fields kept.
        c.patch("/api/tasks/report", json={"assignee": None})
        server.put(
            "/cal/tasks/report.ics",
            todo("report", "Quarterly report", "STATUS:IN-PROCESS", "X-JIG-STATUS:on_hold"),
        )
        server.put("/cal/tasks/old.ics", None)
        server.seen.clear()
        res = c.post(f"/api/task-lists/{listed['id']}/sync")
        assert res.json() | {"list": ""} == {
            "list": "",
            "sent": 0,
            "added": 0,
            "changed": 1,
            "removed": 1,
            "conflicts": 0,
        }
        report = tasks_of(c, "Tasks")["Quarterly report"]
        # The status's own id comes back while it's still in the category STATUS says.
        assert report["status"] == "on_hold" and report["assignee"] is None
        assert report["history"][0]["text"].endswith("on the server")
        assert "Old one" not in tasks_of(c, "Tasks")


def test_changes_to_tasks_are_sent_with_their_etags(tmp_path, server):
    server.put("/cal/tasks/report.ics", todo("report", "Report", "VALARM-LIKE:kept"))
    with connected(tmp_path) as c:
        setup(c)
        lid = lists(c)["Tasks"]["id"]
        server.seen.clear()
        made = c.post("/api/tasks", json={"title": "Plan", "list": lid, "parent": "report"})
        assert made.json()["not_synced"] is True
        heard: list[dict[str, Any]] = []
        state(c).ops.listeners.add(heard.append)
        c.patch("/api/tasks/report", json={"status": "done", "priority": "high"})
        # Announced with the task marked to send and the list's count of those (H190).
        said = next(e for e in heard if e["what"] == "tasks")
        assert said["tasks"][0]["not_synced"] is True and said["unsent"] == 2
        passes(c)
        puts = {r.url.path: r for r in sent(server, "PUT")}
        new = puts[f"/cal/tasks/{made.json()['id']}.ics"]
        assert new.headers["if-none-match"] == "*"
        text = new.content.decode()
        assert "SUMMARY:Plan" in text and "STATUS:NEEDS-ACTION" in text
        assert "X-JIG-STATUS:todo" in text and "RELATED-TO:report" in text
        changed = puts["/cal/tasks/report.ics"]
        assert changed.headers["if-match"] == '"1"'
        text = changed.content.decode()
        assert "STATUS:COMPLETED" in text and "PRIORITY:3" in text and "COMPLETED:" in text
        assert "X-OTHER-APP:kept" in text and "VALARM-LIKE:kept" in text
        assert not any(t["not_synced"] for t in tasks_of(c, "Tasks").values())
        assert lists(c)["Tasks"]["unsent"] == 0

        # Fields iCalendar has no place for stay in JIG and send nothing.
        server.seen.clear()
        c.patch(
            "/api/tasks/report",
            json={"assignee": None, "links": [{"kind": "url", "target": "https://x.test"}]},
        )
        passes(c)
        assert not sent(server, "PUT")

        # Deleted, and moved to another list: deleted on the server, with its ETag.
        etag = server.cals["/cal/tasks/"]["/cal/tasks/report.ics"][0]
        c.patch(f"/api/tasks/{made.json()['id']}", json={"list": "inbox"})
        c.delete("/api/tasks/report")
        passes(c)
        dels = {r.url.path: r for r in sent(server, "DELETE")}
        assert dels["/cal/tasks/report.ics"].headers["if-match"] == etag
        assert f"/cal/tasks/{made.json()['id']}.ics" in dels
        assert server.cals["/cal/tasks/"] == {}
        inbox = {t["title"]: t for t in lists(c)["Inbox"]["tasks"]}
        assert inbox["Plan"]["not_synced"] is False


def test_a_conflict_keeps_the_servers_copy_and_says_what_wasnt_sent(tmp_path, server):
    server.put("/cal/tasks/report.ics", todo("report", "Report"))
    with connected(tmp_path) as c:
        setup(c)
        lid = lists(c)["Tasks"]["id"]
        c.patch("/api/tasks/report", json={"title": "Report for Q4"})
        server.put("/cal/tasks/report.ics", todo("report", "Report (theirs)"))
        got = c.post(f"/api/task-lists/{lid}/sync").json()
        assert got["conflicts"] == 1 and got["sent"] == 0
        report = tasks_of(c, "Tasks")["Report (theirs)"]
        texts = [h["text"] for h in report["history"]]
        assert any(x.startswith("Not sent (Changed the title)") for x in texts)
        assert report["not_synced"] is False
        warned = [x for x in state(c).log.entries if "server's copy" in x["message"]]
        assert warned and warned[-1]["notify"] is True


def test_a_change_waits_while_the_server_is_away_and_undo_puts_a_task_back(tmp_path, server):
    server.put("/cal/tasks/report.ics", todo("report", "Report"))
    with connected(tmp_path) as c:
        setup(c)
        lid = lists(c)["Tasks"]["id"]
        server.down = True
        c.patch("/api/tasks/report", json={"title": "Report v2"})
        passes(c)
        listed = lists(c)["Tasks"]
        assert listed["error"] and listed["unsent"] == 1
        assert tasks_of(c, "Tasks")["Report v2"]["not_synced"] is True

        # Deleted, then put back by undo before the deletion went: kept there after all.
        gone = tasks_of(c, "Tasks")["Report v2"]
        c.delete("/api/tasks/report")
        assert lists(c)["Tasks"]["unsent"] == 1
        c.post("/api/tasks", json={**gone, "list": lid})
        server.down = False
        server.seen.clear()
        passes(c)
        assert not sent(server, "DELETE")
        [put] = sent(server, "PUT")
        assert put.headers["if-match"] == '"1"' and "SUMMARY:Report v2" in put.content.decode()
        assert lists(c)["Tasks"]["error"] is None


def test_a_list_is_removed_only_once_its_changes_are_sent_or_discarded(tmp_path, server):
    server.put("/cal/tasks/report.ics", todo("report", "Report"))
    with connected(tmp_path) as c:
        setup(c)
        lid = lists(c)["Tasks"]["id"]
        server.down = True
        c.patch("/api/tasks/report", json={"title": "Report v2"})
        refused = c.delete(f"/api/task-lists/{lid}")
        assert refused.status_code == 409 and refused.json()["detail"]["unsent"] == 1
        assert "Tasks" in lists(c)
        server.down = False
        # Sent first, then removed: the server has the change.
        assert c.delete(f"/api/task-lists/{lid}").status_code == 200
        assert "SUMMARY:Report v2" in server.cals["/cal/tasks/"]["/cal/tasks/report.ics"][1]


def test_a_list_only_read_takes_jigs_own_fields_but_no_changes(tmp_path, server):
    server.put("/cal/shared/chores.ics", todo("chores", "Chores"))
    with connected(tmp_path) as c:
        setup(c)
        lid = lists(c)["Shared"]["id"]
        refused = c.patch("/api/tasks/chores", json={"title": "Mine now"})
        assert refused.status_code == 400 and "only be read" in refused.text
        assert c.post("/api/tasks", json={"title": "New", "list": lid}).status_code == 400
        assert c.patch("/api/tasks/chores", json={"assignee": None}).status_code == 200


def test_a_list_left_out_stays_out_and_goes_with_its_account(tmp_path, server):
    with connected(tmp_path) as c:
        setup(c)
        listed = lists(c)["Tasks"]
        assert c.delete(f"/api/task-lists/{listed['id']}").status_code == 200
        [a] = c.get("/api/accounts").json()["accounts"]
        out = {x["name"] for x in a["left_out"] if x.get("what") == "tasks"}
        assert out == {"Home", "Tasks"}
        state(c).ops.syncing.found.clear()  # looked for again, as Test Account does
        passes(c)
        assert "Tasks" not in lists(c)
        # A calendar of events and tasks switched on: its tasks' list made, and synced.
        server.put("/cal/home/milk.ics", todo("milk", "Milk"))
        home = next(x for x in a["left_out"] if x["name"] == "Home")
        made = c.post(
            "/api/task-lists", json={"name": "Home", "account": a["id"], "url": home["url"]}
        )
        assert made.status_code == 200, made.text
        passes(c)
        assert set(tasks_of(c, "Home")) == {"Milk"}
        # Its events are the calendar's; the calendar is still there.
        cals = {x["name"] for x in c.get("/api/calendars").json()["calendars"]}
        assert "Home" in cals
        [a] = c.get("/api/accounts").json()["accounts"]
        assert [x["name"] for x in a["left_out"] if x.get("what") == "tasks"] == ["Tasks"]

        c.delete(f"/api/accounts/{a['id']}")
        passes(c)
        assert set(lists(c)) == {"Inbox"}


def test_a_synced_list_goes_into_a_package_as_a_list_of_its_own(tmp_path, server):
    server.put("/cal/tasks/report.ics", todo("report", "Report"))
    with connected(tmp_path) as c:
        setup(c)
        lid = lists(c)["Tasks"]["id"]
        doc, _ = state(c).ops._package_doc("tasks", lid)  # noqa: SLF001
        assert "sync" not in doc and all("remote" not in t for t in doc["tasks"])


def test_a_status_comes_back_as_it_went_unless_another_app_changed_its_category():
    from jig import task_ical
    from jig.calendar import ical
    from jig.task_statuses import Statuses

    own = Statuses(None)

    def status(*lines: str) -> str:
        found = task_ical.todo_of(ical.parse(todo("x", "X", *lines)))
        assert found is not None
        return task_ical.status_in(found, own)

    assert status("STATUS:NEEDS-ACTION", "X-JIG-STATUS:planned") == "planned"
    assert status("STATUS:IN-PROCESS", "X-JIG-STATUS:for_review") == "for_review"
    # Marked done in another app: its category's first, whatever JIG's said.
    assert status("STATUS:COMPLETED", "X-JIG-STATUS:for_review") == "done"
    assert status("COMPLETED:20261101T000000Z") == "done"
    assert status() == "todo"
