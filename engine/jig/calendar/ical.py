"""Events in iCalendar's model (RFC 5545, docs/communication/calendar.md#events), read and written
with `icalendar`. An event is kept as the iCalendar it came as, its VEVENT and the VEVENTs of
occurrences changed on their own (RECURRENCE-ID), with the time zones they name, so what JIG
doesn't use goes back to a server or a file unchanged. `fields` reads what JIG shows of one, and
`apply` changes those, leaving the rest as it was."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

import icalendar
import x_wr_timezone
from dateutil.rrule import rrulestr

from ..messages import Said
from . import times
from .calendars import reminders as reminder_list
from .times import DAY, TIMED, When

PRODID = "-//JIG//Calendar//EN"
STATUSES = ("confirmed", "tentative", "cancelled")
# What an event's JSON has that a change may set; `calendar` and `links` are JIG's own.
FIELDS = (
    "title",
    "description",
    "location",
    "start",
    "end",
    "zone",
    "repeat",
    "reminders",
    "busy",
    "status",
    "url",
)


class EventError(Said, ValueError):
    pass


# ── Calendars of components ──────────────────────────────────────────────────


def parse(text: str) -> icalendar.Calendar:
    """iCalendar text as a calendar; a bare VEVENT is taken as one in a calendar."""
    text = text.strip()
    if text.upper().startswith("BEGIN:VEVENT"):
        text = f"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:{PRODID}\r\n{text}\r\nEND:VCALENDAR"
    try:
        found = icalendar.Calendar.from_ical(text)
    except (ValueError, KeyError, IndexError) as e:
        raise EventError("This isn't iCalendar text: {error}", error=e) from e
    if not isinstance(found, icalendar.Calendar):
        raise EventError("This isn't iCalendar text: it has no VCALENDAR")
    return found


def wrapped(
    events: list[icalendar.Component], zones: list[icalendar.Component]
) -> icalendar.Calendar:
    """A calendar of `events`, with those of `zones` they name."""
    cal = icalendar.Calendar()
    cal.add("prodid", PRODID)
    cal.add("version", "2.0")
    named = {str(p.params.get("TZID")) for e in events for p in _timed(e) if p.params.get("TZID")}
    for z in zones:
        if str(z.get("tzid")) in named:
            cal.add_component(z)
    for e in events:
        cal.add_component(e)
    return cal


def _timed(e: icalendar.Component) -> list[Any]:
    """An event's properties that can name a zone."""
    out: list[Any] = []
    for name in ("dtstart", "dtend", "recurrence-id", "exdate", "rdate"):
        v = e.get(name)
        out += v if isinstance(v, list) else [v] if v is not None else []
    return out


def grouped(cal: icalendar.Calendar) -> dict[str, icalendar.Calendar]:
    """A calendar's events by UID, each a calendar of its VEVENTs (the event and its changed
    occurrences) and the zones they name. One without a UID is given one made from it, so
    importing it again finds it."""
    cal = x_wr_timezone.to_standard(cal)
    zones = list(cal.walk("VTIMEZONE"))
    by: dict[str, list[icalendar.Component]] = {}
    for e in cal.walk("VEVENT"):
        uid = str(e.get("uid") or "").strip()
        if not uid:
            uid = hashlib.sha1(e.to_ical()).hexdigest()
            e.add("uid", uid)
        by.setdefault(uid, []).append(e)
    return {uid: wrapped(found, zones) for uid, found in by.items()}


def joined(cals: list[icalendar.Calendar], name: str) -> str:
    """Events as one calendar's iCalendar text, named, each zone they use once."""
    out = icalendar.Calendar()
    out.add("prodid", PRODID)
    out.add("version", "2.0")
    out.add("x-wr-calname", name)
    zones: dict[str, icalendar.Component] = {}
    for cal in cals:
        for z in cal.walk("VTIMEZONE"):
            zones.setdefault(str(z.get("tzid")), z)
    for z in zones.values():
        out.add_component(z)
    for cal in cals:
        for e in cal.walk("VEVENT"):
            out.add_component(e)
    out.add_missing_timezones()
    return text_of(out)


def text_of(cal: icalendar.Calendar) -> str:
    return cal.to_ical().decode()


def master(cal: icalendar.Calendar) -> icalendar.Component:
    """The event itself: its VEVENT without a RECURRENCE-ID, or else its first."""
    found = cal.walk("VEVENT")
    if not found:
        raise EventError("This has no event (VEVENT)")
    return next((e for e in found if e.get("recurrence-id") is None), found[0])


def changed_ones(cal: icalendar.Calendar) -> list[icalendar.Component]:
    """Its occurrences changed on their own, each with a RECURRENCE-ID."""
    return [e for e in cal.walk("VEVENT") if e.get("recurrence-id") is not None]


# ── Reading ──────────────────────────────────────────────────────────────────


