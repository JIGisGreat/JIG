"""Subscribed calendars, iCalendar files, the agenda and the calendar nodes
(docs/communication/calendar/syncing.md,
docs/communication/calendar/operations.md)."""

from __future__ import annotations

import httpx2 as httpx
import pytest
from helpers import group, link, node, sock
from test_agents import client
from test_resources import one_node, run_outputs

from jig import web

FEED = (
    "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\nX-WR-CALNAME:Holidays\r\n"
    "BEGIN:VEVENT\r\nUID:h1\r\nDTSTART;VALUE=DATE:20261111\r\nSUMMARY:Remembrance Day\r\n"
    "END:VEVENT\r\n{more}END:VCALENDAR\r\n"
)
BOXING = (
    "BEGIN:VEVENT\r\nUID:h2\r\nDTSTART;VALUE=DATE:20261226\r\nSUMMARY:Boxing Day\r\nEND:VEVENT\r\n"
)


@pytest.fixture(autouse=True)
def toronto(monkeypatch):
    monkeypatch.setenv("TZ", "America/Toronto")


@pytest.fixture(name="feed")
def feed_server(monkeypatch):
    """A calendar's address: its text, and the ETag it answers with."""
    served = {"text": FEED.format(more=""), "etag": '"1"', "asked": []}

    def handle(req: httpx.Request) -> httpx.Response:
        served["asked"].append(req.headers.get("if-none-match"))
        if req.headers.get("if-none-match") == served["etag"]:
            return httpx.Response(304)
        return httpx.Response(200, text=served["text"], headers={"etag": served["etag"]})

    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(handle))
    return served


def test_a_subscribed_calendar_is_fetched_and_read_only(tmp_path, feed):
    with client(tmp_path) as c:
        sub = c.post(
            "/api/calendars",
            json={"kind": "subscribed", "name": "Holidays", "url": "webcal://example.com/h.ics"},
        ).json()
        assert sub["url"] == "https://example.com/h.ics" and sub["read_only"] is True
        assert sub["etag"] == '"1"' and "error" not in sub
        day = c.get("/api/calendar-events", params={"start": "2026-11-11"}).json()["events"]
        assert [e["title"] for e in day][:1] == ["Remembrance Day"]
        refused = c.patch("/api/calendar-events/h1", json={"title": "x"})
        assert refused.status_code == 400 and "subscribed" in refused.json()["detail"]
        assert (
            c.post(
                "/api/calendar-events", json={"calendar": sub["id"], "start": "2026-11-12"}
            ).status_code
            == 400
        )

        # Unchanged by its ETag, nothing's read; changed, its events become what it gives.
        same = c.post(f"/api/calendars/{sub['id']}/sync").json()
        assert same["unchanged"] is True and feed["asked"][-1] == '"1"'
        feed.update(text=FEED.format(more=BOXING).replace("UID:h1", "UID:h9"), etag='"2"')
        got = c.post(f"/api/calendars/{sub['id']}/sync").json()
        assert (got["added"], got["removed"]) == (2, 1)
        # One event that can't be read is left out; the rest still come.
        huge = (
            "BEGIN:VEVENT\r\nUID:h3\r\nDTSTART:80000101T000000Z\r\nDURATION:P999999D\r\n"
            "SUMMARY:Forever\r\nEND:VEVENT\r\n"
        )
        more = BOXING.replace("h2", "h4").replace("Boxing", "Other")
        feed.update(text=FEED.format(more=BOXING + huge + more).replace("UID:h1", "UID:h9"))
        feed.update(etag='"2b"')
        got = c.post(f"/api/calendars/{sub['id']}/sync").json()
        assert (got["added"], got["removed"]) == (1, 0), got
        # An address that can't be read isn't added.
        feed.update(text="not a calendar", etag='"3"')
        bad = c.post("/api/calendars", json={"kind": "subscribed", "url": "https://x.org/a"})
        assert bad.status_code == 400
        assert [x["name"] for x in c.get("/api/calendars").json()["calendars"]] == ["Holidays"]


def test_export_and_import_files_and_the_calendar_nodes(tmp_path):
    with client(tmp_path) as c:
        made = run_outputs(
            c, one_node("communication.create_calendar", {"name": "Home"}, "calendar", "string")
        )["o"]
        doc = one_node(
            "communication.create_event",
            {"title": "Dentist", "start": "2026-11-12T15:00", "calendar": "Home"},
            "id",
            "string",
        )
        eid = run_outputs(c, doc)["o"]
        assert c.get(f"/api/calendar-events/{eid}").json()["history"][0]["by"]["kind"] == "run"
        listed = run_outputs(
            c,
            one_node(
                "communication.list_events",
                {"start": "2026-11-12", "end": "2026-11-12", "search": "dent"},
                "count",
                "int",
            ),
        )
        assert listed["o"] == 1
        path = run_outputs(
            c,
            one_node(
                "communication.export_calendar",
                {"calendar": made, "file": "home.ics"},
                "path",
                "string",
            ),
        )["o"]
        assert "SUMMARY:Dentist" in (tmp_path / "files" / "home.ics").read_text()
        assert path.endswith("home.ics")
        # Into another calendar, where the same UID is taken: given an id of its own.
        other = c.post("/api/calendars", json={"name": "Copy"}).json()
        n = run_outputs(
            c,
            one_node(
                "communication.import_calendar",
                {"calendar": "Copy", "file": "home.ics"},
                "added",
                "int",
            ),
        )["o"]
        assert n == 1
        copies = c.get(
            "/api/calendar-events", params={"start": "2026-11-12", "calendars": other["id"]}
        ).json()["events"]
        assert len(copies) == 1 and copies[0]["id"] != eid and copies[0]["uid"] == eid
        run_outputs(
            c, one_node("communication.delete_calendar", {"calendar": "Copy"}, "events", "int")
        )
        assert len(c.get("/api/calendars").json()["calendars"]) == 1


