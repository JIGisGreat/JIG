"""The limits on what a calendar takes in (docs/communication/calendar/syncing.md#limits): an `.ics`
import's size, its events and each event's size, a subscribed calendar's the same; a big import
worked out while other requests are answered; and a local calendar's deletion undone, every event
back whatever those limits, after a restart too."""

from __future__ import annotations

import threading

import pytest
from helpers import state
from test_agents import client
from test_calendar import calendar, listed
from test_calendar_sources import FEED
from test_calendar_sources import feed_server as feed_server  # noqa: F401  (the `feed` fixture)

from jig.calendar import limits
from jig.database import batches


@pytest.fixture(autouse=True)
def toronto(monkeypatch):
    monkeypatch.setenv("TZ", "America/Toronto")


def vevent(uid: str, note: str = "", title: str = "") -> str:
    return (
        f"BEGIN:VEVENT\r\nUID:{uid}\r\nDTSTART;VALUE=DATE:20261111\r\n"
        f"SUMMARY:{title or uid.upper()}\r\n{note}END:VEVENT\r\n"
    )


def wrapped(*events: str) -> str:
    return f"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\n{''.join(events)}END:VCALENDAR\r\n"


def note(n: int) -> str:
    return f"DESCRIPTION:{'x' * n}\r\n"


def test_an_import_too_big_is_refused_and_says_why(tmp_path, monkeypatch):
    """A file past `MOST_FILE`, one with more than `MOST_EVENTS` events or one event past
    `MOST_EVENT` is refused, before anything is taken in."""
    monkeypatch.setattr(limits, "MOST_FILE", 2000)
    monkeypatch.setattr(limits, "MOST_EVENTS", 2)
    monkeypatch.setattr(limits, "MOST_EVENT", 1500)
    with client(tmp_path) as c:
        work = calendar(c)
        url = f"/api/calendars/{work['id']}/import"
        (tmp_path / "files" / "big.ics").write_text(wrapped(vevent("a", note(2100))))
        res = c.post(url, json={"path": "big.ics"})
        assert res.status_code == 400
        assert "“big.ics” is 0.1 MB, more than the 0.1 MB a calendar file can be" in res.text
        res = c.post(url, json={"text": wrapped(vevent("a", note(2100)))})
        assert res.status_code == 400 and "The iCalendar text is 0.1 MB" in res.text
        res = c.post(url, json={"text": wrapped(vevent("a"), vevent("b"), vevent("c"))})
        assert res.status_code == 400 and "It has 3 events, more than the 2" in res.text
        assert res.json()["message"]["values"] == {"n": {"number": 3}, "most": {"number": 2}}
        big = wrapped(vevent("a"), vevent("b", note(1600), "Planning"))
        res = c.post(url, json={"text": big})
        assert res.status_code == 400
        assert "The event “Planning” is 0.1 MB, more than the 0.1 MB an event can be" in res.text
        assert listed(c, "2026-11-11", "2026-11-11") == []
        got = c.post(url, json={"text": wrapped(vevent("a"), vevent("b"))}).json()
        assert got["added"] == 2


def test_a_big_file_is_read_aside_and_taken_in(tmp_path, monkeypatch):
    """Text past `BIG_TEXT` is read in a thread; what it holds comes in all the same."""
    from jig.operations import calendar_files

    monkeypatch.setattr(calendar_files, "BIG_TEXT", 100)
    with client(tmp_path) as c:
        work = calendar(c)
        text = wrapped(*(vevent(f"e{i}") for i in range(5)))
        got = c.post(f"/api/calendars/{work['id']}/import", json={"text": text}).json()
        assert got["added"] == 5


def test_other_calls_are_answered_while_an_import_is_worked_out(tmp_path, monkeypatch):
    """Each event's record is worked out in a thread: while it is, the engine answers other
    requests, and nothing of the import is in yet; then all of it comes in."""
    from jig.operations import calendar_files

    started, answered = threading.Event(), threading.Event()
    real = calendar_files._records

    def held(*args):
        started.set()
        assert answered.wait(10), "nothing else was answered while the import was worked out"
        return real(*args)

    monkeypatch.setattr(calendar_files, "_records", held)
    with client(tmp_path) as c:
        work = calendar(c)
        text = wrapped(*(vevent(f"e{i}") for i in range(5)))
        assert c.portal is not None
        going = c.portal.start_task_soon(state(c).ops.import_calendar, work["id"], "", text)
        assert started.wait(10)
        assert c.get("/api/calendars").status_code == 200
        assert listed(c, "2026-11-11", "2026-11-11") == []
        answered.set()
        assert going.result(10)["added"] == 5
        assert len(listed(c, "2026-11-11", "2026-11-11")) == 5


