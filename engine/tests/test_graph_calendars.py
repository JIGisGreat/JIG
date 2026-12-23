"""Outlook's calendars through Microsoft Graph (docs/communication/accounts.md#microsoft-graph):
found with their colours and whether they can be changed; events read as iCalendar, their zones
by Windows' names, repeats, changed and cancelled occurrences; a change sent as a PATCH of what
changed, with the etag it was read at; a conflict keeping Outlook's copy; repeats Outlook can't
hold refused; and at scale. `GraphServer` stands in for Microsoft."""

from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime

import pytest
from graph_server import GraphServer
from helpers import state
from test_caldav import events, passes, sync
from test_calendar import event
from test_graph import graph_server, signed_in  # noqa: F401
from test_operations import client

from jig.accounts import graph_events, graph_recurrence
from jig.calendar import ical
from jig.calendar.windows_zones import to_iana, to_windows
from jig.operations.caldav import CalDavOps

EASTERN = "Eastern Standard Time"
STANDUP = {
    "subject": "Standup",
    "body": {"contentType": "html", "content": "<p>Daily <b>sync</b></p>"},
    "start": {"dateTime": "2026-11-09T09:00:00", "timeZone": EASTERN},
    "end": {"dateTime": "2026-11-09T09:15:00", "timeZone": EASTERN},
    "location": {"displayName": "Room 1"},
    "showAs": "tentative",
    "sensitivity": "private",
    "categories": ["Team"],
    "isReminderOn": True,
    "reminderMinutesBeforeStart": 10,
    "organizer": {"emailAddress": {"name": "Ada", "address": "ada@example.com"}},
    "attendees": [
        {
            "type": "required",
            "emailAddress": {"name": "Bo", "address": "bo@example.com"},
            "status": {"response": "accepted"},
        }
    ],
    "recurrence": {
        "pattern": {
            "type": "weekly",
            "interval": 1,
            "daysOfWeek": ["monday", "wednesday"],
            "firstDayOfWeek": "sunday",
        },
        "range": {"type": "noEnd", "startDate": "2026-11-09", "recurrenceTimeZone": EASTERN},
    },
}
LUNCH = {
    "subject": "Lunch",
    "body": {"contentType": "html", "content": "<p>At <i>noon</i></p>\r\n<p>Upstairs</p>"},
    "start": {"dateTime": "2026-11-10T09:00:00", "timeZone": "Pacific Standard Time"},
    "end": {"dateTime": "2026-11-10T10:00:00", "timeZone": "Pacific Standard Time"},
    "showAs": "busy",
    "isReminderOn": False,
}
TRIP = {
    "subject": "Trip",
    "isAllDay": True,
    "start": {"dateTime": "2026-11-12T00:00:00", "timeZone": "Pacific Standard Time"},
    "end": {"dateTime": "2026-11-14T00:00:00", "timeZone": "Pacific Standard Time"},
    "showAs": "free",
}


@pytest.fixture(name="outlook")
def outlook_server(server: GraphServer, monkeypatch) -> GraphServer:
    async def held(self) -> None:
        await asyncio.Event().wait()

    monkeypatch.setattr(CalDavOps, "sync_account_calendars", held)
    monkeypatch.setenv("TZ", "America/Toronto")
    return server


def found(c) -> dict[str, dict]:
    signed_in(c, ["calendars"])
    passes(c)
    return {x["name"]: x for x in c.get("/api/calendars").json()["calendars"]}


def sent(server: GraphServer, method: str) -> list:
    return [
        r
        for r in server.seen
        if r.method == method
        and r.url.host == "graph.microsoft.com"
        and r.url.path != "/v1.0/$batch"
    ]