def test_the_agenda_has_events_tasks_due_and_automations_runs(tmp_path):
    with client(tmp_path) as c:
        c.post("/api/calendars", json={"name": "Work"})
        c.post(
            "/api/calendar-events",
            json={"title": "Review", "start": "2030-03-04T10:00", "end": "2030-03-04T11:00"},
        )
        c.post("/api/tasks", json={"title": "Send the report", "due": "2030-03-04"})
        c.post("/api/tasks", json={"title": "Call back", "due": "2030-03-04T15:30"})
        c.post("/api/tasks", json={"title": "Later", "due": "2030-03-05"})
        res = c.post(
            "/api/automations",
            json={
                "name": "Morning digest",
                "enabled": True,  # with nothing to run, it would start disabled
                "triggers": [{"kind": "schedule", "repeat": "days", "times": ["08:00"]}],
            },
        )
        assert res.status_code == 200, res.text
        items = c.get("/api/agenda", params={"start": "2030-03-04"}).json()["items"]
        assert [(i["kind"], i["title"]) for i in items] == [
            ("task", "Send the report"),
            ("automation", "Morning digest"),
            ("event", "Review"),
            ("task", "Call back"),
        ]
        doc = {
            "id": "run",
            "name": "Run",
            "root": "root",
            "groups": {
                "root": group(
                    [
                        node("n", "communication.agenda", values={"start": "2030-03-04"}),
                        node("out", "core.group_output"),
                    ],
                    [link("n", "count", "out", "o")],
                    outputs=[sock("o", "int")],
                )
            },
        }
        assert run_outputs(c, doc)["o"] == 4


def test_a_backup_carries_calendars_and_their_events(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    with client(old) as c:
        home = c.post("/api/calendars", json={"name": "Home", "reminders": [30]}).json()
        made = c.post(
            "/api/calendar-events",
            json={"title": "Swim", "start": "2026-11-09T07:00", "repeat": "FREQ=WEEKLY;COUNT=5"},
        ).json()
        moved = {"start": "2026-11-16T08:00"}
        assert c.patch(f"/api/calendar-events/{made['id']}@2026-11-16T07:00", json=moved).is_success
        c.post("/api/backup", json={"path": "b.jig"})
        written = (old / "files" / "b.jig").read_bytes()

    def swims(c, calendar):
        got = c.get(
            "/api/calendar-events",
            params={"start": "2026-11-09", "end": "2026-12-31", "calendars": calendar},
        )
        return got.json()["events"]

    with client(new) as c:
        (new / "files").mkdir(parents=True, exist_ok=True)
        (new / "files" / "b.jig").write_bytes(written)
        seen = c.post("/api/import/inspect", json={"path": "b.jig"}).json()
        assert (seen["calendars"], seen["events"]) == (1, 1)
        got = c.post("/api/import", json={"allow_untrusted": True, "path": "b.jig"}).json()
        assert got["imported"]["calendars"] == [{"id": home["id"], "name": "Home"}]
        assert c.get("/api/calendars").json()["calendars"][0]["reminders"] == [30]
        back = swims(c, home["id"])
        assert [e["start"] for e in back][:2] == ["2026-11-09T07:00", "2026-11-16T08:00"]
        event = c.get(f"/api/calendar-events/{made['id']}").json()
        assert [h["text"] for h in event["history"]][-1] == "Created"

        # Again: a clash, counted as one; Keep Both makes the calendar again, its events with
        # ids of their own and their UIDs kept.
        asked = c.post("/api/import", json={"allow_untrusted": True, "path": "b.jig"}).json()
        assert {"kind": "calendar", "id": "*", "name": "1 calendar"} in asked["conflicts"]
        c.post(
            "/api/import", json={"allow_untrusted": True, "path": "b.jig", "conflict": "keep_both"}
        )
        cals = c.get("/api/calendars").json()["calendars"]
        copy = next(x for x in cals if x["id"] != home["id"])
        copied = swims(c, copy["id"])
        assert len(copied) == 5 and copied[0]["event"] != made["id"]
        assert copied[0]["uid"] == made["uid"]
        # Replace puts the backup's events over the calendar's here.
        c.delete(f"/api/calendar-events/{made['id']}")
        c.post(
            "/api/import", json={"allow_untrusted": True, "path": "b.jig", "conflict": "replace"}
        )
        assert len(swims(c, home["id"])) == 5
