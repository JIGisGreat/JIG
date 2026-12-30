"""When something happens because of an event
(docs/communication/calendar/reminders.md#reminders): its reminders, minutes before it starts, and
the Calendar event triggers it matches, at a time from its start or end. Plain functions over events
and occurrences as the API gives them, tested without the engine; the reminder loop
(`operations/reminders.py`) fires what's due."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from . import times


def bounds(e: dict[str, Any]) -> tuple[float, float]:
    """When an event or occurrence starts and ends, as timestamps: an all-day one from the
    start of its first day to the end of its last, in the user's zone."""
    if e["all_day"]:
        start = times.parse(e["start"], None)
        end = times.parse(e["end"], None)
        return times.seconds(start), times.seconds(end) + 86400
    return (
        datetime.fromisoformat(e["start_at"]).timestamp(),
        datetime.fromisoformat(e["end_at"]).timestamp(),
    )


@dataclass
class Moment:
    """A reminder (`minutes` before the event starts) or a trigger's time (`automation` and
    `trigger`, by id), for one event or occurrence, at `at`."""

    at: float
    kind: Literal["reminder", "trigger"]
    event: dict[str, Any] = field(repr=False)
    minutes: int = 0
    automation: str = ""
    trigger: str = ""


def matches(t: Any, e: dict[str, Any]) -> bool:
    """Whether a Calendar event trigger takes this event: in a calendar it names (any when it
    names none), its title holding its text (any when it's empty), and not cancelled."""
    if e.get("status") == "cancelled":
        return False
    if t.calendars and e["calendar"] not in t.calendars:
        return False
    return t.match.strip().lower() in e["title"].lower()


def reminders(events: list[dict[str, Any]], here: set[str]) -> list[Moment]:
    """Each event's reminders, for the calendars JIG reminds of (Remind Me Here), cancelled
    events left out."""
    out = []
    for e in events:
        if e["calendar"] not in here or e.get("status") == "cancelled":
            continue
        start = bounds(e)[0]
        for m in sorted(set(e.get("reminders") or [])):
            out.append(Moment(start - m * 60, "reminder", e, minutes=m))
    return out


def triggered(events: list[dict[str, Any]], triggers: list[tuple[Any, Any]]) -> list[Moment]:
    """The times Calendar event triggers fire, as (automation, trigger) pairs, for the events
    each matches: its offset in minutes from the event's start or end."""
    out = []
    for a, t in triggers:
        for e in events:
            if not matches(t, e):
                continue
            start, end = bounds(e)
            at = (end if t.at == "end" else start) + t.offset * 60
            out.append(Moment(at, "trigger", e, automation=a.id, trigger=t.id))
    return out


def event_data(e: dict[str, Any]) -> dict[str, Any]:
    """What a Calendar event trigger carries, for *From trigger*: the occurrence's id, for the
    event nodes, and its fields."""
    return {
        "event": e["id"],
        "title": e["title"],
        "description": e["description"],
        "location": e["location"],
        "start": e["start_at"] if not e["all_day"] else e["start"],
        "end": e["end_at"] if not e["all_day"] else e["end"],
        "calendar": e["calendar"],
    }
