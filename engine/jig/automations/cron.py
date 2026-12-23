"""Time zones, and cron expressions (docs/automation/triggers.md#shape)."""

from __future__ import annotations

import calendar
import os
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

# ── Time zones ───────────────────────────────────────────────────────────────


def system_timezone() -> str:
    """The system's time zone name ("Europe/London"), or "" if it can't be told."""
    tz = os.environ.get("TZ", "").lstrip(":")
    if tz and _zone_ok(tz):
        return tz
    try:
        target = os.path.realpath("/etc/localtime")
    except OSError:
        return ""
    marker = "zoneinfo/"
    if marker in target:
        name = target.split(marker, 1)[1]
        if _zone_ok(name):
            return name
    return ""


def _zone_ok(name: str) -> bool:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return False
    return True


def zone(name: str) -> Any:
    """A tzinfo for a trigger's time zone; "" is the system's."""
    name = name or system_timezone()
    if name:
        return ZoneInfo(name)
    return datetime.now().astimezone().tzinfo


def timezones() -> list[str]:
    return sorted(available_timezones())


# ── Cron ─────────────────────────────────────────────────────────────────────

_MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}
_DAYS = {"sun": 0, "mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6}
_ALIASES = {
    "@yearly": "0 0 1 1 *",
    "@annually": "0 0 1 1 *",
    "@monthly": "0 0 1 * *",
    "@weekly": "0 0 * * 0",
    "@daily": "0 0 * * *",
    "@midnight": "0 0 * * *",
    "@hourly": "0 * * * *",
}
# How far ahead a schedule is searched before it's taken never to fire (30 February).
_HORIZON_DAYS = 366 * 5


class Cron:
    """A five-field cron expression (minute, hour, day of month, month, day of week) with
    ranges, steps, lists, names and the @daily-style aliases. As in cron, when both day fields
    are restricted, a day matching either one is enough; a field starting with `*` (`*/2` too)
    isn't restricted, as in Vixie cron."""

    def __init__(self, expr: str):
        text = _ALIASES.get(expr.strip().lower(), expr.strip())
        parts = text.split()
        if len(parts) != 5:
            raise ValueError("a cron expression has five fields: minute hour day month weekday")
        self.minutes = _field(parts[0], 0, 59, {}, "minute")
        self.hours = _field(parts[1], 0, 23, {}, "hour")
        self.days = _field(parts[2], 1, 31, {}, "day of the month")
        self.months = _field(parts[3], 1, 12, _MONTHS, "month")
        weekdays = _field(parts[4], 0, 7, _DAYS, "day of the week")
        self.weekdays = {0 if d == 7 else d for d in weekdays}
        self.any_day = parts[2].startswith(("*", "?"))
        self.any_weekday = parts[4].startswith(("*", "?"))

    def day_matches(self, d: date) -> bool:
        dom = d.day in self.days
        dow = (d.weekday() + 1) % 7 in self.weekdays
        if self.any_day or self.any_weekday:
            return dom and dow
        return dom or dow

    def next_after(self, after: datetime) -> datetime | None:
        """The first matching minute after `after`, a wall-clock time without a zone."""
        t = after.replace(second=0, microsecond=0) + timedelta(minutes=1)
        limit = after + timedelta(days=_HORIZON_DAYS)
        while t <= limit:
            if t.month not in self.months:
                t = (t.replace(day=1, hour=0, minute=0) + timedelta(days=32)).replace(day=1)
            elif not self.day_matches(t.date()):
                t = t.replace(hour=0, minute=0) + timedelta(days=1)
            elif t.hour not in self.hours:
                t = t.replace(minute=0) + timedelta(hours=1)
            elif t.minute not in self.minutes:
                t += timedelta(minutes=1)
            else:
                return t
        return None


def _field(text: str, lo: int, hi: int, names: dict[str, int], what: str) -> set[int]:
    def number(s: str) -> int:
        s = s.strip().lower()
        if s in names:
            return names[s]
        if not (s.isascii() and s.isdigit()):
            raise ValueError(f"“{s}” isn't a {what}")
        n = int(s)
        if not lo <= n <= hi:
            raise ValueError(f"{n} is out of range for a {what} ({lo}–{hi})")
        return n

    out: set[int] = set()
    for part in text.split(","):
        rng, slash, step_text = part.partition("/")
        if slash and not step_text.strip():
            raise ValueError(f"“{part}” has no step after the /")
        step = number(step_text) if slash else 1
        if step < 1:
            raise ValueError(f"a step of {step} never moves")
        if rng in ("*", "?"):
            first, last = lo, hi
        elif "-" in rng:
            a, b = rng.split("-", 1)
            first, last = number(a), number(b)
        else:
            first = number(rng)
            last = hi if slash else first
        if first > last:
            raise ValueError(f"{first}–{last} runs backwards")
        out.update(range(first, last + 1, step))
    return out
