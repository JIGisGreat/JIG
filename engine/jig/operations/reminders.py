"""Reminders and Calendar event triggers (docs/communication/calendar/reminders.md#reminders,
#the-event-trigger), fired in the engine whether or not a window is open.

The loop plans what's due in the next hour (`calendar.moments`), from the events and occurrences
around it, again whenever a calendar, an event or an automation changes, and fires each moment as
its time comes: a reminder as a toast in every window and an entry in Info, a trigger as its
automation's run. When it last looked is kept in `calendar-state.json`, so what passed while the
engine was down is found at start-up: a reminder shown once if its event hasn't ended, a trigger
skipped or run once, as its `missed` says. A moment more than two minutes late while the engine
runs (a suspended laptop) counts as missed too, as a schedule's does."""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from functools import cached_property
from typing import Any

from .. import automations
from ..calendar import moments, times
from ..calendar.calendars import MOST_REMINDER
from ..calendar.moments import Moment
from ..storage import read_json, write_json
from .base import Invalid, NotFound, OperationsBase, Unavailable

# How far ahead each plan reaches, in seconds.
LOOKAHEAD = 3600.0
# The loop looks again at least this often, so a changed clock is noticed.
MAX_SLEEP = 30.0
# How far back missed ones are looked for at start-up: a week.
LOOKBACK = 7 * 86400.0
# How far a moment is from its event at most (a reminder four weeks before it), in seconds.
REACH = MOST_REMINDER * 60.0
# Changes that change what's planned; an automation's runs don't.
PLANNED = ("calendars", "calendar_events", "automations", "reset", "*")