def test_a_subscribed_calendar_leaves_out_an_event_too_big_and_refuses_too_many(
    tmp_path, feed, monkeypatch
):
    """A feed is taken in as an import is: an event past `MOST_EVENT` is left out and said in
    Info, the rest taken in; more than `MOST_EVENTS` fails the fetch, the events kept."""
    monkeypatch.setattr(limits, "MOST_EVENT", 1500)
    monkeypatch.setattr(limits, "MOST_EVENTS", 3)
    feed.update(text=FEED.format(more=vevent("big", note(1600), "Huge")))
    with client(tmp_path) as c:
        sub = c.post(
            "/api/calendars", json={"kind": "subscribed", "url": "https://example.com/h.ics"}
        ).json()
        assert [e["title"] for e in listed(c, "2026-11-11", "2026-11-11")] == ["Remembrance Day"]
        said = [x["message"] for x in state(c).log.entries if "an event can be" in x["message"]]
        assert said and said[0].startswith("“Huge” in the calendar")
        feed.update(text=FEED.format(more="".join(vevent(f"e{i}") for i in range(3))), etag='"2"')
        res = c.post(f"/api/calendars/{sub['id']}/sync")
        assert res.status_code == 400 and "It has 4 events, more than the 3" in res.text
        assert len(listed(c, "2026-11-11", "2026-11-11")) == 1


def test_a_big_calendar_is_deleted_in_batches_and_brought_back(tmp_path, monkeypatch):
    monkeypatch.setattr(batches, "DELETED", 2)
    with client(tmp_path) as c:
        work = calendar(c)
        text = wrapped(*(vevent(f"e{i}") for i in range(5)))
        c.post(f"/api/calendars/{work['id']}/import", json={"text": text})
        gone = c.delete(f"/api/calendars/{work['id']}")
        assert gone.status_code == 200 and gone.json()["events"] == 5
        assert listed(c, "2026-11-11", "2026-11-11") == []
        made = c.post("/api/calendars", json={"id": work["id"], "name": work["name"]}).json()
        assert made["events"] == 5


def test_an_undone_deletion_brings_every_event_back_past_the_imports_limits(tmp_path, monkeypatch):
    """A local calendar's events are kept when it's deleted, so making it again with its id puts
    them back whole, with their history and links, whatever the limits an import has."""
    with client(tmp_path) as c:
        work = calendar(c)
        text = wrapped(*(vevent(u) for u in ("a", "b", "c")))
        assert (
            c.post(f"/api/calendars/{work['id']}/import", json={"text": text}).json()["added"] == 3
        )
        c.patch(
            "/api/calendar-events/a", json={"links": [{"kind": "url", "target": "https://a.ca"}]}
        )
        before = sorted(listed(c, "2026-11-11", "2026-11-11"), key=lambda x: x["id"])
        monkeypatch.setattr(limits, "MOST_EVENTS", 1)
        monkeypatch.setattr(limits, "MOST_EVENT", 10)
        other = calendar(c, name="Other")
        gone = c.delete(f"/api/calendars/{work['id']}")
        assert gone.status_code == 200 and gone.json()["events"] == 3
        assert listed(c, "2026-11-11", "2026-11-11") == []
        # An import still has its limits.
        refused = c.post(f"/api/calendars/{other['id']}/import", json={"text": text})
        assert refused.status_code == 400
        made = c.post("/api/calendars", json={"id": work["id"], "name": work["name"]}).json()
        assert made["events"] == 3
        after = sorted(listed(c, "2026-11-11", "2026-11-11"), key=lambda x: x["id"])
        assert [(x["id"], x["history"], x["links"]) for x in after] == [
            (x["id"], x["history"], x["links"]) for x in before
        ]
        # Once back, they aren't kept: a second calendar made with a freed id gets nothing.
        c.delete(f"/api/calendars/{other['id']}")
        again = c.post("/api/calendars", json={"id": other["id"], "name": "Other"}).json()
        assert again["events"] == 0


def test_a_deletion_is_undone_after_a_restart_and_not_once_its_copy_is_swept(tmp_path):
    """The events kept are written to the cache, so an engine started again brings them back
    whole; the copy goes once they're back, and one swept brings back nothing."""
    with client(tmp_path) as c:
        work, home = calendar(c), calendar(c, name="Home")
        text = wrapped(*(vevent(u) for u in ("a", "b")))
        c.post(f"/api/calendars/{work['id']}/import", json={"text": text})
        c.post(f"/api/calendars/{home['id']}/import", json={"text": wrapped(vevent("h"))})
        c.patch(
            "/api/calendar-events/a", json={"links": [{"kind": "url", "target": "https://a.ca"}]}
        )
        before = sorted(listed(c, "2026-11-11", "2026-11-11"), key=lambda x: x["id"])
        assert c.delete(f"/api/calendars/{work['id']}").json()["events"] == 2
        assert c.delete(f"/api/calendars/{home['id']}").json()["events"] == 1
        kept = state(c).ops.paths.deleted_records
    assert len(list(kept.glob("*.json"))) == 2
    with client(tmp_path) as c:
        made = c.post("/api/calendars", json={"id": work["id"], "name": work["name"]}).json()
        assert made["events"] == 2
        after = sorted(listed(c, "2026-11-11", "2026-11-11"), key=lambda x: x["id"])
        assert [(x["id"], x["history"], x["links"]) for x in after] == [
            (x["id"], x["history"], x["links"]) for x in before if x["id"] != "h"
        ]
        assert len(list(kept.glob("*.json"))) == 1
        assert c.portal is not None
        c.portal.call(state(c).ops.sweep_deleted_kept, 0)
    with client(tmp_path) as c:
        made = c.post("/api/calendars", json={"id": home["id"], "name": "Home"}).json()
        assert made["events"] == 0


