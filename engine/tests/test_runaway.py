"""Nothing saved or sent can freeze the engine, stop it starting, or run for ever (H159, QA-30 to
QA-36, QA-95, QA-98, QA-101): hostile repeats, out-of-range schedules, a slow Query,
automations that start themselves, mail that answers mail, and a clock set back."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime

import pytest
from helpers import IN, OUT, group, link, node, sock, state
from test_automations import app_client, doubler, save, wait_done
from test_schedules import Clock, at, scheduler

from jig.automations import Automation, Trigger, next_after
from jig.calendar import EventError, ical, occurrences
from jig.messages import Wrong
from jig.operations.errors import Invalid


def event(rule: str, extra: str = "") -> str:
    return (
        "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//t//EN\r\nBEGIN:VEVENT\r\nUID:x\r\n"
        "DTSTART:20260101T090000Z\r\nDTEND:20260101T100000Z\r\nSUMMARY:S\r\n"
        f"RRULE:{rule}\r\n{extra}END:VEVENT\r\nEND:VCALENDAR\r\n"
    )


# ── QA-30: a hostile repeat ──────────────────────────────────────────────────


@pytest.mark.parametrize(
    "rule", ["FREQ=DAILY;INTERVAL=0", "FREQ=SECONDLY", "FREQ=MINUTELY;COUNT=500000"]
)
def test_a_repeat_that_would_never_end_is_refused_and_never_expanded(rule):
    cal = ical.parse(event(rule))
    with pytest.raises(EventError):
        occurrences.span(cal)
    # One stored before it was refused lists nothing, at once, rather than for ever.
    started = time.monotonic()
    assert (
        occurrences.between(cal, datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 2, 1, tzinfo=UTC))
        == []
    )
    assert time.monotonic() - started < 2


def test_a_big_count_is_taken_as_endless_without_counting_it():
    cal = ical.parse(event("FREQ=DAILY;COUNT=100000000"))
    started = time.monotonic()
    assert occurrences.span(cal)[1] == occurrences.FOREVER
    assert time.monotonic() - started < 2


def test_a_series_with_a_great_many_parts_is_refused():
    parts = "".join(
        f"BEGIN:VEVENT\r\nUID:x\r\nRECURRENCE-ID:2026010{1 + i % 9}T090000Z\r\n"
        "DTSTART:20260101T090000Z\r\nEND:VEVENT\r\n"
        for i in range(occurrences.MOST_PARTS + 1)
    )
    whole = event("FREQ=DAILY;COUNT=3").replace("END:VCALENDAR", parts + "END:VCALENDAR")
    with pytest.raises(EventError):
        occurrences.span(ical.parse(whole))


# ── QA-31, QA-95, QA-101: schedules ──────────────────────────────────────────


@pytest.mark.parametrize(
    "trigger",
    [
        {"repeat": "interval", "every": 10**15, "unit": "minutes"},
        {"repeat": "interval", "every": 10**9, "unit": "days"},
        {"repeat": "once", "at": "9999-12-31T23:59"},
        {"repeat": "once", "at": "0001-01-01T00:00"},
        {"repeat": "interval", "every": 1, "unit": "hours", "start": "0001-01-01T00:00"},
    ],
)
def test_a_schedule_out_of_range_is_refused_when_it_is_saved(tmp_path, trigger):
    with pytest.raises((Wrong, ValueError)):
        Trigger.model_validate({"kind": "schedule", **trigger})
    with app_client(tmp_path) as c:
        res = c.post(
            "/api/automations", json={"name": "Far", "triggers": [{"kind": "schedule", **trigger}]}
        )
        assert res.status_code == 400
        assert c.get("/api/automations").json()["automations"] == []


def test_a_stored_schedule_that_cant_be_worked_out_doesnt_stop_the_engine(tmp_path, monkeypatch):
    clock = Clock("2026-06-01T12:00")
    folder = tmp_path / "automations"
    folder.mkdir()
    for name in ("bad", "good"):
        doc = Automation(
            name=name, triggers=[Trigger(kind="schedule", repeat="cron", cron="0 * * * *")]
        )
        (folder / f"{name}.json").write_text(json.dumps({**doc.dump(), "name": name}))
    # A file from before the bounds, with an `every` the clock can't hold.
    stored = json.loads((folder / "bad.json").read_text())
    stored["triggers"][0] = {
        "id": "t",
        "kind": "schedule",
        "repeat": "interval",
        "every": 10**15,
        "unit": "minutes",
    }
    (folder / "bad.json").write_text(json.dumps(stored))
    s, _ = scheduler(tmp_path, clock)
    assert "bad" in s.broken and "good" in s.items
    # And one that validates but fails when worked out is set aside the same way.
    real = next_after

    def worse(t, after):
        if t.cron == "0 * * * *" and s.items["good"].triggers[0] is t:
            raise OverflowError("date value out of range")
        return real(t, after)

    monkeypatch.setattr("jig.automations.scheduler.next_after", worse)
    s.startup()
    assert "good" in s.broken and "good" not in s.items
    assert "can't be worked out" in str(s.broken["good"])


def stamp(when: datetime | None) -> float:
    assert when is not None
    return when.timestamp()


def test_a_schedule_in_the_repeated_hour_of_a_fall_back_still_finds_its_next_time():
    """QA-95: 01:05 EST on the night the clocks go back, after 01:00 EDT has passed once."""
    t = Trigger(kind="schedule", repeat="cron", cron="*/12 * * * *", timezone="America/Toronto")
    after = at("2026-11-01T06:05:00+00:00")  # 01:05 EST, the second 01:05
    assert stamp(next_after(t, after)) == at("2026-11-01T06:12:00+00:00").timestamp()
    d = Trigger(
        kind="schedule", repeat="days", days=[6], times=["01:30"], timezone="America/Toronto"
    )
    assert (
        stamp(next_after(d, at("2026-11-01T05:40:00+00:00")))
        == at("2026-11-01T06:30:00+00:00").timestamp()
    )


def test_a_clock_set_back_brings_schedules_forward_again(tmp_path):
    clock = Clock("2026-06-01T12:00")
    s, fired = scheduler(tmp_path, clock)
    s.put(
        Automation(
            id="a",
            name="Hourly",
            triggers=[Trigger(id="t", kind="schedule", repeat="cron", cron="0 * * * *")],
        )
    )
    soon = s.next_due("a", "t")
    assert soon is not None
    assert soon == at("2026-06-01T13:00").timestamp()
    # The engine started with the clock a year ahead, and worked the time out then.
    s.state["a"]["triggers"]["t"]["next"] = soon + 365 * 86400
    s.tick()
    assert s.next_due("a", "t") == soon + 365 * 86400  # nothing says it's wrong yet
    s.last_seen = clock.now + 10000  # the clock was later when last looked at
    s.tick()
    assert s.next_due("a", "t") == soon
    # And after a restart, one stored beyond its next time is brought forward at start-up.
    s.state["a"]["triggers"]["t"]["next"] = soon + 365 * 86400
    s.save_state()
    again, _ = scheduler(tmp_path, clock)
    again.startup()
    assert again.next_due("a", "t") == soon
    clock.now = soon + 1
    again.tick()
    assert fired == [] and again.next_due("a", "t") == soon + 3600


# ── QA-32: a slow Query ──────────────────────────────────────────────────────


def test_a_slow_query_is_stopped_and_the_database_goes_on(tmp_path, monkeypatch):
    from test_database import add
    from test_database import app_client as db_client

    from jig.database import records
    from jig.database.names import DatabaseError

    monkeypatch.setattr(records, "QUERY_SECONDS", 1)
    with db_client(tmp_path) as c:
        add(c, "notes", {"text": "kept"})
        ops = state(c).ops
        assert c.portal is not None
        started = time.monotonic()
        with pytest.raises(DatabaseError, match="took longer than 1 seconds"):
            c.portal.call(ops.database.query, "RETURN sleep(30s)")
        assert time.monotonic() - started < 25
        assert (
            c.portal.call(ops.database.query, "SELECT * FROM notes")[0]["result"][0]["text"]
            == "kept"
        )


# ── QA-33: automations that start themselves ─────────────────────────────────


def test_an_automation_run_by_its_own_run_is_refused(tmp_path):
    with app_client(tmp_path) as c:
        key = save(c, "dbl", "Doubler", doubler())
        a = c.post(
            "/api/automations", json={"name": "A", "enabled": False, "run": {"workflow": key}}
        ).json()
        b = c.post(
            "/api/automations", json={"name": "B", "enabled": False, "run": {"workflow": key}}
        ).json()
        ops = state(c).ops
        first = c.post(f"/api/automations/{a['id']}/run").json()["run"]
        wait_done(c, first)
        refused = c.post(f"/api/automations/{a['id']}/run")  # from the editor: fine
        assert refused.status_code == 200
        with pytest.raises(Invalid, match="would start a run of itself"):
            ops.run_automation(a["id"], {"kind": "run", "run": first})
        # B started by A's run, then A by B's: a chain that comes back.
        via_a = ops.run_automation(b["id"], {"kind": "run", "run": first})["run"]
        assert ops.runs.get(via_a).source["via"] == first
        with pytest.raises(Invalid, match="would start a run of itself"):
            ops.run_automation(a["id"], {"kind": "run", "run": via_a})
        task = c.post("/api/tasks", json={"title": "T"}).json()
        assert task["id"]


def test_disabling_an_automation_stops_its_runs(tmp_path):
    with app_client(tmp_path) as c:
        slow = group(
            [IN, node("w", "logic.wait_for", values={"wait": "duration", "duration": 60}), OUT],
            [link("w", "value", "out", "r")],
            outputs=[sock("r", "string", "R")],
        )
        key = save(c, "slow", "Slow", slow)
        a = c.post("/api/automations", json={"name": "Slow", "run": {"workflow": key}}).json()
        run = c.post(f"/api/automations/{a['id']}/run").json()["run"]
        assert run
        off = c.patch(f"/api/automations/{a['id']}", json={"enabled": False})
        assert off.status_code == 200
        done = wait_done(c, run)
        assert done["status"] == "cancelled"


# ── QA-98: a cap on runs a minute ────────────────────────────────────────────


def test_an_automation_that_starts_too_many_runs_is_paused_and_says_so(tmp_path):
    from jig.operations.automation import MOST_RUNS_PER_MINUTE

    with app_client(tmp_path) as c:
        key = save(c, "dbl", "Doubler", doubler())
        a = c.post(
            "/api/automations", json={"name": "Busy", "overlap": "queue", "run": {"workflow": key}}
        ).json()
        ops = state(c).ops
        manual = Trigger(id="t", kind="startup")
        a_ = ops.automations.get(a["id"])

        async def fire() -> dict:
            return ops.fire_automation(a_, manual, {})

        assert c.portal is not None
        results = [c.portal.call(fire) for _ in range(MOST_RUNS_PER_MINUTE)]
        assert all(r.get("run") for r in results)
        stopped = c.portal.call(fire)
        assert stopped["run"] is None and "paused" in stopped["error"]
        info = c.get(f"/api/automations/{a['id']}").json()
        assert info["enabled"] is False
        assert info["last"]["status"] == "failed" and "loop" in info["last"]["error"]
        said = [e for e in state(c).log.entries if "was paused" in e["message"]]
        assert said and said[0]["level"] == "error" and said[0]["notify"] is True


# ── QA-36: a reply landing while chats' notices are listed ───────────────────


def test_chat_notices_survive_a_reply_landing_while_they_are_listed(tmp_path, monkeypatch):
    from test_agents import client

    with client(tmp_path) as c:
        ops = state(c).ops
        ops.notices.chats = {"a": {"count": 1, "at": 1.0}, "b": {"count": 2, "at": 2.0}}

        async def get(cid):
            ops.notices.chats.setdefault("late", {"count": 1, "at": 3.0})  # a reply lands
            return None

        monkeypatch.setattr(ops.chats, "get", get)
        assert c.portal is not None
        assert c.portal.call(ops._chat_notices) == []  # none of them is a chat any more


# ── QA-98: mail answering mail ───────────────────────────────────────────────


def test_mail_from_a_machine_or_from_the_account_itself_starts_no_run():
    from jig.mail import arrivals

    def head(**h):
        return [{"name": k.replace("_", "-"), "value": v} for k, v in h.items()]

    assert arrivals.automatic(head(Auto_Submitted="auto-replied")) is not None
    assert arrivals.automatic(head(Auto_Submitted="auto-generated; x=y")) is not None
    assert arrivals.automatic(head(Precedence="Bulk")) is not None
    assert arrivals.automatic(head(Auto_Submitted="no", Precedence="first-class")) is None
    assert arrivals.automatic(head(Subject="hi")) is None
    row = {"from": [{"name": "Me", "address": "Me@Example.com"}]}
    assert arrivals.own(row, "me@example.com") and not arrivals.own(row, "you@example.com")
    assert not arrivals.own(row, "")


def test_mail_sent_by_a_run_or_an_agent_says_it_was_made_by_a_machine(tmp_path):
    from email.message import EmailMessage

    from test_agents import client

    def made() -> EmailMessage:
        m = EmailMessage()
        m["Subject"] = "Hi"
        return m

    with client(tmp_path) as c:
        ops = state(c).ops
        for cause, replied, want in (
            ({"kind": "run", "run": "r"}, None, "auto-generated"),
            ({"kind": "chat"}, {"ref": "x"}, "auto-replied"),
            ({"kind": "user"}, None, None),
            (None, None, None),
        ):
            m = made()
            ops._mark_automatic(m, replied, cause)
            assert m["Auto-Submitted"] == want


def test_a_task_run_by_its_own_run_is_refused(tmp_path):
    """QA-33: Run Task from a run the same task started (or one it started through a chain)."""
    with app_client(tmp_path) as c:
        key = save(c, "dbl", "Doubler", doubler())
        made = c.post("/api/tasks", json={"title": "T", "run": {"workflow": key}})
        assert made.status_code == 200, made.text
        task = made.json()
        ops = state(c).ops
        started = c.post(f"/api/tasks/{task['id']}/run").json()["run"]
        assert started
        wait_done(c, started)
        with pytest.raises(Invalid, match="would start a run of itself"):
            ops.run_task(task["id"], {"kind": "run", "run": started})
