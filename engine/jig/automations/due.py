"""When a trigger is next due; what it says in words is `words.py`."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from datetime import time as clock_time
from typing import Any

from .cron import Cron, zone
from .documents import Trigger, _clock, _local

# How many matches of a cron expression are looked at past `after` (the matches in the repeated
# hour of a clock change, at most an hour of them, come before the next real one).
MOST_LOOKS = 200
# How many coming run times a trigger lists.
UPCOMING = 5
# ── When triggers are due ────────────────────────────────────────────────────


def _at(day: date, at: clock_time, tz: Any) -> datetime:
    """A wall-clock time in `tz` as an instant. A time skipped by a clock change is read on the
    offset from before it, as iCalendar does, so it lands as far past the change as it was into
    the gap (02:30 where clocks go from 02:00 to 03:00 is 03:30); a repeated one is its first
    occurrence."""
    local = datetime.combine(day, at, tzinfo=tz)
    return local.astimezone(UTC).astimezone(tz)


def _first_after(day: date, at: clock_time, tz: Any, after: datetime) -> datetime | None:
    """The first instant after `after` that a wall-clock time falls on: the repeated hour of a
    clock change has the time twice, and a schedule worked out in its second pass must find
    that one, not the first, which is already past."""
    wall = datetime.combine(day, at)
    first = _at(day, at, tz)
    if first > after:
        return first
    again = wall.replace(tzinfo=tz, fold=1).astimezone(UTC).astimezone(tz)
    if again.replace(tzinfo=None) == wall and again > after:
        return again
    return None


def next_after(t: Trigger, after: datetime) -> datetime | None:
    """When a schedule is next due after `after` (an aware time), or None if never again."""
    if t.kind != "schedule":
        return None
    tz = zone(t.timezone)
    local = after.astimezone(tz)
    if t.repeat == "once":
        when = _local(t.at or "")
        return _first_after(when.date(), when.time(), tz, after)
    if t.repeat == "interval":
        start_local = _local(t.start) if t.start else local.replace(tzinfo=None, second=0)
        start = _at(start_local.date(), start_local.time(), tz)
        if start > after:
            return start
        if t.unit == "days":
            # Calendar days at the start's time of day, so clock changes don't shift it.
            k = (local.date() - start_local.date()).days // t.every
            for n in (k, k + 1, k + 2):
                day = start_local.date() + timedelta(days=n * t.every)
                due = _first_after(day, start_local.time(), tz, after)
                if due:
                    return due
            return None
        # Minutes and hours are elapsed time: counted in UTC, since adding to a local time adds
        # to its wall clock, which a clock change in between would shift by an hour.
        step = t.every * (60 if t.unit == "minutes" else 3600)
        origin = start.astimezone(UTC)
        k = int((after - origin).total_seconds() // step) + 1
        return (origin + timedelta(seconds=k * step)).astimezone(tz)
    if t.repeat == "days":
        if not t.days or not t.times:
            return None
        times = [_clock(x) for x in t.times]
        for n in range(8):
            day = local.date() + timedelta(days=n)
            if day.weekday() not in t.days:
                continue
            for at in times:
                due = _first_after(day, at, tz, after)
                if due:
                    return due
        return None
    cron = Cron(t.cron)
    wall = local.replace(tzinfo=None)
    for _ in range(MOST_LOOKS):  # a clock change can put matches at or before `after`
        found = cron.next_after(wall)
        if found is None:
            return None
        due = _first_after(found.date(), found.time(), tz, after)
        if due:
            return due
        wall = found
    return None


def upcoming(t: Trigger, after: datetime, count: int = UPCOMING) -> list[datetime]:
    out: list[datetime] = []
    at = after
    while len(out) < count:
        due = next_after(t, at)
        if due is None:
            break
        out.append(due)
        at = due
    return out
