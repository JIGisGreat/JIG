"""Events and the agenda (docs/communication/calendar.md#operations-and-nodes), through the same
operations as the Calendar editor. An event is named by its id, an occurrence of a repeating one
by its id and when it was planned (`<id>@2026-11-09T09:00`), as List Events gives them."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ..common import FIELDS, changes_with

EVENT = (
    "An event's id, or an occurrence's (<id>@<planned start>) for one occurrence of a repeating "
    "event, from List Events"
)
CALENDAR = "A calendar's id or name, from List Calendars"


def checked(items: Any) -> list[dict[str, str]]:
    """Events and tasks, for the engine to tell those from a server whose words aren't the
    user's: a subscription's, an invitation, a synced list's task (untrusted-content.md)."""
    out = []
    for e in items if isinstance(items, list) else [items]:
        if not isinstance(e, dict):
            continue
        title = str(e.get("title") or "")
        if e.get("kind") == "task":
            out.append({"check": "task", "list": str(e.get("list") or ""), "title": title})
        elif e.get("kind", "event") == "event" and e.get("calendar"):
            organizer = str((e.get("organizer") or {}).get("email") or "")
            out.append(
                {"check": "event", "calendar": str(e["calendar"]), "organizer": organizer,
                 "title": title}
            )  # fmt: skip
    return out


WHEN = (
    "A date (YYYY-MM-DD) for an all-day event, or a date and time (YYYY-MM-DDTHH:MM) in its time "
    "zone; one with an offset (…Z, …-05:00) is moved into it"
)
END = (
    "When it ends: an all-day event's last day, or a date and time; empty keeps how long it "
    "lasts, or an hour for a new one"
)
ZONE = "An IANA time zone (America/Toronto); empty for the system's"
REPEAT = (
    "How it repeats, as an iCalendar RRULE (FREQ=WEEKLY;BYDAY=MO,WE, FREQ=MONTHLY;COUNT=6, "
    "FREQ=DAILY;UNTIL=20261231); empty for never"
)
REMINDERS = "A list of minutes before it starts, such as [10] or [1440, 30]; [] for none"
WHICH = [("this", "This Event"), ("following", "This and Following Events"), ("all", "All Events")]
RANGE_START = "The first day (YYYY-MM-DD) or time; empty for today"
EVENT_FIELDS = (
    "Each event's id (an occurrence's for a repeating event, with event, its event's id), "
    "calendar, title, description, location, start and end (an all-day event's are dates, End "
    "its last day; else wall-clock times in zone), start_at and end_at (with the user's offset), "
    "all_day, repeat (an RRULE), reminders, busy, status, url, attendees, organizer and links"
)


def _fields(new: bool) -> list[Input]:
    return [
        Input(str, id="title", default="", description="Its title"),
        Input(str, id="start", default="", subtype="date", description=WHEN),
        Input(str, id="end", default="", subtype="date", description=END),
        Input(str, id="zone", default="", description=ZONE),
        Input(str, id="description", default="", multiline=True, description="Its notes"),
        Input(str, id="location", default="", description="Where it is"),
        Input(str, id="repeat", default="", description=REPEAT),
        Input("json", id="reminders", default=[10], description=REMINDERS),
        Input(bool, id="busy", default=True, description="Whether it shows as busy, not free"),
        Input(
            "enum",
            id="status",
            options=["confirmed", "tentative", "cancelled"],
            default="confirmed",
            description="confirmed, tentative or cancelled",
        ),
        Input(str, id="url", name="URL", default="", description="A web address for it"),
        *(
            []
            if new
            else [Input(str, id="calendar", default="", description="Move it to this calendar")]
        ),
    ]


@node("communication.list_events", label="List Events", category="Communication", cache=False)
class ListEvents(Node):
    """Events from Start to End, by when they start, repeating ones as each occurrence. With
    Search, only those with it in their title, location or description; with Attendee, only
    those with one of its addresses as organizer or attendee; either with Start and End both
    empty finds events whenever they are, each once. With Event, only that event, a repeating
    one's occurrences from Start to End. Occurrences gives a repeating event's first or last
    from Start to End only. Outputs the events and how many.
    """

    calendars = Input(
        "json",
        default=[],
        description="A list of calendars' ids or names, from List Calendars; [] for every one",
    )
    start = Input(str, default="", subtype="date", description=RANGE_START)
    end = Input(
        str,
        default="",
        subtype="date",
        description="The last day (YYYY-MM-DD, included) or a time; empty for 30 days on",
    )
    search = Input(str, default="", description="Text in the title, location or description")
    event = Input(
        str,
        default="",
        description="An event's id: only that event, a repeating one's occurrences; empty for all",
    )
    attendee = Input(
        str,
        default="",
        description="Email addresses, commas between: only events with one of them as organizer "
        "or attendee; empty for any",
    )
    occurrences = Input(
        "enum",
        options=[("all", "All"), ("first", "First"), ("last", "Last")],
        default="all",
        description="A repeating event's occurrences from Start to End: all of them, or only "
        "its first or its last",
    )
    events = Output("json", description=EVENT_FIELDS)
    count = Output(int)

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return checked((outputs or {}).get("events"))

    async def run(
        self,
        calendars: Any,
        start: str,
        end: str,
        search: str,
        event: str,
        attendee: str,
        occurrences: str,
    ) -> dict:
        found = await self.ctx.ops.list_events(
            calendars or None, start, end, search, event, attendee, occurrences
        )
        return {"events": found, "count": len(found)}


