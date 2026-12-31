"""Calendars and their events (docs/communication/calendar/README.md): calendars as files
(`calendars.py`), events as records in the database (`events.py`) kept in iCalendar's model
(`ical.py`), repeating events' occurrences worked out when asked (`occurrences.py`) and changed
one, some or all at a time (`series.py`), their times (`times.py`), and the reminders and
triggers' times they bring (`moments.py`)."""

from . import ical, moments, occurrences, series, times
from .calendars import KINDS, Calendar, CalendarStore, subscribed_address
from .events import EventStore, event_json, occurrence_json
from .ical import FIELDS, EventError

__all__ = [
    "FIELDS",
    "KINDS",
    "Calendar",
    "CalendarStore",
    "EventError",
    "EventStore",
    "event_json",
    "ical",
    "moments",
    "occurrence_json",
    "occurrences",
    "series",
    "subscribed_address",
    "times",
]