def test_zones_and_repeats_as_outlook_names_them():
    assert to_windows("America/Toronto") == EASTERN and to_iana(EASTERN) == "America/New_York"
    assert to_iana("tzone://Microsoft/Custom") is None and to_windows(None) == "UTC"
    start = ical.start_of(ical.master(ical.parse(graph_events.to_ical({**STANDUP, "id": "s"}))))
    assert isinstance(start, datetime)
    for rule, back in [
        ("FREQ=DAILY;INTERVAL=2", "FREQ=DAILY;INTERVAL=2"),
        ("FREQ=WEEKLY;BYDAY=MO,WE", "FREQ=WEEKLY;BYDAY=MO,WE"),
        ("FREQ=WEEKLY;INTERVAL=2;WKST=SU", "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO;WKST=SU"),
        ("FREQ=MONTHLY;BYMONTHDAY=15;COUNT=5", "FREQ=MONTHLY;BYMONTHDAY=15;COUNT=5"),
        ("FREQ=MONTHLY;BYDAY=-1FR", "FREQ=MONTHLY;BYDAY=-1FR"),
        ("FREQ=MONTHLY;BYDAY=TU,TH;BYSETPOS=2", "FREQ=MONTHLY;BYDAY=TU,TH;BYSETPOS=2"),
        ("FREQ=YEARLY;BYMONTH=3;BYDAY=2SU", "FREQ=YEARLY;BYMONTH=3;BYDAY=2SU"),
        ("FREQ=YEARLY", "FREQ=YEARLY;BYMONTH=11;BYMONTHDAY=9"),
        ("FREQ=DAILY;UNTIL=20261231T235959Z", "FREQ=DAILY;UNTIL=20270101T045959Z"),
    ]:
        rec = graph_recurrence.to_graph(rule, start, EASTERN)
        assert graph_recurrence.to_rule(rec, start.tzinfo, False) == back, rule
    for rule, why in [
        ("FREQ=HOURLY", "daily at most"),
        ("FREQ=MONTHLY;BYMONTHDAY=1,15", "one day of the month"),
        ("FREQ=MONTHLY;BYDAY=5MO", "first, second, third, fourth or last"),
        ("FREQ=YEARLY;BYWEEKNO=20", "by BYWEEKNO"),
        ("FREQ=WEEKLY;BYDAY=1MO", "not on the first or last"),
    ]:
        with pytest.raises(graph_recurrence.Unheld, match=why):
            graph_recurrence.to_graph(rule, start, EASTERN)


def test_outlooks_calendars_and_events_come_in_as_icalendar(tmp_path, outlook):
    outlook.add("cal0", STANDUP, "standup")
    # Its id differs from the standup's by case alone, and its HTML has a line break.
    outlook.add("cal0", LUNCH, "Standup")
    outlook.add("cal0", TRIP, "trip")
    # Two of the batch throttled: asked again, alone, once Retry-After has passed.
    outlook.throttle_batched = 2
    with client(tmp_path) as c:
        cals = found(c)
        assert outlook.waited == [7.0]
        assert sorted(cals) == ["Calendar", "Family", "Work"]
        mine = cals["Calendar"]
        assert mine["colour"] == "#e0f3ff" and mine["kind"] == "account"
        assert cals["Family"]["read_only"] and not mine["read_only"]
        week = events(c, mine["id"])
        standup = [e for e in week if e["title"] == "Standup"]
        assert [e["start"] for e in standup[:2]] == ["2026-11-09T09:00", "2026-11-11T09:00"]
        s = standup[0]
        assert s["zone"] == "America/New_York" and s["description"] == "Daily sync"
        assert s["location"] == "Room 1" and s["reminders"] == [10] and s["busy"]
        assert s["organizer"]["email"] == "ada@example.com"
        assert s["attendees"] == [{"email": "bo@example.com", "name": "Bo", "status": "accepted"}]
        [lunch] = [e for e in week if e["title"] == "Lunch"]
        assert lunch["start"] == "2026-11-10T09:00" and lunch["zone"] == "America/Los_Angeles"
        [trip] = [e for e in week if e["title"] == "Trip"]
        assert trip["start"] == "2026-11-12" and trip["end"] == "2026-11-13" and not trip["busy"]
        # Changed and cancelled in Outlook: the series' changeKey moved, so it's read again.
        series = outlook.events["cal0"]["standup"]
        moved = {
            "start": {"dateTime": "2026-11-11T11:00:00", "timeZone": EASTERN},
            "end": {"dateTime": "2026-11-11T11:15:00", "timeZone": EASTERN},
        }
        outlook._occurrence(
            "PATCH", {"id": "standup.2026-11-11", "day": "2026-11-11"}, series, moved
        )
        outlook._occurrence(
            "DELETE", {"id": "standup.2026-11-16", "day": "2026-11-16"}, series, None
        )
        assert sync(c, mine["id"])["changed"] == 1
        starts = [e["start"] for e in events(c, mine["id"]) if e["title"] == "Standup"]
        assert starts[:4] == [
            "2026-11-09T09:00",
            "2026-11-11T11:00",
            "2026-11-18T09:00",
            "2026-11-23T09:00",
        ]


