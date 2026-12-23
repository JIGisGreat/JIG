"""Outlook's events, Microsoft Graph's JSON, as iCalendar and back
(docs/communication/accounts.md#microsoft-graph). `to_ical` makes an event's iCalendar from Graph's
event, its changed occurrences (`exceptionOccurrences`) and those cancelled; `to_graph` reads
iCalendar back into the fields JIG sends, which a change compares with the server's copy read the
same way, so only what changed is sent and what Outlook has that JIG doesn't use stays.

Graph gives times in UTC, with the zone each was made in (`originalStartTimeZone`) by its Windows
name; they're read into that zone, and written in it by its Windows name (`windows_zones.py`).
The body's text is DESCRIPTION, with Outlook's HTML beside it (X-ALT-DESC); `showAs` is TRANSP,
with Outlook's own word in X-MICROSOFT-CDO-BUSYSTATUS as Outlook's own iCalendar has it; the
attendees and organizer are shown and never sent, so a change in JIG invites no one."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta, tzinfo
from typing import Any
from zoneinfo import ZoneInfo

import icalendar

from ..calendar import ical, times
from ..calendar.windows_zones import to_iana, to_windows
from ..mail.bodies import text_of_html
from . import graph_recurrence

# The fields of an event JIG reads from Graph.
SELECT = (
    "id,changeKey,iCalUId,subject,body,start,end,isAllDay,originalStartTimeZone,"
    "originalEndTimeZone,location,attendees,organizer,showAs,sensitivity,categories,"
    "isReminderOn,reminderMinutesBeforeStart,isCancelled,recurrence,type,originalStart,"
    "createdDateTime,lastModifiedDateTime"
)
SENSITIVITY = {"normal": "PUBLIC", "personal": "PRIVATE", "private": "PRIVATE"}
CLASS = {"PUBLIC": "normal", "PRIVATE": "private", "CONFIDENTIAL": "confidential"}
BUSY = ("TENTATIVE", "BUSY", "OOF", "WORKINGELSEWHERE")
PARTSTAT = {
    "accepted": "ACCEPTED",
    "organizer": "ACCEPTED",
    "declined": "DECLINED",
    "tentativelyAccepted": "TENTATIVE",
}
ROLE = {"required": "REQ-PARTICIPANT", "optional": "OPT-PARTICIPANT"}


@dataclass
class Outgoing:
    """An event as JIG sends it: the series' (or single event's) fields, each changed
    occurrence's by its day in the event's zone, the days cancelled, and the reminders past the
    one Outlook keeps."""

    fields: dict[str, Any]
    changed: dict[str, dict[str, Any]] = field(default_factory=dict)
    cancelled: set[str] = field(default_factory=set)
    dropped: list[int] = field(default_factory=list)


def _many(v: Any) -> list[Any]:
    return v if isinstance(v, list) else [] if v is None else [v]


def zone_of(name: str | None) -> tzinfo:
    found = to_iana(name)
    return ZoneInfo(found) if found else UTC


def _when(given: dict[str, Any] | None, tz: tzinfo, all_day: bool) -> times.When:
    """A Graph dateTimeTimeZone in `tz`: a day for an all-day event."""
    given = given or {}
    at = datetime.fromisoformat(str(given.get("dateTime") or "")[:19])
    if all_day:
        return at.date()
    return at.replace(tzinfo=zone_of(given.get("timeZone"))).astimezone(tz)


def utc(text: str | None) -> datetime | None:
    if not text:
        return None
    return datetime.fromisoformat(str(text)[:19]).replace(tzinfo=UTC)


def _address(prop: str, who: dict[str, Any]) -> icalendar.vCalAddress:
    mail = who.get("emailAddress") or {}
    a = icalendar.vCalAddress(f"mailto:{mail.get('address') or ''}")
    if mail.get("name"):
        a.params["CN"] = str(mail["name"])
    if prop == "attendee":
        if who.get("type") == "resource":
            a.params["CUTYPE"] = "RESOURCE"
        a.params["ROLE"] = ROLE.get(str(who.get("type")), "NON-PARTICIPANT")
        said = str((who.get("status") or {}).get("response") or "")
        a.params["PARTSTAT"] = PARTSTAT.get(said, "NEEDS-ACTION")
    return a


def _vevent(ev: dict[str, Any], uid: str, tz: tzinfo) -> icalendar.Event:
    e = icalendar.Event()
    e.add("uid", uid)
    all_day = bool(ev.get("isAllDay"))
    e.add("dtstart", _when(ev.get("start"), tz, all_day))
    end_tz = zone_of(ev.get("originalEndTimeZone")) if ev.get("originalEndTimeZone") else tz
    e.add("dtend", _when(ev.get("end"), end_tz, all_day))
    if ev.get("subject"):
        e.add("summary", str(ev["subject"]))
    body = ev.get("body") or {}
    content = str(body.get("content") or "")
    if str(body.get("contentType")).lower() == "html":
        text = text_of_html(content)
        if content.strip():
            e.add("x-alt-desc", icalendar.vText(content), parameters={"FMTTYPE": "text/html"})
    else:
        text = content.strip()
    if text:
        e.add("description", text)
    if place := str((ev.get("location") or {}).get("displayName") or ""):
        e.add("location", place)
    show = str(ev.get("showAs") or "busy")
    e.add("transp", "TRANSPARENT" if show == "free" else "OPAQUE")
    e.add("x-microsoft-cdo-busystatus", show.upper())
    if sensitivity := ev.get("sensitivity"):
        e.add("class", SENSITIVITY.get(str(sensitivity), "CONFIDENTIAL"))
    if ev.get("categories"):
        e.add("categories", [str(c) for c in ev["categories"]])
    e.add("status", "CANCELLED" if ev.get("isCancelled") else "CONFIRMED")
    if ev.get("organizer"):
        e.add("organizer", _address("organizer", ev["organizer"]))
    for who in ev.get("attendees") or []:
        e.add("attendee", _address("attendee", who))
    for name, key in (("created", "createdDateTime"), ("last-modified", "lastModifiedDateTime")):
        if at := utc(ev.get(key)):
            e.add(name, at)
    e.add(
        "dtstamp", utc(ev.get("lastModifiedDateTime")) or datetime.now(UTC).replace(microsecond=0)
    )
    if ev.get("isReminderOn"):
        a = icalendar.Alarm()
        a.add("action", "DISPLAY")
        a.add("description", "Reminder")
        a.add("trigger", timedelta(minutes=-int(ev.get("reminderMinutesBeforeStart") or 0)))
        e.add_component(a)
    return e


def day_of(when: times.When, tz: tzinfo) -> str:
    """An occurrence's day in the event's zone, which names it: Outlook repeats daily at most."""
    return (when.astimezone(tz).date() if isinstance(when, datetime) else when).isoformat()


def to_ical(
    ev: dict[str, Any],
    changed: list[dict[str, Any]] | None = None,
    cancelled: list[str] | None = None,
) -> str:
    """An event's iCalendar: Graph's event, its changed occurrences and the ids Graph gives its
    cancelled ones (`OID.<id>.<day>`)."""
    tz = zone_of(ev.get("originalStartTimeZone") or (ev.get("start") or {}).get("timeZone"))
    uid = str(ev.get("iCalUId") or ev.get("id") or "")
    master = _vevent(ev, uid, tz)
    start = ical.start_of(master)
    all_day = not isinstance(start, datetime)
    if ev.get("recurrence"):
        rule = graph_recurrence.to_rule(ev["recurrence"], tz, all_day)
        master.add("rrule", icalendar.vRecur.from_ical(rule))
    for oid in cancelled or []:
        day = date.fromisoformat(str(oid).rsplit(".", 1)[-1][:10])
        master.add("exdate", day if all_day else datetime.combine(day, start.timetz()))
    events: list[icalendar.Component] = [master]
    for x in changed or []:
        e = _vevent(x, uid, tz)
        was = utc(x.get("originalStart"))
        if was is None:
            continue
        e.add("recurrence-id", was.astimezone(tz).date() if all_day else was.astimezone(tz))
        events.append(e)
    return ical.text_of(ical.wrapped(events, []))


def _graph_when(when: times.When, all_day: bool) -> dict[str, str]:
    if all_day or not isinstance(when, datetime):
        day = when.date() if isinstance(when, datetime) else when
        return {"dateTime": f"{day.isoformat()}T00:00:00", "timeZone": to_windows(local_zone())}
    return {"dateTime": when.strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": _windows_of(when)}


def local_zone() -> str:
    """The user's zone by its IANA name."""
    return times.zone_name(datetime.now(times.local())) or "UTC"


