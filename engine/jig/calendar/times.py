"""An event's times as JIG writes them (docs/communication/calendar.md#events): a date for an
all-day event (`2026-11-09`), else a wall-clock time in its IANA time zone (`2026-11-09T09:00`),
or in none for iCalendar's floating times, which are the user's wherever they are."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta, tzinfo
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ..automations.cron import system_timezone

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# A day or a wall-clock time, an occurrence's part of its id (`<event>@2026-11-09T09:00`).
WHEN = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2})?)?$")
# What an event's end is when it's not given: a timed one lasts an hour, as Google's do.
TIMED = timedelta(hours=1)
DAY = timedelta(days=1)

When = date | datetime
# The years an event can be in: a century inside Python's, so a day or a time zone added at
# either end, or a repeating event's occurrences looked for, never runs past them.
YEARS = (1000, 8999)


def zone_named(name: str | None) -> tzinfo | None:
    """The zone `name` names; "" is the system's, None for floating times."""
    if name is None:
        return None
    name = name.strip() or system_timezone()
    if not name:
        return datetime.now().astimezone().tzinfo
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as e:
        raise ValueError(f"{name!r} isn't a time zone (America/Toronto, Europe/London…)") from e


def zone_name(when: When) -> str | None:
    """The zone a time is in, by name; None for a day or a floating time."""
    tz = when.tzinfo if isinstance(when, datetime) else None
    if tz is None:
        return None
    if tz is UTC:
        return "UTC"
    # An IANA zone's name, or the TZID of a calendar's own VTIMEZONE (dateutil's).
    return getattr(tz, "key", None) or getattr(tz, "_tzid", None) or str(tz)


def local() -> tzinfo:
    """The zone events are shown in: the system's."""
    found = zone_named("")
    assert found is not None
    return found


def parse(text: Any, tz: tzinfo | None) -> When:
    """A day, or a time: one written with its offset (`…Z`, `…-05:00`) is moved into `tz`, and
    one without is a wall-clock time there."""
    s = str(text or "").strip()
    if DATE.fullmatch(s):
        return in_years(date.fromisoformat(s))
    try:
        found = datetime.fromisoformat(s)
    except ValueError as e:
        raise ValueError(
            f"{s!r} isn't a date (2026-11-09) or a date and time (2026-11-09T09:00)"
        ) from e
    in_years(found)
    if found.tzinfo is not None:
        return found.astimezone(tz) if tz is not None else found.astimezone(local())
    return found.replace(tzinfo=tz)


def in_years(when: When) -> When:
    """`when`, if it's in `YEARS`; else a ValueError."""
    if not YEARS[0] <= when.year <= YEARS[1]:
        raise ValueError(f"{when.year} is outside the years an event can be in, 1000 to 8999")
    return when


def text(when: When) -> str:
    """A day as `2026-11-09`, a time as its wall clock, `2026-11-09T09:00`."""
    if not isinstance(when, datetime):
        return when.isoformat()
    return when.strftime("%Y-%m-%dT%H:%M:%S" if when.second else "%Y-%m-%dT%H:%M")


def instant(when: When) -> datetime:
    """A time as an instant: a day begins at midnight, and a floating time is, in the user's
    zone."""
    if not isinstance(when, datetime):
        return datetime.combine(when, datetime.min.time(), tzinfo=local())
    return when if when.tzinfo is not None else when.replace(tzinfo=local())


def at(when: When) -> str | None:
    """A time as the user sees it, with its offset (`2026-11-09T09:00:00-05:00`), so a meeting in
    another zone reads as when it is here; None for a day."""
    if not isinstance(when, datetime):
        return None
    return instant(when).astimezone(local()).isoformat(timespec="seconds")


def length(start: When, end: When) -> timedelta:
    """How long from `start` to `end`: whole days between two days, else between instants."""
    if not isinstance(start, datetime) and not isinstance(end, datetime):
        return end - start
    return instant(end) - instant(start)


def seconds(when: When) -> float:
    return instant(when).timestamp()


def same_kind(when: When, like: When) -> When:
    """`when` as a day if `like` is one, else as a time in `like`'s zone: an occurrence's id and
    a rule's end, matched to the event's start."""
    if not isinstance(like, datetime):
        return when.date() if isinstance(when, datetime) else when
    if not isinstance(when, datetime):
        return datetime.combine(when, like.time(), tzinfo=like.tzinfo)
    if when.tzinfo is None or like.tzinfo is None:
        return when.replace(tzinfo=like.tzinfo)
    return when.astimezone(like.tzinfo)


def in_utc(when: When) -> When:
    """A rule's UNTIL: a day stays one, a time is written in UTC, as RFC 5545 asks when the start
    has a zone."""
    if isinstance(when, datetime) and when.tzinfo is not None:
        return when.astimezone(UTC)
    return when