@node("communication.get_event", label="Get Event", category="Communication", cache=False)
class GetEvent(Node):
    """One event, or one occurrence of a repeating event, with its history (who changed what)
    and the runs its automations' Calendar event triggers started."""

    event = Input(str, description=EVENT)
    out = Output("json", id="event", name="Event")

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return checked((outputs or {}).get("event"))

    async def run(self, event: str) -> dict:
        return {"event": await self.ctx.ops.get_event(event.strip())}


@node(
    "communication.create_event",
    label="Create Event",
    category="Communication",
    side_effects="Adds an event",
)
class CreateEvent(Node):
    """A new event in a calendar, its first local one when Calendar is empty. Start is a date
    for an all-day event, or a date and time; the fields picked as sockets set the rest
    (reminders are its calendar's unless given). Outputs the event and its id."""

    title = Input(str, default="Event", description="Its title")
    start = Input(str, default="", subtype="date", description=WHEN)
    end = Input(str, default="", subtype="date", description=END)
    calendar = Input(
        str, default="", suggest="calendars", description=CALENDAR + "; empty for the first local"
    )
    fields = Items(fields=_fields(True)[3:], description=FIELDS)
    out = Output("json", id="event", name="Event")
    event_id = Output(str, id="id", name="ID")

    async def run(
        self, title: str, start: str, end: str, calendar: str, fields: dict[str, Any]
    ) -> dict:
        data = {"title": title, "start": start, "calendar": calendar.strip() or None, **fields}
        if end.strip():
            data["end"] = end
        made = await self.ctx.ops.create_event(data, self.ctx.cause)
        return {"event": made, "id": made["id"]}


@node(
    "communication.update_event",
    label="Update Event",
    category="Communication",
    side_effects="Changes an event",
)
class UpdateEvent(Node):
    """Change an event: the fields picked as sockets, and Changes, what to set (title,
    description, location; start, end and zone; repeat, an RRULE; reminders, minutes before;
    busy; status; url; calendar, to move it). For an occurrence of a repeating event, Which
    says what changes: This Event, This and Following Events (the rule split in two, the later
    part a new event) or All Events (a time moved by as much as the occurrence's). Outputs the
    event, or the occurrence, and its id."""

    event = Input(str, description=EVENT)
    which = Input(
        "enum",
        options=WHICH,
        default="this",
        description="For an occurrence: this, following or all; an event's own id changes all",
    )
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(fields=_fields(False), description=FIELDS)
    out = Output("json", id="event", name="Event")
    event_id = Output(str, id="id", name="ID")

    async def run(self, event: str, which: str, changes: Any, fields: dict[str, Any]) -> dict:
        done = await self.ctx.ops.update_event(
            event.strip(), changes_with(changes, fields), which, self.ctx.cause
        )
        return {"event": done, "id": done["id"]}


@node(
    "communication.delete_event",
    label="Delete Event",
    category="Communication",
    side_effects="Deletes an event",
)
class DeleteEvent(Node):
    """Delete an event, or for an occurrence of a repeating one, This Event, This and Following
    Events, or All Events. Outputs the id given."""

    event = Input(str, description=EVENT)
    which = Input(
        "enum",
        options=WHICH,
        default="this",
        description="For an occurrence: this, following or all; an event's own id deletes all",
    )
    out = Output(str, id="event", name="Event")

    async def run(self, event: str, which: str) -> dict:
        await self.ctx.ops.delete_event(event.strip(), which, self.ctx.cause)
        return {"event": event.strip()}


@node(
    "communication.agenda",
    label="Agenda",
    category="Communication",
    icon="lucide:calendar-days",
    cache=False,
)
class Agenda(Node):
    """Everything dated from Start to End, as the Calendar editor shows it: events, tasks due,
    automations' upcoming runs and contacts' birthdays, by when they start. Each item has its
    kind (event, task, automation or birthday), id, title, start, end and all_day, and its own
    fields: an event's as List Events gives them, a task's list, status_name and done, a
    birthday's address_book and age (when its year is known). What's on today is Agenda with
    both empty."""

    start = Input(str, default="", subtype="date", description=RANGE_START)
    end = Input(
        str,
        default="",
        subtype="date",
        description="The last day (YYYY-MM-DD, included) or a time; empty for Start's day",
    )
    items = Output("json")
    count = Output(int)

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return checked((outputs or {}).get("items"))

    async def run(self, start: str, end: str) -> dict:
        found = await self.ctx.ops.agenda(start, end)
        return {"items": found, "count": len(found)}
