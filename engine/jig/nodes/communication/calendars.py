"""Calendars (docs/communication/calendar.md#operations-and-nodes), through the same operations as
the Calendar editor: local, accounts' and subscribed calendars, syncing one, and iCalendar
files."""

from pathlib import Path
from typing import Any

from ...calendar import KINDS
from ...messages import Message
from ...node import Input, Items, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions
from ..common import FIELDS, FILE, FOLDER, changes_with, icon_field, if_exists_inputs, join, saved

CALENDAR = "A calendar's id or name, from List Calendars"
REMINDERS = (
    "Its new events' reminders: a list of minutes before they start, such as [10] or [60, 10]"
)
URL = "A subscribed calendar's iCalendar address, webcal:// or https://"
ACCOUNT_URL = (
    "A subscribed calendar's iCalendar address (webcal:// or https://), or an account's "
    "calendar's address on its server, as List Accounts' left_out or List Calendars gives it"
)


@suggestions("calendars")
async def calendar_ids(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [
        {"value": c["id"], "label": c["name"], "detail": Message(c["label"])}
        for c in ops.list_calendars()
    ]


@node("communication.list_calendars", label="List Calendars", category="Communication", cache=False)
class ListCalendars(Node):
    """Every calendar: each one's id, name, colour, icon, kind (local, kept only in JIG;
    account, one of an account's calendars synced both ways over CalDAV every refresh minutes,
    with its account, account_name and unsent deletions; or subscribed, fetched from its url
    every refresh minutes), read_only, its new events' reminders (minutes before), whether JIG
    gives them (remind_here), and its last fetch or sync and error."""

    calendars = Output("json")
    ids = Output("json")

    def run(self) -> dict:
        found = self.ctx.ops.list_calendars()
        return {"calendars": found, "ids": [c["id"] for c in found]}


@node(
    "communication.create_calendar",
    label="Create Calendar",
    category="Communication",
    side_effects="Adds a calendar",
)
class CreateCalendar(Node):
    """A new calendar: Local, its events kept only in JIG; Account, one of an account's
    calendars on its server, synced both ways (they're added when the account is ready, so this
    brings back one that was deleted, left out); or Subscribed to an iCalendar address, fetched
    now and every hour, whose events can't be changed in JIG. Outputs its id."""

    kind = Input(
        "enum",
        options=list(KINDS.items()),
        default="local",
        description="local; account, an account's calendar; or subscribed to an address",
    )
    calendar_name = Input(str, id="name", name="Name", default="Calendar", description="Its name")
    account = Input(
        str,
        suggest="accounts",
        description="The account whose calendar it is, from List Accounts",
        usage_by_menu=("kind", ["account"]),
    )
    url = Input(
        str, name="URL", description=ACCOUNT_URL, usage_by_menu=("kind", ["subscribed", "account"])
    )
    calendar = Output(str)

    async def run(self, kind: str, name: str, account: str, url: str) -> dict:
        data = {
            "kind": kind,
            "name": name,
            "account": account.strip() if kind == "account" else None,
            "url": url.strip() if kind != "local" else None,
        }
        made = await self.ctx.ops.create_calendar(data, self.ctx.cause)
        return {"calendar": made["id"]}


@node(
    "communication.update_calendar",
    label="Update Calendar",
    category="Communication",
    side_effects="Changes a calendar",
)
class UpdateCalendar(Node):
    """Change a calendar: the fields picked as sockets, and Changes, what to set (name; colour,
    primary, accent or #rrggbb; icon; reminders, a list of minutes before its new events start;
    remind_here, whether JIG gives its reminders; a subscribed one's url, fetched again; and
    refresh, minutes between a subscribed one's fetches or an account's one's syncs). Its kind
    stays, and an account's calendar its address. Outputs its id."""

    calendar = Input(str, suggest="calendars", description=CALENDAR)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            Input(str, id="name", default="", description="The calendar's name"),
            Input(str, id="colour", default="", description="primary, accent or #rrggbb"),
            icon_field(),
            Input("json", id="reminders", default=[10], description=REMINDERS),
            Input(
                bool,
                id="remind_here",
                default=True,
                description="Whether JIG gives its reminders; off when another app does",
            ),
            Input(str, id="url", name="URL", default="", description=URL),
            Input(
                int,
                id="refresh",
                default=60,
                min=5,
                description="Minutes between a subscribed calendar's fetches, or an account's "
                "calendar's syncs",
            ),
        ],
        description=FIELDS,
    )
    out = Output(str, id="calendar", name="Calendar")

    async def run(self, calendar: str, changes: Any, fields: dict[str, Any]) -> dict:
        done = await self.ctx.ops.update_calendar(
            calendar.strip(), changes_with(changes, fields), self.ctx.cause
        )
        return {"calendar": done["id"]}


