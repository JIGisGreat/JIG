"""Reminders and the Calendar event trigger (docs/communication/calendar/reminders.md#reminders,
#the-event-trigger), fired by the engine's loop on a clock the tests move."""

from __future__ import annotations

import types
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from helpers import state
from test_agents import client
from test_calendar import calendar, event

from jig.automations import Trigger, describe
from jig.calendar import moments
from jig.operations import automation as automation_ops


@pytest.fixture(autouse=True)
def toronto(monkeypatch):
    monkeypatch.setenv("TZ", "America/Toronto")


def at(text: str) -> float:
    """A wall-clock time in Toronto as a timestamp."""
    from zoneinfo import ZoneInfo

    return datetime.fromisoformat(text).replace(tzinfo=ZoneInfo("America/Toronto")).timestamp()


class Clock:
    def __init__(self, text: str):
        self.now = at(text)

    def __call__(self) -> float:
        return self.now


def watching(c, start: str) -> tuple[Clock, Any]:
    """The app's loop on a clock at `start`, as if it last looked then."""
    clock = Clock(start)
    since(c, start, clock)
    return clock, state(c).ops


def since(c, text: str, clock: Clock | None = None) -> None:
    """The loop as if it last looked at `text`, set under its lock: a look the app's own loop
    has begun, woken by a change, would otherwise finish after and put back its own time."""
    w = state(c).ops.watch

    async def set_() -> None:
        async with w.lock:
            if clock is not None:
                w.clock = clock
            w.checked, w.stale = at(text), True

    c.portal.call(set_)


def tick(c, clock: Clock, text: str) -> None:
    clock.now = at(text)
    c.portal.call(state(c).ops.calendar_tick)


def reminders(c) -> list[dict]:
    return [e for e in state(c).log.entries if e.get("reminder")]


def test_moments_and_trigger_words():
    e = {
        "id": "a",
        "calendar": "work",
        "title": "Daily standup",
        "description": "",
        "location": "",
        "status": "confirmed",
        "all_day": False,
        "start": "2026-11-09T09:00",
        "end": "2026-11-09T09:30",
        "start_at": "2026-11-09T09:00:00-05:00",
        "end_at": "2026-11-09T09:30:00-05:00",
        "reminders": [10, 0],
    }
    start = at("2026-11-09T09:00")
    assert [m.at for m in moments.reminders([e], {"work"})] == [start, start - 600]
    assert moments.reminders([e], {"home"}) == []
    assert moments.reminders([{**e, "status": "cancelled"}], {"work"}) == []

    t = Trigger(kind="calendar_event", match="stand", offset=-15)
    assert t.at == "start" and t.dump()["at"] == "start"
    assert [m.at for m in moments.triggered([e], [(type("A", (), {"id": "x"}), t)])] == [
        start - 900
    ]
    other = Trigger(kind="calendar_event", calendars=["home"], at="end", offset=60)
    assert not moments.matches(other, e)
    assert str(describe(t)) == "15 minutes before “stand” events start"
    assert str(describe(other, {"home": "Home"})) == "1 hour after events end in Home"
    assert str(describe(Trigger(kind="calendar_event"))) == "as events start"
    with pytest.raises(ValueError):
        Trigger(kind="calendar_event", at="middle")
    assert moments.event_data(e)["start"] == "2026-11-09T09:00:00-05:00"


def test_a_reminder_fires_once_and_a_missed_one_shows_at_start_up(tmp_path):
    with client(tmp_path) as c:
        calendar(c)
        talk = event(c, title="Call", start="2026-11-09T10:00", location="Room 4")
        clock, ops = watching(c, "2026-11-09T09:40")
        tick(c, clock, "2026-11-09T09:49")
        assert reminders(c) == []
        tick(c, clock, "2026-11-09T09:50:05")
        tick(c, clock, "2026-11-09T09:51")
        [r] = reminders(c)
        assert r["message"] == "“Call” starts at 10:00" and r["notify"] is True
        assert r["reminder"]["event"] == talk["id"] and r["reminder"]["location"] == "Room 4"
        assert r["reminder"]["missed"] is False

        # Moved later, it reminds again at its new time.
        c.patch(f"/api/calendar-events/{talk['id']}", json={"start": "2026-11-09T11:00"})
        tick(c, clock, "2026-11-09T10:50:05")
        assert len(reminders(c)) == 2

        # Down from 10:55 until 11:30: the reminder at 11:20 for 11:30 is missed, its event not
        # over, so it shows once at start-up; the one for 11:00 was given before.
        event(c, title="Review", start="2026-11-09T11:30", reminders=[10, 5])
        since(c, "2026-11-09T10:55")
        tick(c, clock, "2026-11-09T11:28")
        last = reminders(c)[2:]
        assert [(r["reminder"]["title"], r["reminder"]["missed"]) for r in last] == [
            ("Review", True)
        ]
        assert last[0]["message"] == "“Review” starts at 11:30"

        # A calendar whose reminders another app gives (Remind Me Here off) gives none here.
        quiet = calendar(c, name="Shared", remind_here=False)
        event(c, calendar=quiet["id"], title="Elsewhere", start="2026-11-09T13:00")
        tick(c, clock, "2026-11-09T12:55")
        assert all(r["reminder"]["title"] != "Elsewhere" for r in reminders(c))