def test_what_changes_while_an_import_is_worked_out_is_left_as_it_is(tmp_path, monkeypatch):
    """An event edited, deleted or made while the import's records are worked out is left as
    it is, neither overwritten, brought back nor doubled, and Info says how many were."""
    from jig.operations import calendar_files

    started, changed = threading.Event(), threading.Event()
    real = calendar_files._records

    def held(*args):
        if not started.is_set():
            started.set()
            assert changed.wait(10)
        return real(*args)

    with client(tmp_path) as c:
        work = calendar(c)
        url = f"/api/calendars/{work['id']}/import"
        c.post(url, json={"text": wrapped(vevent("edited"), vevent("deleted"))})
        monkeypatch.setattr(calendar_files, "_records", held)
        text = wrapped(*(vevent(u, title="Imported") for u in ("edited", "deleted", "made")))
        assert c.portal is not None
        going = c.portal.start_task_soon(state(c).ops.import_calendar, work["id"], "", text)
        assert started.wait(10)
        assert c.patch("/api/calendar-events/edited", json={"title": "Mine"}).status_code == 200
        assert c.delete("/api/calendar-events/deleted").status_code == 200
        c.post(url, json={"text": wrapped(vevent("made", title="First"))})
        changed.set()
        got = going.result(10)
        assert (got["added"], got["changed"]) == (0, 0)
        titles = sorted(e["title"] for e in listed(c, "2026-11-11", "2026-11-11"))
        assert titles == ["First", "Mine"]
        said = [x["message"] for x in state(c).log.entries if "left as they are" in x["message"]]
        assert len(said) == 1 and said[0].endswith(": 3")


def test_what_changes_while_an_import_s_text_is_read_is_left_as_it_is(tmp_path, monkeypatch):
    """What's there is read before the file is, so an edit made while it is stays."""
    from jig.operations import calendar_files

    started, changed = threading.Event(), threading.Event()
    real = calendar_files._read

    def held(text):
        started.set()
        assert changed.wait(10)
        return real(text)

    with client(tmp_path) as c:
        work = calendar(c)
        url = f"/api/calendars/{work['id']}/import"
        c.post(url, json={"text": wrapped(vevent("edited"), vevent("deleted"))})
        monkeypatch.setattr(calendar_files, "BIG_TEXT", 0)
        monkeypatch.setattr(calendar_files, "_read", held)
        text = wrapped(*(vevent(u, title="Imported") for u in ("edited", "deleted")))
        assert c.portal is not None
        going = c.portal.start_task_soon(state(c).ops.import_calendar, work["id"], "", text)
        assert started.wait(10)
        assert c.patch("/api/calendar-events/edited", json={"title": "Mine"}).status_code == 200
        assert c.delete("/api/calendar-events/deleted").status_code == 200
        changed.set()
        got = going.result(10)
        assert (got["added"], got["changed"]) == (0, 0)
        assert [e["title"] for e in listed(c, "2026-11-11", "2026-11-11")] == ["Mine"]
        said = [x["message"] for x in state(c).log.entries if "left as they are" in x["message"]]
        assert len(said) == 1 and said[0].endswith(": 2")


def test_an_undone_deletion_fails_once_its_copy_is_gone_leaving_no_calendar(tmp_path):
    """Told how many events the deletion kept, a calendar isn't made again without them."""
    with client(tmp_path) as c:
        work = calendar(c)
        c.post(f"/api/calendars/{work['id']}/import", json={"text": wrapped(vevent("a"))})
        assert c.delete(f"/api/calendars/{work['id']}").json()["events"] == 1
        assert c.portal is not None
        c.portal.call(state(c).ops.sweep_deleted_kept, 0)
        doc = {"id": work["id"], "name": work["name"], "kept": 1}
        refused = c.post("/api/calendars", json=doc)
        assert refused.status_code == 400 and "couldn't be brought back" in refused.text
        assert refused.json()["detail"]["code"] == "for_good"
        assert work["id"] not in [x["id"] for x in c.get("/api/calendars").json()["calendars"]]