def _windows_of(when: datetime) -> str:
    # A floating time is the user's, wherever they are: here, in Outlook's terms.
    return to_windows(times.zone_name(when) if when.tzinfo else local_zone())


def _fields(e: icalendar.Component, series: bool) -> tuple[dict[str, Any], list[int]]:
    """What JIG sends of one VEVENT, every field always, so a field taken away is sent too;
    with the reminders Outlook has no place for."""
    f = ical.fields(e)
    start, end = ical.start_of(e), ical.end_of(e)
    all_day = not isinstance(start, datetime)
    reminders = sorted(f["reminders"])
    status = str(e.get("x-microsoft-cdo-busystatus") or "").upper()
    show = "free" if not f["busy"] else status.lower() if status in BUSY else "busy"
    out: dict[str, Any] = {
        "subject": f["title"],
        "body": {"contentType": "text", "content": f["description"]},
        "location": {"displayName": f["location"]},
        "start": _graph_when(start, all_day),
        "end": _graph_when(end, all_day),
        "isAllDay": all_day,
        "showAs": "workingElsewhere" if show == "workingelsewhere" else show,
        "sensitivity": CLASS.get(str(e.get("class") or "").upper(), "normal"),
        "categories": [str(c) for p in _many(e.get("categories")) for c in p.cats],
        "isReminderOn": bool(reminders),
    }
    if reminders:
        out["reminderMinutesBeforeStart"] = reminders[0]
    if series:
        rule = f["repeat"]
        zone = out["start"]["timeZone"]
        out["recurrence"] = graph_recurrence.to_graph(rule, start, zone) if rule else None
    return out, reminders[1:]


def to_graph(text: str) -> Outgoing:
    """An event's iCalendar as JIG sends it to Graph. Raises `graph_recurrence.Unheld` for a
    repeat Outlook can't hold, and EventError for iCalendar that can't be read."""
    cal = ical.parse(text)
    m = ical.master(cal)
    if m.get("rdate") is not None:
        raise graph_recurrence.Unheld("Outlook can't hold occurrences added to a repeat (RDATE)")
    fields, dropped = _fields(m, True)
    start = ical.start_of(m)
    tz = start.tzinfo if isinstance(start, datetime) and start.tzinfo else times.local()
    out = Outgoing(fields, dropped=dropped)
    for prop in _many(m.get("exdate")):
        out.cancelled |= {day_of(d.dt, tz) for d in prop.dts}
    for e in ical.changed_ones(cal):
        rid = ical.recurrence(e)
        if rid is not None:
            out.changed[day_of(rid, tz)] = _fields(e, False)[0]
    return out