def test_a_refusal_while_finding_calendars_is_noted(tmp_path, outlook):
    # A colour that isn't #rrggbb is left out, rather than the calendar.
    outlook.collections["/me/calendars"][1]["hexColor"] = "lightBlue"
    real = outlook.collections.pop("/me/calendars")
    with client(tmp_path) as c:
        assert not found(c)
        [said] = [e for e in c.get("/api/log").json()["entries"] if "Finding" in e["message"]]
        assert said["level"] == "warning" and said["account"] == "me-outlook-com"
        assert "answered 404 to GET /me/calendars (ResourceNotFound" in said["message"]
        # Test Account asks as finding does, so it says so too.
        assert "ResourceNotFound" in c.post("/api/accounts/me-outlook-com/test").json()["message"]
        outlook.collections["/me/calendars"] = real
        assert c.post("/api/accounts/me-outlook-com/test").json()["ok"]
        passes(c)
        cals = {x["name"]: x for x in c.get("/api/calendars").json()["calendars"]}
        assert sorted(cals) == ["Calendar", "Family", "Work"] and cals["Work"]["colour"]


def test_a_change_in_jig_is_a_patch_of_what_changed(tmp_path, outlook):
    outlook.add("cal0", LUNCH, "lunch")
    with client(tmp_path) as c:
        mine = found(c)["Calendar"]
        [lunch] = events(c, mine["id"])
        read_at = outlook.events["cal0"]["lunch"]["@odata.etag"]
        c.patch(f"/api/calendar-events/{lunch['id']}", json={"title": "Long lunch"})
        assert sync(c, mine["id"])["sent"] == 1
        [patch] = sent(outlook, "PATCH")
        assert json.loads(patch.content) == {"subject": "Long lunch"}
        assert patch.headers["if-match"] == read_at
        # What Outlook has that wasn't changed stays: its HTML body.
        assert outlook.events["cal0"]["lunch"]["body"]["contentType"] == "html"
        assert sync(c, mine["id"]) == {
            "calendar": mine["id"],
            "added": 0,
            "changed": 0,
            "removed": 0,
            "conflicts": 0,
            "sent": 0,
        }

        # Made in JIG: posted in the user's zone by its Windows name, then named by Graph.
        made = event(c, calendar=mine["id"], title="Review", start="2026-11-11T14:00")
        sync(c, mine["id"])
        [post] = sent(outlook, "POST")
        body = json.loads(post.content)
        assert post.url.path == "/v1.0/me/calendars/cal0/events"
        assert body["start"] == {"dateTime": "2026-11-11T14:00:00", "timeZone": EASTERN}
        assert "attendees" not in body and body["recurrence"] is None
        [(id, there)] = [(k, v) for k, v in outlook.events["cal0"].items() if k != "lunch"]
        assert there["start"]["dateTime"].startswith("2026-11-11T19:00")
        assert sync(c, mine["id"])["changed"] == 0
        assert not [e for e in events(c, mine["id"]) if e["not_synced"]]

        # Deleted in JIG, with the etag it was read at.
        c.delete(f"/api/calendar-events/{made['id']}")
        assert sync(c, mine["id"])["sent"] == 1
        [gone] = sent(outlook, "DELETE")
        assert gone.url.path == f"/v1.0/me/events/{id}" and gone.headers["if-match"]
        assert list(outlook.events["cal0"]) == ["lunch"]


