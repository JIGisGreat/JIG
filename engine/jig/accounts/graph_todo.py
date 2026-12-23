"""To Do's tasks as iCalendar's VTODO, and back (docs/communication/accounts.md#microsoft-graph): a
Graph task becomes the VTODO a CalDAV server would give (`task_ical.py` reads it), and a VTODO
JIG writes becomes Graph's fields. Both copies of a task, JIG's and the server's, are turned into
Graph's fields the same way, so what's sent is only what differs, and what To Do has that JIG
doesn't use (an HTML body, a reminder, steps, a repeat) is left alone.

To Do has fewer places than JIG: five states and three importances, no subtasks. What JIG keeps
beyond them goes in an open extension on the task, `EXTENSION`: the status's own id and its
category's word (so a cancelled task, done in To Do, comes back cancelled), the priority, the
task's UID and its parent's. Each is believed only while To Do's own field still agrees, as
`X-JIG-STATUS` is over CalDAV. Due is a day, or a time on the user's clock, written in their
zone by its Windows name."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Any

import icalendar

from .. import task_ical
from ..calendar import ical, times
from ..calendar.windows_zones import to_windows
from ..mail.bodies import text_of_html
from .graph_events import local_zone, utc, zone_of

# How a task is asked for: whole, with its extensions, where JIG's is. To Do refuses a `$select`
# beside the `$expand`, and a delta query either.
READ = "$expand=extensions"
EXTENSION = "ca.jig.task"
OPEN_TYPE = "microsoft.graph.openTypeExtension"
STATUS_IN = {
    "notStarted": "NEEDS-ACTION",
    "inProgress": "IN-PROCESS",
    "waitingOnOthers": "IN-PROCESS",
    "completed": "COMPLETED",
    "deferred": "NEEDS-ACTION",
}
STATUS_OUT = {
    "NEEDS-ACTION": "notStarted",
    "IN-PROCESS": "inProgress",
    "COMPLETED": "completed",
    "CANCELLED": "completed",
}
IMPORTANCE_OUT = {"critical": "high", "high": "high", "medium": "normal", "low": "low"}
IMPORTANCE_IN = {"high": "high", "low": "low"}
# What JIG keeps in its extension.
KEPT = ("status", "state", "priority", "uid", "parent")
# Tasks' UIDs, made from their Graph ids, for those made in To Do.
SPACE = uuid.UUID("0d5b8f0e-6a43-4c47-9a0e-6b1d2f7c9e15")


@dataclass
class Outgoing:
    """A task as Graph's fields, and what goes in JIG's extension."""

    fields: dict[str, Any]
    kept: dict[str, str] = field(default_factory=dict)


def uid_of(id: str) -> str:
    return uuid.uuid5(SPACE, id).hex


def extension_of(t: dict[str, Any]) -> dict[str, Any] | None:
    """JIG's extension on a task, if it has one."""
    for x in t.get("extensions") or []:
        if isinstance(x, dict) and (
            x.get("extensionName") == EXTENSION or str(x.get("id") or "").endswith(EXTENSION)
        ):
            return x
    return None


def _notes(body: Any) -> str:
    body = body if isinstance(body, dict) else {}
    text = str(body.get("content") or "")
    if str(body.get("contentType") or "").lower() == "html":
        return text_of_html(text)
    return text.replace("\r\n", "\n").strip()


def _due_in(given: Any) -> date | datetime | None:
    """Graph's due as a day when it's midnight in the zone it's given in or on the user's clock,
    else a time on the user's clock."""
    if not isinstance(given, dict) or not given.get("dateTime"):
        return None
    try:
        at = datetime.fromisoformat(str(given["dateTime"])[:19])
    except ValueError:
        return None
    if at.time() == datetime.min.time():
        return at.date()
    here = at.replace(tzinfo=zone_of(given.get("timeZone"))).astimezone(times.local())
    here = here.replace(tzinfo=None)
    return here.date() if here.time() == datetime.min.time() else here


