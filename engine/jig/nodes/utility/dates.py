"""The date and time (docs/nodes/dates.md#date-and-time): now, a date's parts and names, a date
made from parts, and dates read from and written as text in any form."""

import re
from datetime import datetime, timedelta

from ...node import Input, Node, Output, node
from ...operations.errors import Invalid
from ..common import When, now, read_date

DATE = (
    "A date (2026-10-19) or a date and time (2026-10-19T09:30), with an offset (-04:00, Z) or "
    "without one for the engine's time zone, as Current Time gives. Empty is now"
)
MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# A Format's codes for a time of day: without one, Parse Date gives a date alone.
_TIME_CODES = re.compile(r"%[-#]?[HIMSfpzXcTRr]")


def write_date(when: When) -> str:
    """A date as ISO 8601 text: a date alone as one, a time to the second."""
    if isinstance(when, datetime):
        return when.isoformat(timespec="microseconds" if when.microsecond else "seconds")
    return when.isoformat()


def local(when: datetime) -> bool:
    """Whether an aware time is in the engine's time zone."""
    return when.utcoffset() == when.astimezone().utcoffset()


def out_of_range(e: Exception) -> ValueError:
    return ValueError(f"the date would be out of range, before year 1 or after 9999 ({e})")


@node(
    "utility.current_time", label="Current Time", category="Date", icon="lucide:clock", cache=False
)
class CurrentTime(Node):
    """The date and time now, in the engine's time zone: as ISO 8601 (2026-10-05T09:30:00+01:00),
    the date and the time on their own, the day of the week and the time zone."""

    when = Output(str, id="iso", name="Date and Time")
    date = Output(str)
    time = Output(str)
    weekday = Output(str)
    timezone = Output(str, id="timezone", name="Time Zone")

    def run(self) -> dict:
        t = now()
        return {
            "iso": write_date(t),
            "date": t.date().isoformat(),
            "time": t.strftime("%H:%M"),
            "weekday": WEEKDAYS[t.weekday()],
            "timezone": t.tzname() or "",
        }


@node("utility.separate_date", label="Separate Date", category="Date", cache=False)
class SeparateDate(Node):
    """A date's parts as numbers, and its month's and weekday's names. A date alone is at
    midnight. Week is the ISO 8601 week, which starts on a Monday."""

    when = Input(str, id="date", name="Date", subtype="date", description=DATE)
    year = Output(int)
    month = Output(int, description="1 for January to 12")
    day = Output(int)
    hour = Output(int, description="0 to 23")
    minute = Output(int)
    second = Output(int)
    month_name = Output(str, description="January to December")
    weekday = Output(str, description="Monday to Sunday")
    weekday_number = Output(int, description="1 for Monday to 7 for Sunday")
    day_of_year = Output(int, description="1 for January 1")
    week = Output(int, description="The ISO 8601 week, 1 to 53, its days Monday to Sunday")
    hour_12 = Output(int, name="Hour (12-Hour)", description="12, then 1 to 11")
    am_pm = Output(str, name="a.m./p.m.", description="a.m. or p.m.")
    timezone = Output(
        str, name="Time Zone", description="The date's offset from UTC (-04:00), or empty"
    )

    def run(self, date: str) -> dict:
        d = read_date(date)
        t = d if isinstance(d, datetime) else datetime(d.year, d.month, d.day)
        return {
            "year": t.year,
            "month": t.month,
            "day": t.day,
            "hour": t.hour,
            "minute": t.minute,
            "second": t.second,
            "month_name": MONTHS[t.month - 1],
            "weekday": WEEKDAYS[t.weekday()],
            "weekday_number": t.isoweekday(),
            "day_of_year": t.timetuple().tm_yday,
            "week": t.isocalendar().week,
            "hour_12": t.hour % 12 or 12,
            "am_pm": "a.m." if t.hour < 12 else "p.m.",
            "timezone": t.strftime("%:z") if t.tzinfo else "",
        }


@node("utility.combine_date", label="Combine Date", category="Date")
class CombineDate(Node):
    """A date from its parts, as a spreadsheet's DATE has it: a part past its end carries into
    the next (Month 13 is January of the next year), and Day 0 is the month before's last day."""

    year = Input(int, default=2000, min=1, max=9999, description="1 to 9999")
    month = Input(int, default=1, description="1 for January; past 12 or under 1 changes the year")
    day = Input(int, default=1, description="Past the month's last day or under 1 changes it")
    hour = Input(int, description="0 to 23; past them changes the day")
    minute = Input(int, description="0 to 59; past them changes the hour")
    second = Input(int, description="0 to 59; past them changes the minute")
    date_time = Output(str, name="Date and Time", description="As 2026-10-19T09:30:00")
    when = Output(str, id="date", name="Date", description="The date alone, as 2026-10-19")

    def run(self, year: int, month: int, day: int, hour: int, minute: int, second: int) -> dict:
        try:
            months = year * 12 + month - 1
            t = datetime(months // 12, months % 12 + 1, 1) + timedelta(
                days=day - 1, hours=hour, minutes=minute, seconds=second
            )
        except (ValueError, OverflowError) as e:
            raise out_of_range(e) from None
        return {"date_time": write_date(t), "date": t.date().isoformat()}


@node("utility.parse_date", label="Parse Date", category="Date")
class ParseDate(Node):
    """A date written in any form, read as ISO 8601 for the date nodes, with Format
    saying how it's written: 19/10/2026 with %d/%m/%Y."""

    text = Input(str, description="The date as written")
    format = Input(
        str,
        description=(
            "How it's written, in Python's strftime codes: %Y year, %m month, %d day, %B month's "
            "name, %b its first three letters, %H hour, %I hour of 12, %p AM or PM, %M minute, %S "
            "second, %z offset. Empty reads ISO 8601. Without a time's codes it gives a date alone"
        ),
    )
    when = Output(str, id="date", name="Date")

    def run(self, text: str, format: str) -> dict:
        if not format:
            if not text.strip():
                raise Invalid("Text is empty")
            return {"date": write_date(read_date(text))}
        try:
            t = datetime.strptime(text.strip(), format)
        except ValueError as e:
            raise Invalid(
                "{text} isn't written as {format}: {error}",
                text=repr(text),
                format=repr(format),
                error=e,
            ) from None
        return {"date": write_date(t if _TIME_CODES.search(format) else t.date())}


@node("utility.format_date", label="Format Date", category="Date", cache=False)
class FormatDate(Node):
    """A date written as text, as Format says: Monday, October 19, 2026 with %A, %B %d, %Y."""

    when = Input(str, id="date", name="Date", subtype="date", description=DATE)
    format = Input(
        str,
        default="%A, %B %d, %Y",
        description=(
            "Python's strftime codes: %Y year, %m month, %d day, %B month's name, %b its first "
            "three letters, %A weekday's name, %a its first three, %H hour, %I hour of 12, %p AM "
            "or PM, %M minute, %S second, %j day of the year, %V ISO week, %z offset, %% a %"
        ),
    )
    string = Output(str)

    def run(self, date: str, format: str) -> dict:
        return {"string": read_date(date).strftime(format)}