@node(
    "communication.delete_calendar",
    label="Delete Calendar",
    category="Communication",
    side_effects="Deletes a calendar and its events",
)
class DeleteCalendar(Node):
    """Delete a calendar and every event in it. An account's calendar is only left out of JIG,
    kept on its server and not added again (Create Calendar brings it back); its changes are
    sent first, and it fails if they can't be, unless Discard Unsent. Outputs its id and how
    many events went."""

    calendar = Input(str, suggest="calendars", description=CALENDAR)
    discard = Input(
        bool,
        name="Discard Unsent",
        default=False,
        description="Delete an account's even if its changes not yet sent can't go now, "
        "losing them",
    )
    out = Output(str, id="calendar", name="Calendar")
    events = Output(int)

    async def run(self, calendar: str, discard: bool) -> dict:
        gone = await self.ctx.ops.delete_calendar(calendar.strip(), self.ctx.cause, discard)
        return {"calendar": gone["id"], "events": gone["events"]}


@node(
    "communication.sync_calendar",
    label="Sync Calendar",
    category="Communication",
    icon="lucide:refresh-cw",
    side_effects="Fetches a subscribed calendar's events, or syncs an account's",
    slow=True,
)
class SyncCalendar(Node):
    """Fetch a subscribed calendar now rather than when it's due, or sync an account's both
    ways: JIG's changes sent, then the server's taken. Outputs how many events were added,
    changed and removed here, and for an account's calendar how many changes were sent and how
    many conflicts kept the server's copy (0 for a subscribed one)."""

    calendar = Input(str, suggest="calendars", description=CALENDAR)
    added = Output(int)
    changed = Output(int)
    removed = Output(int)
    sent = Output(int)
    conflicts = Output(int)

    async def run(self, calendar: str) -> dict:
        got = await self.ctx.ops.sync_calendar(calendar.strip(), self.ctx.cause)
        keys = ("added", "changed", "removed", "sent", "conflicts")
        return {k: got.get(k, 0) for k in keys}


@node(
    "communication.import_calendar",
    label="Import Calendar",
    category="Communication",
    side_effects="Adds or changes events",
)
class ImportCalendar(Node):
    """Read an iCalendar (.ics) file, or iCalendar text, into a calendar. Events already in it,
    by their UID, are updated rather than doubled, so importing again is safe. Outputs how many
    events were added and changed."""

    calendar = Input(str, suggest="calendars", description=CALENDAR)
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(str, default="", subtype="file_path", folder="folder", description=FILE)
    text = Input(
        str,
        default="",
        multiline=True,
        description="iCalendar text to import instead of a file; empty to read the file",
    )
    out = Output(str, id="calendar", name="Calendar")
    added = Output(int)
    changed = Output(int)

    async def run(self, calendar: str, folder: str, file: str, text: str) -> dict:
        path = join(self.ctx, folder, file) if file.strip() and not text.strip() else ""
        got = await self.ctx.ops.import_calendar(calendar.strip(), path, text, self.ctx.cause)
        return {"calendar": got["calendar"], "added": got["added"], "changed": got["changed"]}


@node(
    "communication.export_calendar",
    label="Export Calendar",
    category="Communication",
    side_effects="Writes a file",
)
class ExportCalendar(Node):
    """Write a calendar's events to an iCalendar (.ics) file, which other calendar apps import.
    If the file is there, If Exists overwrites it, saves under the next numbered name or stops
    with an error. Outputs the file written: its path, folder and name."""

    calendar = Input(str, suggest="calendars", description=CALENDAR)
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str, default="calendar.ics", subtype="file_path", folder="folder", description=FILE
    )
    if_exists, delimiter, padding = if_exists_inputs()
    written = Output(str, id="path", name="Path")
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)

    async def run(
        self, calendar: str, folder: str, file: str, if_exists: str, delimiter: str, padding: int
    ) -> dict:
        path = await self.ctx.ops.export_calendar(
            calendar.strip(),
            join(self.ctx, folder, file),
            self.ctx.cause,
            if_exists,
            padding,
            delimiter,
        )
        return saved(Path(path))