def _due_out(due: str | None) -> dict[str, str] | None:
    if not due:
        return None
    zone = to_windows(local_zone())
    at = f"{due}T00:00:00" if len(due) == 10 else f"{due}:00"[:19]
    return {"dateTime": at, "timeZone": zone}


def _instant(given: Any) -> datetime | None:
    if not isinstance(given, dict) or not given.get("dateTime"):
        return None
    try:
        at = datetime.fromisoformat(str(given["dateTime"])[:19])
    except ValueError:
        return None
    return at.replace(tzinfo=zone_of(given.get("timeZone"))).astimezone(UTC)


def to_ical(t: dict[str, Any]) -> str:
    """A Graph task as a VTODO in a calendar, as a CalDAV server would give it."""
    kept = extension_of(t) or {}
    status = str(t.get("status") or "notStarted")
    word = STATUS_IN.get(status, "NEEDS-ACTION")
    if word == "COMPLETED" and kept.get("state") == "CANCELLED":
        word = "CANCELLED"
    importance = str(t.get("importance") or "normal")
    priority = str(kept.get("priority") or "")
    if IMPORTANCE_OUT.get(priority) != importance:
        priority = IMPORTANCE_IN.get(importance, "")
    cal = icalendar.Calendar()
    cal.add("prodid", task_ical.PRODID)
    cal.add("version", "2.0")
    todo = icalendar.Todo()
    todo.add("uid", str(kept.get("uid") or "") or uid_of(str(t.get("id") or "")))
    if created := utc(t.get("createdDateTime")):
        todo.add("created", created)
    todo.add("summary", str(t.get("title") or ""))
    if notes := _notes(t.get("body")):
        todo.add("description", notes)
    if (due := _due_in(t.get("dueDateTime"))) is not None:
        todo.add("due", due)
    todo.add("status", word)
    # Deferred is a plan, which the list's statuses take by its category's name.
    own = str(kept.get("status") or "") or ("planned" if status == "deferred" else "")
    if own:
        todo.add("x-jig-status", own)
    if priority:
        todo.add("priority", task_ical.PRIORITY_OUT[priority])
    tags = [str(c) for c in t.get("categories") or [] if str(c).strip()]
    if tags:
        todo.add("categories", tags)
    if word == "COMPLETED" and (done := _instant(t.get("completedDateTime"))):
        todo.add("completed", done.replace(microsecond=0))
    if kept.get("parent"):
        todo.add("related-to", str(kept["parent"]))
    cal.add_component(todo)
    return ical.text_of(cal)


def from_ical(text: str) -> Outgoing:
    """A VTODO as Graph's fields, every one there so a field taken away is cleared, and JIG's
    extension. Raises `ValueError` for one without a task, `EventError` for one unreadable."""
    found = task_ical.parsed(text)
    if found is None:
        raise ValueError("it holds no task")
    uid, todo = found
    word = str(todo.get("status") or "NEEDS-ACTION").strip().upper()
    status = STATUS_OUT.get(word, "notStarted")
    priority = task_ical.priority_in(todo.get("priority")) or ""
    completed = getattr(todo.get("completed"), "dt", None)
    done = None
    if status == "completed" and isinstance(completed, datetime):
        at = times.instant(completed).astimezone(UTC)
        done = {"dateTime": at.strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": "UTC"}
    fields = {
        "title": str(todo.get("summary") or "").strip() or "Task",
        "body": {"content": str(todo.get("description") or ""), "contentType": "text"},
        "dueDateTime": _due_out(task_ical.due_in(todo.get("due"))),
        "status": status,
        "importance": IMPORTANCE_OUT.get(priority, "normal"),
        "categories": task_ical.tags_in(todo),
        "completedDateTime": done,
    }
    kept = {
        "status": str(todo.get("x-jig-status") or ""),
        "state": word,
        "priority": priority,
        "uid": uid,
        "parent": task_ical.parent_in(todo) or "",
    }
    return Outgoing(fields, kept)