def test_occurrences_changed_in_jig_change_outlooks_instances(tmp_path, outlook):
    outlook.add("cal0", STANDUP, "standup")
    with client(tmp_path) as c:
        mine = found(c)["Calendar"]
        week = [e for e in events(c, mine["id"]) if e["title"] == "Standup"]
        moved = c.patch(f"/api/calendar-events/{week[1]['id']}", json={"start": "2026-11-11T10:00"})
        assert moved.status_code == 200, moved.text
        c.delete(f"/api/calendar-events/{week[2]['id']}", params={"which": "this"})
        assert sync(c, mine["id"])["sent"] == 1
        series = outlook.events["cal0"]["standup"]
        assert series["cancelledOccurrences"] == ["OID.standup.2026-11-16"]
        [changed] = series["exceptionOccurrences"]
        assert changed["start"]["dateTime"].startswith("2026-11-11T15:00")
        # The series wasn't patched: only its occurrences were.
        assert [r.url.path for r in sent(outlook, "PATCH")] == [
            "/v1.0/me/events/standup.2026-11-11"
        ]
        assert sync(c, mine["id"])["changed"] == 0


def test_both_changed_keeps_outlooks_and_a_repeat_it_cant_hold_is_refused(tmp_path, outlook):
    outlook.add("cal0", LUNCH, "lunch")
    with client(tmp_path) as c:
        mine = found(c)["Calendar"]
        [lunch] = events(c, mine["id"])
        c.patch(f"/api/calendar-events/{lunch['id']}", json={"title": "Mine"})
        outlook._set(outlook.events["cal0"]["lunch"], {"subject": "Theirs"})
        assert sync(c, mine["id"])["conflicts"] == 1
        assert not sent(outlook, "PATCH")
        [lunch] = events(c, mine["id"])
        assert lunch["title"] == "Theirs" and not lunch["not_synced"]

        res = c.patch(
            f"/api/calendar-events/{lunch['id']}", json={"repeat": "FREQ=MONTHLY;BYMONTHDAY=1,15"}
        )
        assert res.status_code == 400
        assert "Outlook can't hold this repeat" in res.json()["detail"]
        # Two reminders: Outlook keeps one, said once in Info, and the other stays in JIG.
        for title in ("Two", "Still two"):
            c.patch(
                f"/api/calendar-events/{lunch['id']}", json={"title": title, "reminders": [10, 60]}
            )
        said = [x for x in state(c).log.entries if "Outlook keeps one" in x["message"]]
        assert len(said) == 1
        sync(c, mine["id"])
        there = outlook.events["cal0"]["lunch"]
        assert there["reminderMinutesBeforeStart"] == 10 and there["subject"] == "Still two"
        assert sorted(events(c, mine["id"])[0]["reminders"]) == [10, 60]


def test_many_events_come_in_batches(tmp_path, outlook):
    outlook.page = 500
    for i in range(2000):
        day = 1 + i % 28
        outlook.add(
            "cal1",
            {
                **LUNCH,
                "subject": f"Event {i}",
                "start": {"dateTime": f"2026-11-{day:02}T09:00:00", "timeZone": EASTERN},
                "end": {"dateTime": f"2026-11-{day:02}T10:00:00", "timeZone": EASTERN},
            },
            f"e{i}",
        )
    with client(tmp_path) as c:
        signed_in(c, ["calendars"])
        took = time.perf_counter()
        passes(c)
        took = time.perf_counter() - took
        work = next(x for x in c.get("/api/calendars").json()["calendars"] if x["name"] == "Work")
        assert len(events(c, work["id"])) == 2000
        batches = [r for r in outlook.seen if r.url.path == "/v1.0/$batch"]
        assert len(batches) == 100
        outlook.seen.clear()
        again = time.perf_counter()
        assert sync(c, work["id"])["changed"] == 0
        again = time.perf_counter() - again
        assert not [r for r in outlook.seen if r.url.path == "/v1.0/$batch"]
        print(f"2,000 events: first sync {took:.2f}s, again {again:.2f}s")
        assert took < 30 and again < 5
