"""What Microsoft Graph refuses part-way (docs/communication/accounts.md#microsoft-graph): a new
item made but what follows its making refused is kept where it was made, still to send, so the
next sync sends the rest rather than making it twice; a series read without its occurrences
waits for the next sync; and one with an id but no etag is changed rather than made again.
`GraphServer` stands in for Microsoft."""

from __future__ import annotations

import asyncio
import base64

from test_caldav import events
from test_caldav import sync as sync_calendar
from test_calendar import event
from test_carddav import people
from test_carddav import sync as sync_book
from test_graph import graph_server  # noqa: F401
from test_graph_calendars import STANDUP, outlook_server, sent  # noqa: F401
from test_graph_calendars import found as calendars
from test_graph_contacts import DOT
from test_graph_contacts import found as books
from test_graph_todo import setup, sync
from test_operations import client
from test_task_sync import tasks_of

from jig.accounts import graph_calendars, graph_todo
from jig.accounts.dav import Auth
from jig.accounts.graph_tasks import GraphTasks, list_url

AUTH = Auth("u", token="graph-token")


def allowed(outlook) -> None:
    outlook.refuse = lambda r: False


def test_a_task_made_but_not_finished_isnt_made_twice(tmp_path, outlook):
    with client(tmp_path) as c:
        lid = setup(c)["Tasks"]["id"]
        made = c.post("/api/tasks", json={"title": "Buy milk", "list": lid}).json()
        c.patch(f"/api/tasks/{made['id']}", json={"status": "on_hold"})
        outlook.refuse = lambda r: r.method == "POST" and r.url.path.endswith("/extensions")
        res = c.post(f"/api/task-lists/{lid}/sync")
        assert res.status_code != 200 and "keep JIG's status" in res.text
        [id] = list(outlook.todo["l1"])
        assert tasks_of(c, "Tasks")["Buy milk"]["not_synced"]
        # Asked again, the extension goes on the task made, and no other is made.
        allowed(outlook)
        assert sync(c, lid)["sent"] == 1
        assert list(outlook.todo["l1"]) == [id]
        ext = graph_todo.extension_of(outlook.todo["l1"][id]) or {}
        assert ext["uid"] == made["id"] and ext["status"] == "on_hold"
        assert sync(c, lid)["changed"] == 0
        [milk] = tasks_of(c, "Tasks").values()
        assert milk["status"] == "on_hold" and not milk["not_synced"]


def test_an_event_and_a_contact_made_but_not_finished_arent_made_twice(tmp_path, outlook):
    with client(tmp_path) as c:
        mine = calendars(c)["Calendar"]
        event(c, calendar=mine["id"], title="Review", start="2026-11-11T14:00")
        outlook.refuse = lambda r: r.url.params.get("$select") == "changeKey"
        assert c.post(f"/api/calendars/{mine['id']}/sync").status_code != 200
        allowed(outlook)
        assert sync_calendar(c, mine["id"])["conflicts"] == 0
        assert len(outlook.events["cal0"]) == 1 and len(sent(outlook, "POST")) == 1
        [review] = events(c, mine["id"])
        assert not review["not_synced"]

        main = books(c)["Contacts"]
        photo = f"data:image/png;base64,{base64.b64encode(DOT).decode()}"
        made = {"name": "Dee", "address_book": main["id"], "photo": photo}
        c.post("/api/contacts", json=made)
        outlook.refuse = lambda r: r.method == "PUT" and r.url.path.endswith("/photo/$value")
        assert c.post(f"/api/address-books/{main['id']}/sync").status_code != 200
        [id] = list(outlook.contacts[""])
        allowed(outlook)
        assert sync_book(c, main["id"])["sent"] == 1
        assert list(outlook.contacts[""]) == [id] and outlook.photos[id] == (DOT, "image/png")
        assert not [x for x in people(c, main["id"]).values() if x["not_synced"]]


def test_a_series_read_without_its_occurrences_waits(outlook):
    series = outlook.add("cal0", STANDUP, "standup")
    series["cancelledOccurrences"] = ["OID.standup.2026-11-11"]
    outlook.refuse = lambda r: "exceptionOccurrences" in str(r.url)
    adapter = graph_calendars.GraphCalendars(AUTH)
    url = graph_calendars.calendar_url("cal0")
    assert asyncio.run(adapter.fetch(url, ["standup"])) == {}
    allowed(outlook)
    assert "EXDATE" in asyncio.run(adapter.fetch(url, ["standup"]))["standup"][1]


def test_one_with_an_id_but_no_etag_is_changed(outlook):
    outlook.add_task({"title": "Buy milk"}, id="m")
    ics = (
        "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\nBEGIN:VTODO\r\nUID:abc\r\n"
        "SUMMARY:Buy oat milk\r\nEND:VTODO\r\nEND:VCALENDAR\r\n"
    )
    href, etag = asyncio.run(GraphTasks(AUTH).put(list_url("l1"), "m", ics, None))
    assert href == "m" and etag == outlook.todo["l1"]["m"]["@odata.etag"]
    assert list(outlook.todo["l1"]) == ["m"] and outlook.todo["l1"]["m"]["title"] == "Buy oat milk"
    # Its extension is put, and no task posted.
    assert [r.url.path for r in sent(outlook, "POST")] == [
        "/v1.0/me/todo/lists/l1/tasks/m/extensions"
    ]
