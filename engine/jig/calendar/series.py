"""Changing or deleting an occurrence of a repeating event, as Google Calendar asks
(docs/communication/calendar.md#events): **This event** (a RECURRENCE-ID of its own, or an
EXDATE), **This and following events** (the rule split in two at it) or **All events** (the
event itself, a time moved by as much as the occurrence was)."""

from __future__ import annotations

import copy
from datetime import datetime, timedelta
from itertools import islice
from typing import Any

import icalendar
import recurring_ical_events
from dateutil.rrule import rrulestr

from . import times
from .ical import (
    apply,
    changed_ones,
    end_of,
    master,
    new_event,
    start_of,
    touched,
    wrapped,
)
from .occurrences import MOST, check, planned, rule_problem
from .times import DAY, When

WHICH = ("this", "following", "all")
# What an occurrence changed on its own doesn't take from its event.
SERIES_ONLY = ("rrule", "rdate", "exdate", "recurrence-id", "uid", "created", "sequence")


def _same(a: When, b: When) -> bool:
    return times.text(times.same_kind(a, b)) == times.text(b)


def _recurrence(planned_at: When, first: When) -> When:
    return times.same_kind(planned_at, first)


def change_this(
    cal: icalendar.Calendar, occ: icalendar.Component, changes: dict[str, Any], zone: str
) -> icalendar.Calendar:
    """One occurrence changed on its own: its VEVENT with the RECURRENCE-ID, made from the
    event's when it hasn't one yet."""
    m = master(cal)
    rid = _recurrence(planned(occ), start_of(m))
    own = next((c for c in changed_ones(cal) if _same(c.decoded("recurrence-id"), rid)), None)
    if own is None:
        own = icalendar.Event()
        for k, v in m.property_items(recursive=False):
            if k.lower() not in (*SERIES_ONLY, "begin", "end", "dtstart", "dtend", "duration"):
                own.add(k, v, encode=False)
        for sub in m.subcomponents:
            own.add_component(copy.deepcopy(sub))
        own.add("uid", m.get("uid"))
        own.add("recurrence-id", rid)
        own.add("dtstart", start_of(occ))
        own.add("dtend", end_of(occ))
        if m.get("sequence") is not None:
            own.add("sequence", int(m.get("sequence")))
        cal.add_component(own)
    apply(own, changes, zone)
    touched(own)
    return cal


def delete_this(cal: icalendar.Calendar, occ: icalendar.Component) -> icalendar.Calendar:
    """One occurrence taken out: an EXDATE, and its own VEVENT gone if it had one."""
    m = master(cal)
    rid = _recurrence(planned(occ), start_of(m))
    cal.subcomponents = [
        c
        for c in cal.subcomponents
        if not (c.name == "VEVENT" and c.get("recurrence-id") is not None)
        or not _same(c.decoded("recurrence-id"), rid)
    ]
    m.add("exdate", rid)
    touched(m)
    return cal


def _before(cal: icalendar.Calendar, at: When) -> int:
    """How many occurrences are planned before `at`."""
    check(cal)
    n = 0
    for occ in islice(recurring_ical_events.of(cal).all(), MOST):
        if times.instant(planned(occ)) >= times.instant(at):
            break
        n += 1
    return n


def _counted_before(m: icalendar.Component, at: When) -> int:
    """How many of the rule's own instances come before `at`, those taken out (EXDATE) among
    them, as its COUNT counts them (RFC 5545 §3.8.5.3)."""
    if rule_problem(m):
        return 0
    r: Any = m.get("rrule")
    r = r[0] if isinstance(r, list) else r
    first = start_of(m)
    start = first if isinstance(first, datetime) else datetime.combine(first, datetime.min.time())
    end = at if isinstance(at, datetime) else datetime.combine(at, datetime.min.time())
    n = 0
    for d in rrulestr(r.to_ical().decode(), dtstart=start):
        if times.instant(d) >= times.instant(end) or n >= MOST:
            break
        n += 1
    return n