def start_of(e: icalendar.Component) -> When:
    if e.get("dtstart") is None:
        raise EventError("An event needs a start (DTSTART)")
    return e.decoded("dtstart")


def end_of(e: icalendar.Component) -> When:
    """Its end as iCalendar has it, the moment after: DTEND, else its start and DURATION, else a
    day for an all-day event and none for a timed one (RFC 5545 §3.6.1)."""
    start = start_of(e)
    if e.get("dtend") is not None:
        return e.decoded("dtend")
    if e.get("duration") is not None:
        return start + e.decoded("duration")
    return start if isinstance(start, datetime) else start + DAY


def recurrence(e: icalendar.Component) -> When | None:
    return e.decoded("recurrence-id") if e.get("recurrence-id") is not None else None


def _text(e: icalendar.Component, name: str) -> str:
    v = e.get(name)
    return str(v[0] if isinstance(v, list) and v else v or "")


def _address(a: Any) -> dict[str, Any]:
    params = getattr(a, "params", {}) or {}
    email = str(a)
    if email.lower().startswith("mailto:"):
        email = email[7:]
    out: dict[str, Any] = {"email": email, "name": str(params.get("CN") or "")}
    if params.get("PARTSTAT"):
        out["status"] = str(params["PARTSTAT"]).lower()
    return out


def _many(v: Any) -> list[Any]:
    return v if isinstance(v, list) else [] if v is None else [v]


def reminders(e: icalendar.Component) -> list[int]:
    """Its reminders, minutes before it starts: the alarms timed from its start."""
    out = []
    for a in e.walk("VALARM"):
        t = a.get("trigger")
        if t is None or not isinstance(t.dt, timedelta) or t.params.get("RELATED") == "END":
            continue
        minutes = round(-t.dt.total_seconds() / 60)
        if minutes >= 0:
            out.append(minutes)
    return reminder_list(out)


def repeat(e: icalendar.Component) -> str | None:
    r: Any = e.get("rrule")
    r = r[0] if isinstance(r, list) and r else r
    return r.to_ical().decode() if r is not None else None


def fields(e: icalendar.Component) -> dict[str, Any]:
    """What JIG shows of an event: an all-day one's End is its last day."""
    start, end = times.in_years(start_of(e)), times.in_years(end_of(e))
    all_day = not isinstance(start, datetime)
    if all_day:
        last = (end.date() if isinstance(end, datetime) else end) - DAY
        shown = times.text(max(last, start))
    elif isinstance(end, datetime) and start.tzinfo and end.tzinfo:
        shown = times.text(end.astimezone(start.tzinfo))
    else:
        shown = times.text(end)
    status = _text(e, "status").lower()
    organizer = e.get("organizer")
    return {
        "title": _text(e, "summary"),
        "description": _text(e, "description"),
        "location": _text(e, "location"),
        "start": times.text(start),
        "end": shown,
        "all_day": all_day,
        "zone": times.zone_name(start),
        "start_at": times.at(start),
        "end_at": times.at(end),
        "repeat": repeat(e),
        "reminders": reminders(e),
        "busy": _text(e, "transp").upper() != "TRANSPARENT",
        "status": status if status in STATUSES else "confirmed",
        "url": _text(e, "url"),
        "attendees": [_address(a) for a in _many(e.get("attendee"))],
        "organizer": _address(organizer) if organizer is not None else None,
    }


# ── Changing ─────────────────────────────────────────────────────────────────


def new_event(uid: str) -> icalendar.Component:
    e = icalendar.Event()
    e.add("uid", uid)
    now = datetime.now(UTC).replace(microsecond=0)
    e.add("dtstamp", now)
    e.add("created", now)
    return e


def touched(e: icalendar.Component) -> None:
    """Mark it changed, as servers and other apps look for: its stamp, LAST-MODIFIED and
    SEQUENCE."""
    now = datetime.now(UTC).replace(microsecond=0)
    for name in ("dtstamp", "last-modified"):
        e.pop(name, None)
        e.add(name, now)
    seq = e.get("sequence")
    e.pop("sequence", None)
    e.add("sequence", int(seq or 0) + 1)


def _set(e: icalendar.Component, name: str, value: Any) -> None:
    e.pop(name, None)
    if value not in (None, ""):
        e.add(name, value)


def apply(e: icalendar.Component, changes: dict[str, Any], zone: str = "") -> None:
    """Set the fields `changes` names. A time without a zone is in the event's, or for a new
    one `zone` ("" the system's); a zone changed alone keeps the wall-clock times. An all-day
    event's End is its last day, and an end left out keeps how long it lasts."""
    for name, prop in (("title", "summary"), ("description", None), ("location", None)):
        if name in changes:
            _set(e, prop or name, str(changes[name] or "").strip() or None)
    if "url" in changes:
        _set(e, "url", str(changes["url"] or "").strip() or None)
    if {"start", "end", "zone"} & changes.keys():
        _times(e, changes, zone)
    if "repeat" in changes:
        _repeat(e, changes["repeat"])
    if "reminders" in changes:
        _reminders(e, changes["reminders"])
    if "busy" in changes:
        _set(e, "transp", "OPAQUE" if changes["busy"] else "TRANSPARENT")
    if "status" in changes:
        status = str(changes["status"] or "confirmed").strip().lower()
        if status not in STATUSES:
            raise EventError(
                "An event's status is confirmed, tentative or cancelled, not {status}",
                status=repr(status),
            )
        _set(e, "status", status.upper())