@dataclass
class Watch:
    """The loop's state: when it last looked, what's planned until when, and whether a change
    means planning again."""

    checked: float | None = None
    plan: list[Moment] = field(default_factory=list)
    until: float = 0.0
    stale: bool = True
    wake: asyncio.Event | None = None
    clock: Callable[[], float] = time.time
    # One look at a time, so nothing fires twice.
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class ReminderOps(OperationsBase):
    @cached_property
    def watch(self) -> Watch:
        w = Watch()

        def heard(event: dict[str, Any]) -> None:
            if event.get("what") in PLANNED and event.get("action") != "ran":
                w.stale = True
                if w.wake is not None:
                    w.wake.set()

        self.listeners.add(heard)
        return w

    async def watch_calendars(self) -> None:
        """Fire reminders and Calendar event triggers as they come, for as long as the engine
        runs; the first look finds what passed while it was down."""
        w = self.watch
        w.wake = asyncio.Event()
        while True:
            w.wake.clear()
            wait = await self.calendar_tick()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(w.wake.wait(), wait)

    async def calendar_tick(self) -> float:
        """Fire what's come due since the last look; returns how long to wait before the next."""
        async with self.watch.lock:
            return await self._calendar_look()

    async def _calendar_look(self) -> float:
        w = self.watch
        now = w.clock()
        if w.checked is None:
            saved = read_json(self.paths.calendar_state).get("checked")
            w.checked = max(float(saved), now - LOOKBACK) if saved else now
        if w.stale or now >= w.until:
            try:
                w.plan = await self._planned(w.checked, now + LOOKAHEAD)
            except (Invalid, NotFound, Unavailable, OSError):
                return MAX_SLEEP  # the database isn't ready: what's due waits for it
            w.until, w.stale = now + LOOKAHEAD, False
        due = [m for m in w.plan if w.checked < m.at <= now]
        w.checked = now
        w.plan = [m for m in w.plan if m.at > now]
        # A full disk costs telling missed ones apart after a restart, not the reminders.
        with contextlib.suppress(OSError):
            write_json(self.paths.calendar_state, {"checked": now})
        if due:
            self._moments_due(due, now)
        wait = w.plan[0].at - now if w.plan else MAX_SLEEP
        return max(0.05, min(wait, MAX_SLEEP, w.until - now))

    async def _planned(self, lo: float, hi: float) -> list[Moment]:
        """The reminders and triggers' times after `lo` and by `hi`, by when they are."""
        here = {c.id for c in self.calendars.items.values() if c.remind_here}
        triggers = [
            (a, t)
            for a in self.automations.items.values()
            if a.enabled
            for t in a.triggers
            if t.kind == "calendar_event"
        ]
        if not here and not triggers:
            return []
        tz = times.local()
        start, end = datetime.fromtimestamp(lo - REACH, tz), datetime.fromtimestamp(hi + REACH, tz)
        with self._db():
            rows = await self.events.between(list(self.calendars.items), start, end)
        # Each event's occurrences are worked out only as far as its reminders and the triggers
        # reach, not the four weeks a reminder may: a daily event's are a few, not dozens.
        back = max([t.offset * 60 for _, t in triggers] + [0])
        ahead = max([-t.offset * 60 for _, t in triggers] + [0])
        reaches: dict[float, list[dict[str, Any]]] = {}
        for row in rows:
            minutes = (row["data"].get("reminders") or [0]) if row["calendar"] in here else [0]
            reaches.setdefault(max(ahead, max(minutes) * 60), []).append(row)
        events = []
        for reach, some in reaches.items():
            a, b = datetime.fromtimestamp(lo - back, tz), datetime.fromtimestamp(hi + reach, tz)
            events += await self._expanded(some, a, b)
        found = moments.reminders(events, here) + moments.triggered(events, triggers)
        return sorted((m for m in found if lo < m.at <= hi), key=lambda m: m.at)

    def _moments_due(self, due: list[Moment], now: float) -> None:
        late = [m for m in due if now - m.at > automations.GRACE_SECONDS]
        for m in due:
            if now - m.at > automations.GRACE_SECONDS:
                continue
            if m.kind == "reminder":
                self._remind(m.event, now)
            else:
                self._fire_calendar(m, now)
        # Missed: a reminder once for each occurrence that hasn't ended, and a trigger once,
        # however many times it was missed, the latest's event data, or skipped.
        reminded: set[str] = set()
        last: dict[tuple[str, str], Moment] = {}
        for m in late:
            if m.kind == "reminder":
                if m.event["id"] not in reminded and moments.bounds(m.event)[1] > now:
                    reminded.add(m.event["id"])
                    self._remind(m.event, now, missed=True)
            else:
                last[(m.automation, m.trigger)] = m
        for m in last.values():
            found = self._calendar_trigger(m)
            if found is None:
                continue
            if found[1].missed == "run_once":
                self._fire_calendar(m, now)
            else:
                self.missed_schedule(*found, m.at, m.event["id"])

    def _calendar_trigger(self, m: Moment) -> tuple[automations.Automation, Any] | None:
        a = self.automations.get(m.automation)
        if a is None or not a.enabled:
            return None
        t = next((t for t in a.triggers if t.id == m.trigger), None)
        return (a, t) if t is not None else None

    def _fire_calendar(self, m: Moment, now: float) -> None:
        found = self._calendar_trigger(m)
        if found is not None:
            # An event from a server whose words aren't the user's is read from outside
            # (docs/architecture/safeguards/untrusted-content.md#what-counts-as-outside).
            e = m.event
            organizer = str((e.get("organizer") or {}).get("email") or "")
            check = {"calendar": e["calendar"], "organizer": organizer}
            outside = [{"kind": "event", "title": e["title"]}] if self._event_outside(check) else []
            more = {"outside": outside} if outside else {}
            self.automations.fire_safely(*found, moments.event_data(e), **more)

    def _remind(self, e: dict[str, Any], now: float, missed: bool = False) -> None:
        """A reminder: a toast in every window, with Open, an entry in Info, and one in the
        tray (`notifications.py`)."""
        start = moments.bounds(e)[0]
        local = datetime.fromtimestamp(start, times.local())
        today = datetime.fromtimestamp(now, times.local()).date()
        days = (local.date() - today).days
        if e["all_day"]:
            when = (
                "is today"
                if days <= 0
                else "is tomorrow"
                if days == 1
                else f"is on {local:%a %-d %b}"
            )
        else:
            day = "" if days == 0 else "tomorrow " if days == 1 else f"on {local:%a %-d %b} "
            verb = "started" if start <= now - 60 else "starts"
            when = "starts now" if 0 <= start - now < 60 else f"{verb} {day}at {local:%H:%M}"
        self.notice_reminder(e, missed)
        self.log.info(
            f"“{e['title'] or 'Untitled'}” {when}",
            notify=True,
            reminder={
                "event": e["id"],
                "title": e["title"],
                "calendar": e["calendar"],
                "start": e["start"],
                "start_at": None if e["all_day"] else e["start_at"],
                "all_day": e["all_day"],
                "location": e["location"],
                "missed": missed,
            },
        )