def test_the_calendar_event_trigger_fires_for_each_occurrence(tmp_path):
    with client(tmp_path) as c:
        calendar(c)
        standup = event(c, title="Daily standup", start="2026-11-09T09:00", repeat="FREQ=DAILY")
        made = c.post(
            "/api/automations",
            json={
                "name": "Prepare",
                "enabled": True,
                "triggers": [{"kind": "calendar_event", "match": "standup", "offset": -15}],
            },
        )
        assert made.status_code == 200, made.text
        info = made.json()
        assert info["triggers"][0]["text"] == "15 minutes before “standup” events start"
        clock, ops = watching(c, "2026-11-09T08:00")
        fired: list = []
        ops.automations.fire = lambda a, t, e: fired.append((a.name, t.kind, e))

        tick(c, clock, "2026-11-09T08:45:01")
        [(name, kind, data)] = fired
        assert (name, kind) == ("Prepare", "calendar_event")
        assert data["event"] == f"{standup['id']}@2026-11-09T09:00"
        assert data["title"] == "Daily standup" and data["start"] == "2026-11-09T09:00:00-05:00"

        # Today's moved after its time fires again at its new one.
        c.patch(
            f"/api/calendar-events/{standup['id']}@2026-11-09T09:00",
            json={"start": "2026-11-09T11:00"},
            params={"which": "this"},
        )
        tick(c, clock, "2026-11-09T10:45:01")
        assert len(fired) == 2

        # Down for two days: skipped, as it says, and recorded; run once, the latest's data.
        since(c, "2026-11-09T12:00")
        tick(c, clock, "2026-11-11T12:00")
        assert len(fired) == 2
        assert ops.automations.history(info["id"])[0]["status"] == "missed"
        trigger = {**info["triggers"][0], "missed": "run_once"}
        trigger.pop("text", None)
        c.patch(f"/api/automations/{info['id']}", json={"triggers": [trigger]})
        since(c, "2026-11-11T12:00")
        tick(c, clock, "2026-11-13T12:00")
        assert len(fired) == 3
        assert fired[-1][2]["event"] == f"{standup['id']}@2026-11-13T09:00"


def test_the_agenda_shows_the_triggers_coming_runs(tmp_path):
    day = (date.today() + timedelta(days=30)).isoformat()
    with client(tmp_path) as c:
        calendar(c)
        event(c, title="Planning", start=f"{day}T14:00")
        c.post(
            "/api/automations",
            json={
                "name": "Notes",
                "enabled": True,
                "triggers": [{"kind": "calendar_event", "at": "end", "offset": 5}],
            },
        )
        items = c.get("/api/agenda", params={"start": day, "end": day}).json()["items"]
        runs = [i for i in items if i["kind"] == "automation"]
        assert [(r["title"], r["start"]) for r in runs] == [("Notes", f"{day}T15:05")]


def test_an_event_has_the_runs_its_triggers_started(tmp_path, monkeypatch):
    with client(tmp_path) as c:
        calendar(c)
        standup = event(c, title="Daily standup", start="2026-11-09T09:00", repeat="FREQ=DAILY")
        made = c.post(
            "/api/automations",
            json={
                "name": "Prepare",
                "enabled": True,
                "triggers": [{"kind": "calendar_event", "offset": -15}],
            },
        ).json()
        clock, ops = watching(c, "2026-11-09T08:00")
        # A run started is stamped on the same clock as one missed, so they sort by it.
        monkeypatch.setattr(automation_ops, "time", types.SimpleNamespace(time=clock))
        # With nothing to run, its run fails, and is kept with the occurrence it was for.
        tick(c, clock, "2026-11-09T08:45:01")
        first = f"{standup['id']}@2026-11-09T09:00"
        [ran] = ops.automations.history(made["id"])
        assert ran["status"] == "failed" and ran["event"] == first
        # Missed the next day, the skip names its occurrence too.
        since(c, "2026-11-09T12:00")
        tick(c, clock, "2026-11-10T12:00")
        second = f"{standup['id']}@2026-11-10T09:00"
        assert ops.automations.history(made["id"])[0]["event"] == second

        series = c.get(f"/api/calendar-events/{standup['id']}").json()
        assert [r["event"] for r in series["runs"]] == [second, first]
        assert series["runs"][0]["automation"] == {"id": made["id"], "name": "Prepare"}
        one = c.get(f"/api/calendar-events/{first}").json()
        assert [r["status"] for r in one["runs"]] == ["failed"]
        other = event(c, title="Lunch", start="2026-11-09T12:00")
        assert c.get(f"/api/calendar-events/{other['id']}").json()["runs"] == []


def test_one_events_occurrences_and_its_description_as_a_page(tmp_path):
    with client(tmp_path) as c:
        calendar(c)
        html = '<p>Agenda</p><meta http-equiv="refresh" content="0;url=x"><img src="https://t/x">'
        standup = event(
            c, title="Standup", start="2026-11-09T09:00", repeat="FREQ=DAILY", description=html
        )
        event(c, title="Lunch", start="2026-11-10T12:00")
        q = {"event": standup["id"], "start": "2026-11-09", "end": "2026-11-12"}
        found = c.get("/api/calendar-events", params=q).json()["events"]
        assert [e["start"] for e in found] == [
            f"2026-11-{d}T09:00" for d in ("09", "10", "11", "12")
        ]
        assert {e["event"] for e in found} == {standup["id"]}

        page = c.get(f"/api/calendar-events/{found[1]['id']}/page")
        assert page.status_code == 200 and "<p>Agenda</p>" in page.text
        assert 'http-equiv="refresh"' not in page.text
        assert "img-src data:;" in page.headers["content-security-policy"]
        shown = c.get(f"/api/calendar-events/{standup['id']}/page", params={"pictures": True})
        assert "https:" in shown.headers["content-security-policy"]