def _times(e: icalendar.Component, changes: dict[str, Any], zone: str) -> None:
    old = start_of(e) if e.get("dtstart") is not None else None
    old_end = end_of(e) if old is not None else None
    if "zone" in changes:
        tz = times.zone_named(changes["zone"]) if changes["zone"] is not None else None
    elif isinstance(old, datetime):
        tz = old.tzinfo
    else:
        tz = times.zone_named(zone)
    try:
        start = times.parse(changes["start"], tz) if changes.get("start") else old
        if start is None:
            raise EventError("An event needs a start: a date, or a date and time")
        if "zone" in changes and not changes.get("start") and isinstance(start, datetime):
            start = start.replace(tzinfo=tz)
        all_day = not isinstance(start, datetime)
        if changes.get("end"):
            end = times.parse(changes["end"], tz)
            if all_day:
                end = (end.date() if isinstance(end, datetime) else end) + DAY
            elif not isinstance(end, datetime):
                raise EventError("A timed event ends at a time: a date and time, not a date")
        else:
            end = start + _length(old, old_end, all_day)
    except ValueError as err:
        raise EventError(str(err)) from err
    if (end <= start) if all_day else (times.instant(end) < times.instant(start)):
        raise EventError("An event can't end before it starts")
    kind_changed = old is not None and isinstance(old, datetime) != (not all_day)
    for name in ("dtstart", "dtend", "duration"):
        e.pop(name, None)
    e.add("dtstart", start)
    e.add("dtend", end)
    if kind_changed:
        # Dates and times can't be mixed: the occurrences taken out or added go.
        for name in ("exdate", "rdate"):
            e.pop(name, None)
    if (r := e.get("rrule")) is not None:
        _until(r[0] if isinstance(r, list) else r, start)


def _length(old: When | None, old_end: When | None, all_day: bool) -> timedelta:
    """How long an event lasts while its end isn't given: as before if it's still of the same
    kind, else a day or an hour."""
    if old is not None and old_end is not None and isinstance(old, datetime) == (not all_day):
        return times.length(old, old_end)
    return DAY if all_day else TIMED


def _until(rule: Any, start: When) -> None:
    """A rule's UNTIL matched to its start: a day for an all-day event, else a time in UTC."""
    until = rule.get("UNTIL")
    if until:
        rule["UNTIL"] = [times.in_utc(times.same_kind(until[0], start))]


def rule(text: str, start: When) -> icalendar.vRecur:
    """A repeat rule (RRULE) checked against its start."""
    text = str(text).strip().removeprefix("RRULE:")
    try:
        r = icalendar.vRecur.from_ical(text)
    except ValueError as e:
        raise EventError(
            "{text} isn't a repeat rule (FREQ=WEEKLY;BYDAY=MO…): {error}", text=repr(text), error=e
        ) from e
    if not r.get("FREQ"):
        raise EventError(
            "{text} isn't a repeat rule: it needs FREQ (DAILY, WEEKLY…)", text=repr(text)
        )
    _until(r, start)
    first = start if isinstance(start, datetime) else datetime.combine(start, datetime.min.time())
    try:
        rrulestr(r.to_ical().decode(), dtstart=first.replace(tzinfo=None), ignoretz=True)
    except (ValueError, TypeError) as e:
        raise EventError("{text} isn't a repeat rule: {error}", text=repr(text), error=e) from e
    return r


def _repeat(e: icalendar.Component, given: Any) -> None:
    e.pop("rrule", None)
    if given and str(given).strip():
        e.add("rrule", rule(str(given), start_of(e)))
    else:
        for name in ("exdate", "rdate"):
            e.pop(name, None)


def _reminders(e: icalendar.Component, given: Any) -> None:
    """Its alarms timed from its start become `given`; any other alarm stays."""
    try:
        minutes = reminder_list(given)
    except ValueError as err:
        raise EventError(str(err)) from err

    def timed(a: Any) -> bool:
        t = a.get("trigger")
        return (
            a.name == "VALARM"
            and t is not None
            and isinstance(t.dt, timedelta)
            and t.params.get("RELATED") != "END"
        )

    e.subcomponents = [s for s in e.subcomponents if not timed(s)]
    for m in minutes:
        a = icalendar.Alarm()
        a.add("action", "DISPLAY")
        a.add("description", "Reminder")
        a.add("trigger", timedelta(minutes=-m))
        e.add_component(a)
