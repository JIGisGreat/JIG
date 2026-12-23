"""Repeating events' occurrences (docs/communication/calendar.md#events), worked out with
`recurring-ical-events` for the dates asked and never stored one by one, so *every day, forever*
costs nothing. An occurrence's id is its event's and its start as first planned (its
RECURRENCE-ID), `<id>@2026-11-09T09:00`."""

from __future__ import annotations

from datetime import datetime
from itertools import islice
from typing import Any

import icalendar
import recurring_ical_events

from . import times
from .ical import EventError, changed_ones, end_of, master, start_of
from .times import DAY, When

# When a rule without an end finishes, for the index of when events happen.
FOREVER = 1e15
# The most occurrences counted to find a rule's last; one with more is taken as endless.
MOST = 20_000
# The most VEVENTs one event's iCalendar may hold (a series and its changed occurrences).
MOST_PARTS = 500
# Rules by seconds or minutes can't be listed for any range worth looking at.
TOO_OFTEN = ("SECONDLY", "MINUTELY")


def occurrence_id(event_id: str, planned: When) -> str:
    return f"{event_id}@{times.text(planned)}"


def split_id(ref: str) -> tuple[str, str | None]:
    """An event's id and, for an occurrence, its planned start as written. A UID may hold `@`
    itself (`abc@google.com`), so only a date or time after the last one is an occurrence's."""
    head, sep, tail = ref.strip().rpartition("@")
    if sep and head and times.WHEN.fullmatch(tail):
        return head, tail
    return ref.strip(), None


def repeats(cal: icalendar.Calendar) -> bool:
    m = master(cal)
    return m.get("rrule") is not None or m.get("rdate") is not None


def _endless(m: icalendar.Component) -> bool:
    rules = m.get("rrule")
    for r in rules if isinstance(rules, list) else [rules] if rules is not None else []:
        if not r.get("COUNT") and not r.get("UNTIL"):
            return True
    return False


def _rules(m: icalendar.Component) -> list[Any]:
    rules = m.get("rrule")
    return rules if isinstance(rules, list) else [rules] if rules is not None else []


def problem(cal: icalendar.Calendar) -> str | None:
    """Why a repeating event can't be expanded safely, or None: a rule that never moves on
    (INTERVAL=0), one by seconds or minutes, or a series with a great many parts. Such a rule
    would loop for ever or fill the memory when its occurrences are listed."""
    if sum(1 for c in cal.subcomponents if c.name == "VEVENT") > MOST_PARTS:
        return f"it has more than {MOST_PARTS} parts"
    try:
        return rule_problem(master(cal))
    except ValueError as e:
        return str(e)


def rule_problem(m: icalendar.Component) -> str | None:
    """`problem` for one event's own rules."""
    try:
        for r in _rules(m):
            freq = [str(f).upper() for f in r.get("FREQ", [])]
            if any(f in TOO_OFTEN for f in freq):
                return "it repeats every second or minute"
            for n in r.get("INTERVAL", []):
                if int(n) < 1:
                    return "its INTERVAL isn't a whole number from 1"
    except (ValueError, TypeError, KeyError) as e:
        return str(e)
    return None


def check(cal: icalendar.Calendar) -> None:
    """Refuse an event whose repeat can't be expanded safely (`problem`)."""
    why = problem(cal)
    if why:
        raise EventError("This event can't be kept: {why}", why=why)


def span(cal: icalendar.Calendar) -> tuple[float, float]:
    """When an event's first occurrence starts and its last ends, as timestamps, so a range of
    dates finds it in the database; FOREVER for a rule without an end."""
    m = master(cal)
    check(cal)
    begins, finishes = times.seconds(start_of(m)), times.seconds(end_of(m))
    for c in changed_ones(cal):
        begins = min(begins, times.seconds(start_of(c)))
        finishes = max(finishes, times.seconds(end_of(c)))
    if not repeats(cal):
        return begins, finishes
    if _endless(m) or any(int(r.get("COUNT", [0])[0]) > MOST for r in _rules(m)):
        return begins, FOREVER
    counted = 0
    for occ in islice(recurring_ical_events.of(cal).all(), MOST + 1):
        counted += 1
        finishes = max(finishes, times.seconds(end_of(occ)))
    return begins, FOREVER if counted > MOST else finishes


def between(cal: icalendar.Calendar, start: datetime, end: datetime) -> list[icalendar.Component]:
    """The occurrences that overlap a range, the changed ones as changed and those taken out
    (EXDATE) left out, each with its planned start as its RECURRENCE-ID. One that `problem`
    names (stored before it was refused) has none."""
    if problem(cal):
        return []
    return list(recurring_ical_events.of(cal).between(start, end))


def planned(occ: icalendar.Component) -> When:
    """An occurrence's start as first planned."""
    found = occ.get("recurrence-id")
    return occ.decoded("recurrence-id") if found is not None else start_of(occ)


def find(cal: icalendar.Calendar, written: str) -> icalendar.Component | None:
    """The occurrence whose planned start is written so, if the rule has one."""
    first = start_of(master(cal))
    try:
        when = times.same_kind(times.parse(written, None), first)
    except ValueError:
        return None
    lo = times.instant(when)
    for occ in between(cal, lo - DAY, lo + 2 * DAY):
        if times.text(times.same_kind(planned(occ), first)) == times.text(when):
            return occ
    # An occurrence moved to another day is found by when it was planned.
    for c in changed_ones(cal):
        if times.text(times.same_kind(planned(c), first)) == times.text(when):
            return c
    return None
