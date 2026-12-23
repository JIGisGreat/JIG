"""Repeats as Outlook keeps them, Microsoft Graph's `patternedRecurrence`, and as iCalendar's RRULE
(docs/communication/accounts.md#microsoft-graph). Outlook holds fewer rules than iCalendar: every
so many days, weeks on some weekdays, months on a day or on the first to fourth or last weekday,
years likewise; never by the hour, by week number or day of the year, or on several days of the
month. `to_graph` refuses the others with why (`Unheld`), which is what saving one in a Microsoft
calendar says; every rule Outlook gives becomes one, by `to_rule`."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, tzinfo
from typing import Any

from ..calendar.times import When
from ..messages import Said

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
ABBR: dict[str, str] = dict(zip(DAYS, ("MO", "TU", "WE", "TH", "FR", "SA", "SU"), strict=True))
NAMED = {v: k for k, v in ABBR.items()}
INDEX = {"first": 1, "second": 2, "third": 3, "fourth": 4, "last": -1}
ORDINAL = {v: k for k, v in INDEX.items()}


class Unheld(Said, ValueError):
    """A repeat rule Outlook can't hold."""


def _day(when: When) -> date:
    return when.date() if isinstance(when, datetime) else when


def _parts(rule: str) -> dict[str, list[str]]:
    text = str(rule).strip().removeprefix("RRULE:")
    pairs = (p.split("=", 1) for p in text.split(";") if "=" in p)
    return {k.strip().upper(): v.strip().upper().split(",") for k, v in pairs}


def _ordinal(day: str) -> tuple[int | None, str]:
    """`2TU` as (2, "TU"), `TU` as (None, "TU")."""
    name, number = day[-2:], day[:-2]
    if name not in NAMED:
        raise Unheld("{day} isn't a weekday", day=repr(day))
    try:
        return (int(number) if number else None), name
    except ValueError as e:
        raise Unheld("{day} isn't a weekday", day=repr(day)) from e


def _relative(byday: list[str], setpos: list[str] | None) -> tuple[list[str], str]:
    """The weekdays and which of them in the month: `2TU`, or `TU,TH` at BYSETPOS 2."""
    read = [_ordinal(d) for d in byday]
    numbers = {n for n, _ in read}
    if setpos is not None:
        if numbers != {None} or len(setpos) != 1:
            raise Unheld("Outlook repeats on one weekday position in the month, not several")
        numbers = {int(setpos[0])}
    if len(numbers) != 1 or (n := numbers.pop()) not in ORDINAL:
        raise Unheld(
            "Outlook repeats on the first, second, third, fourth or last weekday of the month, "
            "and on one of them at a time"
        )
    return [NAMED[name] for _, name in read], ORDINAL[n]


def _one_day(values: list[str]) -> int:
    if len(values) != 1 or not values[0].isdigit() or not 1 <= int(values[0]) <= 31:
        raise Unheld("Outlook repeats on one day of the month, counted from its start")
    return int(values[0])


def _until(text: str, tz: tzinfo | None) -> date:
    """UNTIL's last day, in the event's zone."""
    text = text.strip()
    if "T" not in text:
        return datetime.strptime(text[:8], "%Y%m%d").date()
    at = datetime.strptime(text.rstrip("Z")[:15], "%Y%m%dT%H%M%S")
    if text.endswith("Z"):
        at = at.replace(tzinfo=UTC).astimezone(tz) if tz else at
    return at.date()


