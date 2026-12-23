"""Schedules and start-up triggers, and the `Scheduler` (docs/automation/automations.md), on a clock
the tests move."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest

from jig.automations import (
    Automation,
    Cron,
    Scheduler,
    Trigger,
    describe,
    next_after,
    sentence,
    summary,
)


def words(t, names=None) -> str:
    """A trigger in words, as its English reads."""
    return str(describe(t, names))


def at(text: str) -> datetime:
    return datetime.fromisoformat(text).astimezone(UTC)


class Clock:
    def __init__(self, text: str):
        self.now = at(text).timestamp()

    def __call__(self) -> float:
        return self.now


def scheduler(tmp_path, clock: Clock) -> tuple[Scheduler, list]:
    fired: list = []
    missed: list = []
    s = Scheduler(
        tmp_path / "automations",
        tmp_path / "state.json",
        lambda a, t, e: fired.append((a.name, t.kind, e)),
        clock=clock,
        on_missed=lambda a, t, due: missed.append(a.name),
    )
    s.missed_list = missed  # type: ignore[attr-defined]
    return s, fired


def test_cron_expressions():
    c = Cron("*/15 9-17 * * mon-fri")
    assert c.next_after(datetime(2026, 10, 9, 17, 50)) == datetime(2026, 10, 12, 9, 0)  # Fri → Mon
    assert Cron("@daily").next_after(datetime(2026, 1, 1, 0, 0)) == datetime(2026, 1, 2, 0, 0)
    # Both day fields restricted: either matches, as in cron.
    c = Cron("0 0 13 * 5")
    assert c.next_after(datetime(2026, 10, 5)) == datetime(2026, 10, 9)  # a Friday first
    assert Cron("0 0 30 2 *").next_after(datetime(2026, 1, 1)) is None
    # A day field starting with * isn't restricted, as in Vixie cron: Mondays only, not every day.
    assert Cron("0 0 */1 * 1").next_after(datetime(2026, 10, 6)) == datetime(2026, 10, 12)
    for bad in ("* * *", "61 * * * *", "* * * * 9", "5-1 * * * *", "１ * * * *", "٣ * * * *"):
        with pytest.raises(ValueError):
            Cron(bad)
    for bad in ("*/ * * * *", "0 0 1/ * *"):
        with pytest.raises(ValueError):
            Cron(bad)


def test_a_schedule_out_of_range_says_which_trigger():
    # QA-131: "triggers.0: 61 is out of range…", Pydantic's place for it.
    from pydantic import ValidationError

    from jig.automations import validation_message

    for trigger, said in (
        ({"repeat": "cron", "cron": "61 * * * *"}, "triggers › 1: 61 is out of range for a minute"),
        ({"repeat": "days", "timezone": "Mars/Base"}, "triggers › 1 › timezone: “Mars/Base”"),
    ):
        doc = {"id": "a", "name": "A", "triggers": [trigger], "target": {"workflow": "x"}}
        with pytest.raises(ValidationError) as e:
            Automation.model_validate(doc)
        assert str(validation_message(e.value)).startswith(said)


def test_where_an_error_is_names_fields_as_the_document_has_them():
    # H167 review: no English made from a field's name ("Statuse 1", "Addresse 3").
    from jig.automations.documents import _where

    assert _where(("statuses", 0, "name")) == "statuses › 1 › name"
    assert _where(("addresses", 2)) == "addresses › 3"
    assert _where(("id",)) == "id"
    assert _where(("triggers", "function-after[check()]", 0)) == "triggers › 1"


def test_schedules_follow_their_time_zone_across_clock_changes():
    t = Trigger(repeat="days", days=list(range(7)), times=["08:00"], timezone="Europe/London")
    # London leaves summer time on 25 October 2026: still 08:00 there, an hour later in UTC.
    assert next_after(t, at("2026-10-24T12:00+00:00")) == at("2026-10-25T08:00+00:00")
    assert next_after(t, at("2026-10-23T12:00+00:00")) == at("2026-10-24T07:00+00:00")
    every = Trigger(
        repeat="interval", every=1, unit="days", start="2026-10-20T08:00", timezone="Europe/London"
    )
    assert next_after(every, at("2026-10-24T12:00+00:00")) == at("2026-10-25T08:00+00:00")
    hourly = Trigger(repeat="interval", every=90, unit="minutes", start="2026-10-05T00:00")
    first = next_after(hourly, at("2026-10-05T00:00:00+00:00").replace(year=2027))
    assert first is not None and first.minute in (0, 30)


def test_a_time_skipped_by_spring_forward_runs_as_far_past_the_change():
    """Toronto's clocks go from 02:00 to 03:00 on 14 March 2027: 02:30 is read on the offset from
    before the change (UTC-5), the instant 03:30 names after it, as iCalendar has it, whichever
    kind of schedule names it (docs/automation/triggers.md#shape)."""
    zone = "America/Toronto"
    before = at("2027-03-14T00:00-05:00")
    for t in (
        Trigger(repeat="once", at="2027-03-14T02:30", timezone=zone),
        Trigger(repeat="days", days=[6], times=["02:30"], timezone=zone),
        Trigger(repeat="cron", cron="30 2 * * *", timezone=zone),
        Trigger(repeat="interval", every=1, unit="days", start="2027-03-10T02:30", timezone=zone),
    ):
        assert next_after(t, before) == at("2027-03-14T03:30-04:00"), t.repeat
    on_the_hour = Trigger(repeat="days", days=[6], times=["02:00"], timezone=zone)
    assert next_after(on_the_hour, before) == at("2027-03-14T03:00-04:00")


def test_hourly_intervals_count_elapsed_time_across_clock_changes():
    """An interval in hours that started before a clock change is due an hour apart, after the
    time asked, never at a wall-clock time that's already gone (that made the scheduler mark the
    same time missed over and over)."""
    hourly = Trigger(
        repeat="interval",
        every=1,
        unit="hours",
        start="2026-01-01T00:00",
        timezone="America/Toronto",
    )
    # Toronto is on summer time (UTC-4) in October and wasn't (UTC-5) on 1 January.
    now = at("2026-10-05T17:52+00:00")  # 13:52 there
    due = next_after(hourly, now)
    assert due is not None and due > now
    assert due == at("2026-10-05T18:00+00:00")
    assert next_after(hourly, due) == at("2026-10-05T19:00+00:00")


def test_once_fires_once():
    t = Trigger(repeat="once", at="2026-10-06T08:00", timezone="UTC")
    assert next_after(t, at("2026-10-06T07:00+00:00")) == at("2026-10-06T08:00+00:00")
    assert next_after(t, at("2026-10-06T08:00+00:00")) is None


def test_triggers_in_words():
    weekdays = Trigger(repeat="days", days=[0, 1, 2, 3, 4], times=["08:00"])
    a = Automation(name="Morning", triggers=[weekdays, Trigger(kind="startup")])
    assert sentence(summary(a)) == "Weekdays at 08:00 and at start-up"
    # Each part a message of its own, translated in its place.
    assert describe(weekdays).said() == {
        "id": "weekdays at {times}",
        "values": {"times": {"list": [{"time": "08:00"}], "or": False}},
    }
    assert words(Trigger(repeat="interval", every=1, unit="hours")) == "every hour"
    assert words(Trigger(repeat="days", days=[5, 6], times=["09:00", "18:00"])) == (
        "weekends at 09:00 and 18:00"
    )
    assert sentence(summary(Automation())) == "Only when run by hand"
    # Says which is missing, not both, when only one is.
    assert words(Trigger(repeat="days", days=[0], times=[])) == "never (no times)"
    assert words(Trigger(repeat="days", days=[], times=["08:00"])) == "never (no days)"
    assert words(Trigger(repeat="days", days=[], times=[])) == "never (no days or times)"


def test_bad_triggers_are_refused():
    for bad in (
        {"repeat": "cron", "cron": "nope"},
        {"repeat": "days", "times": ["25:00"]},
        {"repeat": "once"},
        {"timezone": "Mars/Olympus"},
    ):
        with pytest.raises(ValueError):
            Trigger.model_validate(bad)


def test_schedules_fire_when_due_and_move_on(tmp_path):
    clock = Clock("2026-10-05T07:59:00+00:00")
    s, fired = scheduler(tmp_path, clock)
    t = Trigger(repeat="days", days=list(range(7)), times=["08:00"], timezone="UTC")
    s.put(Automation(name="Daily", triggers=[t]))
    assert s.tick() <= 60 and fired == []
    clock.now += 60
    s.tick()
    assert [f[:2] for f in fired] == [("Daily", "schedule")]
    assert fired[0][2]["scheduled"].startswith("2026-10-05")
    s.tick()  # not again
    assert len(fired) == 1
    a_id = next(iter(s.items))
    assert s.next_due(a_id, t.id) == at("2026-10-06T08:00+00:00").timestamp()


def test_disabled_automations_dont_fire_and_enabling_starts_from_now(tmp_path):
    clock = Clock("2026-10-05T07:00:00+00:00")
    s, fired = scheduler(tmp_path, clock)
    t = Trigger(repeat="days", days=list(range(7)), times=["08:00"], timezone="UTC")
    a = Automation(name="Off", enabled=False, triggers=[t])
    s.put(a)
    clock.now += 2 * 3600
    s.tick()
    assert fired == []
    s.put(a.model_copy(update={"enabled": True}))
    s.tick()
    assert fired == []  # 08:00 has passed; the next is tomorrow's
    assert s.next_due(a.id, t.id) == at("2026-10-06T08:00+00:00").timestamp()


def test_start_up_triggers_and_missed_schedules_after_a_restart(tmp_path):
    clock = Clock("2026-10-05T07:00:00+00:00")
    s, _ = scheduler(tmp_path, clock)
    daily = Trigger(repeat="days", days=list(range(7)), times=["08:00"], timezone="UTC")
    catch_up = daily.model_copy(update={"id": "c", "missed": "run_once"})
    s.put(Automation(id="skip", name="Skips", triggers=[daily]))
    s.put(Automation(id="once", name="Catches up", triggers=[catch_up]))
    s.put(Automation(id="boot", name="Boot", triggers=[Trigger(kind="startup")]))
    # The engine stops, and starts again three days later.
    clock.now += 3 * 86400
    again, fired = scheduler(tmp_path, clock)
    again.startup()
    assert sorted(f[0] for f in fired) == ["Boot", "Catches up"]  # once, not three times
    assert again.missed_list == ["Skips"]  # type: ignore[attr-defined]
    fired.clear()
    again.tick()
    assert fired == []


def test_history_is_kept_and_updated_by_run(tmp_path):
    clock = Clock("2026-10-05T07:00:00+00:00")
    s, _ = scheduler(tmp_path, clock)
    s.put(Automation(id="h", name="H"))
    s.record("h", {"run": "r1", "status": "queued"})
    s.record("h", {"run": "r1", "status": "succeeded"})
    s.record("h", {"status": "skipped"})
    assert [e["status"] for e in s.history("h")] == ["skipped", "succeeded"]
    s.delete("h")
    assert s.history("h") == []


def test_the_loop_wakes_for_changes_and_fires_when_due(tmp_path):
    clock = Clock("2026-10-05T07:59:00+00:00")

    async def go():
        s, fired = scheduler(tmp_path, clock)
        t = Trigger(repeat="once", at="2026-10-05T08:00", timezone="UTC")
        s.start()
        await asyncio.sleep(0.01)
        s.put(Automation(name="Soon", triggers=[t]))  # wakes the loop
        clock.now += 61
        s.wake.set()
        await asyncio.sleep(0.05)
        await s.stop()
        return fired

    assert [f[0] for f in asyncio.run(go())] == ["Soon"]


def test_start_up_and_a_tick_write_the_state_once(tmp_path, monkeypatch):
    """Start-up with thousands of automations rewrote the state file for each (QA-156): it's
    written once for all of them, and once by a tick that moves many schedules on."""
    from jig.automations import scheduler as module

    clock = Clock("2026-10-05T07:59:00+00:00")
    s, fired = scheduler(tmp_path, clock)
    t = Trigger(repeat="days", days=list(range(7)), times=["08:00"], timezone="UTC")
    for i in range(50):
        s.put(Automation(name=f"A{i}", triggers=[t.model_copy(), Trigger(kind="startup")]))
    s.state.clear()  # as though they were made while it was down
    writes: list[int] = []
    real = module.write_json
    monkeypatch.setattr(module, "write_json", lambda *a: (writes.append(1), real(*a)))
    s.startup()
    assert len(writes) == 1 and len(fired) == 50
    assert all(s.next_due(a, t.id) for a in s.items)
    clock.now += 60
    s.tick()
    assert len(writes) == 2 and len(fired) == 100