def _end_before(m: icalendar.Component, cal: icalendar.Calendar, at: When) -> None:
    """The rule ends before `at`: its COUNT cut to those before it, or its UNTIL just before."""
    r = m.get("rrule")
    r = r[0] if isinstance(r, list) else r
    if r is None:
        return
    if r.get("COUNT"):
        r["COUNT"] = [max(1, _counted_before(m, at))]
    else:
        r.pop("UNTIL", None)
        last = at - (timedelta(seconds=1) if isinstance(at, datetime) else DAY)
        r["UNTIL"] = [times.in_utc(last)]
    for name in ("rdate", "exdate"):
        kept = [
            d for p in _list(m.get(name)) for d in p.dts if times.instant(d.dt) < times.instant(at)
        ]
        m.pop(name, None)
        for d in kept:
            m.add(name, d.dt)


def _list(v: Any) -> list[Any]:
    return v if isinstance(v, list) else [] if v is None else [v]


def first_planned(cal: icalendar.Calendar, occ: icalendar.Component) -> bool:
    return _before(cal, _recurrence(planned(occ), start_of(master(cal)))) == 0


def delete_following(cal: icalendar.Calendar, occ: icalendar.Component) -> icalendar.Calendar:
    """It and every occurrence after it taken out: the rule ends before it."""
    m = master(cal)
    at = _recurrence(planned(occ), start_of(m))
    _end_before(m, cal, at)
    cal.subcomponents = [
        c
        for c in cal.subcomponents
        if not (c.name == "VEVENT" and c.get("recurrence-id") is not None)
        or times.instant(c.decoded("recurrence-id")) < times.instant(at)
    ]
    touched(m)
    return cal


def split(
    cal: icalendar.Calendar, occ: icalendar.Component, uid: str
) -> tuple[icalendar.Calendar, icalendar.Calendar]:
    """The rule split in two at an occurrence: the event up to it, and a new one, `uid`, from it
    on, with the occurrences changed on their own from then and what's left of a COUNT."""
    m = master(cal)
    first = start_of(m)
    at = _recurrence(planned(occ), first)
    before = _counted_before(m, at) if m.get("rrule") is not None else 0
    rest = new_event(uid)
    for k, v in m.property_items(recursive=False):
        if k.lower() not in (*SERIES_ONLY, "begin", "end", "dtstart", "dtend", "duration"):
            rest.add(k, v, encode=False)
    for sub in m.subcomponents:
        rest.add_component(copy.deepcopy(sub))
    rest.add("dtstart", at)
    rest.add("dtend", at + times.length(first, end_of(m)))
    r: Any = m.get("rrule")
    r = r[0] if isinstance(r, list) else r
    if r is not None:
        later: Any = icalendar.vRecur.from_ical(r.to_ical().decode())
        if later.get("COUNT"):
            later["COUNT"] = [max(1, int(later["COUNT"][0]) - before)]
        rest.add("rrule", later)
    moved = [
        c
        for c in changed_ones(cal)
        if times.instant(c.decoded("recurrence-id")) >= times.instant(at)
    ]
    for c in moved:
        c.pop("uid", None)
        c.add("uid", uid)
    zones = list(cal.walk("VTIMEZONE"))
    after = wrapped([rest, *moved], zones)
    delete_following(cal, occ)
    return cal, after


def shifted(
    changes: dict[str, Any], occ: icalendar.Component, m: icalendar.Component, zone: str
) -> dict[str, Any]:
    """Changes made to an occurrence, for its whole event: a start moved by as many days as the
    occurrence's, at its new time, and the occurrence's new length."""
    if not {"start", "end", "zone"} & changes.keys():
        return dict(changes)
    scratch = icalendar.Event()
    scratch.add("dtstart", start_of(occ))
    scratch.add("dtend", end_of(occ))
    apply(scratch, {k: changes[k] for k in ("start", "end", "zone") if k in changes}, zone)
    was, now, ends = start_of(occ), start_of(scratch), end_of(scratch)
    first = start_of(m)
    days = (now.date() if isinstance(now, datetime) else now) - (
        was.date() if isinstance(was, datetime) else was
    )
    day = (first.date() if isinstance(first, datetime) else first) + days
    if isinstance(now, datetime):
        start: When = datetime.combine(day, now.time(), tzinfo=now.tzinfo)
        end: When = start + times.length(now, ends)
        shown_end = end
    else:
        start = day
        end = day + times.length(now, ends)
        shown_end = end - DAY
    out = {**changes, "start": times.text(start), "end": times.text(shown_end)}
    return out
