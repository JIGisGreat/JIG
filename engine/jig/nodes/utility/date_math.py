"""Date arithmetic (docs/nodes/dates.md#date-and-time): adding and subtracting time, the start of
a day, week, month or year, and the time between two dates."""

import calendar
from collections.abc import Callable
from datetime import datetime, timedelta

from ...node import Input, Node, Output, node
from ..common import When, instant, read_date
from .dates import DATE, local, out_of_range, write_date

UNITS = [
    ("seconds", "Seconds"),
    ("minutes", "Minutes"),
    ("hours", "Hours"),
    ("days", "Days"),
    ("weeks", "Weeks"),
    ("months", "Months"),
    ("years", "Years"),
]
OPERATIONS = [
    ("add", "Add"),
    ("subtract", "Subtract"),
    ("start_of", "Start Of"),
]
SECONDS = {"seconds": 1, "minutes": 60, "hours": 3600, "days": 86400, "weeks": 604800}
CLOCK = ("seconds", "minutes", "hours")


def _on_wall_clock(when: When, change: Callable[..., When]) -> When:
    """change made to a date as its clock reads: a time in the engine's time zone comes back with
    the zone's offset then, so 09:00 a day later is 09:00 across a clock change."""
    if isinstance(when, datetime) and when.tzinfo and local(when):
        moved = change(when.replace(tzinfo=None))
        assert isinstance(moved, datetime)  # a time stays a time
        return moved.astimezone()
    return change(when)


def _add_months(when: When, months: int) -> When:
    """months added, the day kept or, past the new month's end, its last."""
    m = when.month - 1 + months
    year, month = when.year + m // 12, m % 12 + 1
    if not 1 <= year <= 9999:
        raise OverflowError(f"year {year}")
    return when.replace(
        year=year, month=month, day=min(when.day, calendar.monthrange(year, month)[1])
    )


def add(when: When, amount: float, unit: str) -> When:
    """amount of a unit added: seconds, minutes and hours as time passes, days and longer as the
    calendar and the clock read. A date alone stays one for whole days and longer."""
    if unit in ("months", "years"):
        if not float(amount).is_integer():
            raise ValueError(f"{unit.capitalize()} are added whole: Amount is {amount}")
        months = int(amount) * (12 if unit == "years" else 1)
        return _on_wall_clock(when, lambda t: _add_months(t, months))
    delta = timedelta(seconds=amount * SECONDS[unit])
    if not isinstance(when, datetime):
        if unit in CLOCK or delta % timedelta(days=1):
            when = datetime(when.year, when.month, when.day)
        else:
            return when + delta
    if unit in CLOCK:
        moved = when + delta
        return moved.astimezone() if when.tzinfo and local(when) else moved
    return _on_wall_clock(when, lambda t: t + delta)


def start_of(when: When, unit: str) -> When:
    """The first moment of the second, minute, hour, day, week (a Monday), month or year a date
    is in. A date alone stays one."""

    def floor(t: When) -> When:
        if isinstance(t, datetime):
            t = t.replace(microsecond=0)
            if unit == "seconds":
                return t
            t = t.replace(second=0)
            if unit == "minutes":
                return t
            t = t.replace(minute=0)
            if unit == "hours":
                return t
            t = t.replace(hour=0)
        if unit in (*CLOCK, "days"):
            return t
        if unit == "weeks":
            return t - timedelta(days=t.weekday())
        return t.replace(day=1) if unit == "months" else t.replace(month=1, day=1)

    return _on_wall_clock(when, floor)


def _walls(a: When, b: When) -> tuple[datetime, datetime]:
    """Two dates as their clocks read: in the offset they share, else in the engine's time zone."""
    a, b = instant(a), instant(b)
    if a.utcoffset() == b.utcoffset():
        return a.replace(tzinfo=None), b.replace(tzinfo=None)
    return a.astimezone().replace(tzinfo=None), b.astimezone().replace(tzinfo=None)


def difference(start: When, end: When, unit: str) -> float:
    """The time from start to end in a unit, less than 0 when end is first: seconds to hours as
    time passes, days and weeks by the clock, and months and years whole, as a spreadsheet's
    DATEDIF counts them."""
    if unit in CLOCK:
        return (instant(end) - instant(start)).total_seconds() / SECONDS[unit]
    a, b = _walls(start, end)
    if unit in SECONDS:
        return (b - a).total_seconds() / SECONDS[unit]
    months = (b.year - a.year) * 12 + b.month - a.month
    rest_a, rest_b = (a.day, a.time()), (b.day, b.time())
    if months > 0 and rest_b < rest_a:
        months -= 1
    elif months < 0 and rest_b > rest_a:
        months += 1
    return float(months if unit == "months" else int(months / 12))


@node("utility.date_math", label="Date Math", category="Date", cache=False)
class DateMath(Node):
    """Time added to or subtracted from a date, or the start of its day, week, month or year.
    Days and longer go by the calendar and the clock (09:00 a day later is 09:00), and a month
    later than January 31 is the last day of February."""

    when = Input(str, id="date", name="Date", subtype="date", description=DATE)
    operation = Input(
        "enum",
        options=OPERATIONS,
        description="Add, Subtract, or Start Of: the first moment of the Unit the date is in",
    )
    amount = Input(
        float,
        default=1.0,
        description="How many of the Unit; months and years are whole",
        usage_by_menu=("operation", ["add", "subtract"]),
    )
    unit = Input(
        "enum",
        options=UNITS,
        default="days",
        description="What Amount counts, or what Start Of starts: a week starts on a Monday",
    )
    result = Output(str, id="date", name="Date")

    def run(self, date: str, operation: str, amount: float, unit: str) -> dict:
        when = read_date(date)
        try:
            if operation == "start_of":
                result = start_of(when, unit)
            else:
                result = add(when, amount if operation == "add" else -amount, unit)
        except OverflowError as e:
            raise out_of_range(e) from None
        return {"date": write_date(result)}


@node("utility.date_difference", label="Date Difference", category="Date", cache=False)
class DateDifference(Node):
    """The time from Start to End in a Unit, negative when End is first. Days and weeks go by the
    clock, so a day across a clock change is 1, and months and years count whole ones."""

    start = Input(str, subtype="date", description=DATE)
    end = Input(str, subtype="date", description=DATE)
    unit = Input(
        "enum",
        options=UNITS,
        default="days",
        description="What the difference is counted in; months and years count whole ones",
    )
    result = Output(float, id="difference", name="Difference")

    def run(self, start: str, end: str, unit: str) -> dict:
        return {"difference": difference(read_date(start), read_date(end), unit)}