def to_graph(rule: str, start: When, zone: str) -> dict[str, Any]:
    """An RRULE as `patternedRecurrence`, from `start`, its times in `zone` (a Windows name).
    Raises `Unheld`, saying why, for a rule Outlook can't hold."""
    p = _parts(rule)
    freq = p.pop("FREQ", [""])[0]
    interval = int(p.pop("INTERVAL", ["1"])[0] or 1)
    count, until, wkst = p.pop("COUNT", None), p.pop("UNTIL", None), p.pop("WKST", None)
    byday, monthday = p.pop("BYDAY", None), p.pop("BYMONTHDAY", None)
    month, setpos = p.pop("BYMONTH", None), p.pop("BYSETPOS", None)
    if p:
        raise Unheld("Outlook can't repeat by {days}", days=", ".join(sorted(p)))
    first = _day(start)
    pattern: dict[str, Any] = {"interval": interval}
    if freq == "DAILY" and byday is None:
        if month or monthday or setpos:
            raise Unheld("Outlook repeats daily without picking months or days of the month")
        pattern["type"] = "daily"
    elif freq in ("DAILY", "WEEKLY"):
        if month or monthday or setpos:
            raise Unheld("Outlook repeats weekly on weekdays alone")
        if freq == "DAILY" and interval != 1:
            raise Unheld("Outlook can't repeat every few days on some weekdays only")
        days = [_ordinal(d) for d in byday or [ABBR[DAYS[first.weekday()]]]]
        if any(n is not None for n, _ in days):
            raise Unheld("Outlook repeats weekly on weekdays, not on the first or last of them")
        week_start = NAMED.get((wkst or ["MO"])[0], "monday")
        pattern |= {
            "type": "weekly",
            "daysOfWeek": [NAMED[d] for _, d in days],
            "firstDayOfWeek": week_start,
        }
    elif freq in ("MONTHLY", "YEARLY"):
        yearly = freq == "YEARLY"
        if month is not None and (not yearly or len(month) != 1):
            raise Unheld("Outlook repeats in every month, or in one month of the year")
        if yearly:
            pattern["month"] = int(month[0]) if month else first.month
        if byday is not None:
            if monthday:
                raise Unheld("Outlook repeats on a day of the month or on a weekday, not both")
            pattern["daysOfWeek"], pattern["index"] = _relative(byday, setpos)
            pattern["type"] = "relativeYearly" if yearly else "relativeMonthly"
        else:
            if setpos:
                raise Unheld("Outlook can't pick among the days of the month")
            pattern["dayOfMonth"] = _one_day(monthday) if monthday else first.day
            pattern["type"] = "absoluteYearly" if yearly else "absoluteMonthly"
    else:
        raise Unheld("Outlook repeats daily at most often, never by the hour or minute")
    span: dict[str, Any] = {"startDate": first.isoformat(), "recurrenceTimeZone": zone}
    if count:
        span |= {"type": "numbered", "numberOfOccurrences": int(count[0])}
    elif until:
        tz = start.tzinfo if isinstance(start, datetime) else None
        span |= {"type": "endDate", "endDate": _until(until[0], tz).isoformat()}
    else:
        span["type"] = "noEnd"
    return {"pattern": pattern, "range": span}


def to_rule(rec: dict[str, Any], tz: tzinfo | None, all_day: bool) -> str:
    """`patternedRecurrence` as an RRULE; its end day's last moment in `tz` for a timed event."""
    p, span = rec.get("pattern") or {}, rec.get("range") or {}
    kind = str(p.get("type") or "")
    interval = int(p.get("interval") or 1)
    days = [ABBR[d] for d in p.get("daysOfWeek") or [] if d in ABBR]
    index = INDEX.get(str(p.get("index") or "first"), 1)
    parts: list[str]
    if kind == "daily":
        parts = ["FREQ=DAILY"]
    elif kind == "weekly":
        parts = ["FREQ=WEEKLY", f"BYDAY={','.join(days)}"] if days else ["FREQ=WEEKLY"]
        if interval > 1:
            parts.append(f"WKST={ABBR.get(str(p.get('firstDayOfWeek')), 'SU')}")
    elif kind in ("absoluteMonthly", "absoluteYearly"):
        yearly = kind == "absoluteYearly"
        parts = ["FREQ=YEARLY", f"BYMONTH={p.get('month')}"] if yearly else ["FREQ=MONTHLY"]
        parts.append(f"BYMONTHDAY={p.get('dayOfMonth')}")
    elif kind in ("relativeMonthly", "relativeYearly"):
        yearly = kind == "relativeYearly"
        parts = ["FREQ=YEARLY", f"BYMONTH={p.get('month')}"] if yearly else ["FREQ=MONTHLY"]
        if len(days) == 1:
            parts.append(f"BYDAY={index}{days[0]}")
        else:
            parts += [f"BYDAY={','.join(days)}", f"BYSETPOS={index}"]
    else:
        raise ValueError(f"Outlook repeats it in a way JIG doesn't know ({kind!r})")
    if interval > 1:
        parts.insert(1, f"INTERVAL={interval}")
    if span.get("type") == "numbered" and span.get("numberOfOccurrences"):
        parts.append(f"COUNT={int(span['numberOfOccurrences'])}")
    elif span.get("type") == "endDate" and span.get("endDate"):
        last = date.fromisoformat(str(span["endDate"])[:10])
        if all_day:
            parts.append(f"UNTIL={last:%Y%m%d}")
        else:
            end = datetime.combine(last, time(23, 59, 59), tz).astimezone(UTC)
            parts.append(f"UNTIL={end:%Y%m%dT%H%M%SZ}")
    return ";".join(parts)
