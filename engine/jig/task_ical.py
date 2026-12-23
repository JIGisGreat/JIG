"""Tasks as iCalendar's VTODO (docs/communication/calendar.md#tasks-over-caldav), for task lists
synced over CalDAV. `read` gives what JIG keeps of a VTODO; `written` gives a task's VTODO, made
over the copy last read so that what JIG has no place for (alarms, repeats, another app's own
properties) goes back as it came, and only what changed is set.

A status goes by its category, planned and open NEEDS-ACTION, active IN-PROCESS, done COMPLETED
and cancelled CANCELLED, with the status's own id in `X-JIG-STATUS`, so it comes back as it went
unless another app changed its category."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

import icalendar

from .calendar import ical, times
from .calendar.ical import EventError
from .task_statuses import Category, Statuses
from .tasks import Task

PRIORITY_OUT = {"critical": 1, "high": 3, "medium": 5, "low": 9}
STATUS_OUT: dict[Category, str] = {
    "planned": "NEEDS-ACTION",
    "open": "NEEDS-ACTION",
    "active": "IN-PROCESS",
    "done": "COMPLETED",
    "cancelled": "CANCELLED",
}
CATEGORY_IN: dict[str, Category] = {
    "NEEDS-ACTION": "open",
    "IN-PROCESS": "active",
    "COMPLETED": "done",
    "CANCELLED": "cancelled",
}
# What a VTODO gives a task, and what a change to a task sets in it.
FIELDS = ("title", "notes", "due", "status", "priority", "tags", "completed", "parent")
PRODID = ical.PRODID.replace("Calendar", "Tasks")


def todo_of(cal: icalendar.Calendar) -> icalendar.Component | None:
    """Its task: the VTODO without a RECURRENCE-ID, or else its first; None for a calendar
    without one (an event, in a calendar of both)."""
    found = cal.walk("VTODO")
    return next((t for t in found if t.get("recurrence-id") is None), found[0] if found else None)


def priority_in(v: Any) -> str | None:
    try:
        n = int(v or 0)
    except (TypeError, ValueError):
        return None
    if n <= 0:
        return None
    return "critical" if n <= 2 else "high" if n <= 4 else "medium" if n == 5 else "low"


def _when(v: Any) -> date | datetime | None:
    return getattr(v, "dt", None) if v is not None else None


def due_in(v: Any) -> str | None:
    """DUE as a task has it: a day, or a time on the user's clock (one in a zone moved here)."""
    when = _when(v)
    if when is None:
        return None
    if isinstance(when, datetime):
        if when.tzinfo is not None:
            when = when.astimezone(times.local()).replace(tzinfo=None)
        return when.strftime("%Y-%m-%dT%H:%M")
    return when.isoformat()


def _many(v: Any) -> list[Any]:
    return v if isinstance(v, list) else [] if v is None else [v]


def tags_in(todo: icalendar.Component) -> list[str]:
    out: list[str] = []
    for v in _many(todo.get("categories")):
        out += [str(c) for c in getattr(v, "cats", [v])]
    return list(dict.fromkeys(t.strip() for t in out if str(t).strip()))


def _kind(v: Any) -> str:
    return str(getattr(v, "params", {}).get("RELTYPE", "PARENT")).upper()


def parent_in(todo: icalendar.Component) -> str | None:
    """The UID of its parent: a RELATED-TO without RELTYPE, or with PARENT."""
    for v in _many(todo.get("related-to")):
        if _kind(v) == "PARENT" and str(v).strip():
            return str(v).strip()
    return None


def status_in(todo: icalendar.Component, statuses: Statuses) -> str:
    """Its status in the list's set: the one `X-JIG-STATUS` names (by id, else as `find` takes
    it) while it's still in the category STATUS says (NEEDS-ACTION covering planned and open),
    else that category's first."""
    word = str(todo.get("status") or "").strip().upper()
    category = CATEGORY_IN.get(word) or ("done" if todo.get("completed") else "open")
    own = statuses.find(str(todo.get("x-jig-status") or "").strip())
    if own and (own.category == category or (category, own.category) == ("open", "planned")):
        return own.id
    return statuses.first(category).id


def read(todo: icalendar.Component, statuses: Statuses) -> dict[str, Any]:
    """What a task takes from a VTODO, its parent as a UID (`parent_uid`)."""
    completed = _when(todo.get("completed"))
    return {
        "title": str(todo.get("summary") or "").strip() or "Task",
        "notes": str(todo.get("description") or ""),
        "due": due_in(todo.get("due")),
        "status": status_in(todo, statuses),
        "priority": priority_in(todo.get("priority")),
        "tags": tags_in(todo),
        "completed": times.instant(completed).timestamp() if completed is not None else None,
        "parent_uid": parent_in(todo),
    }


def parsed(text: str) -> tuple[str, icalendar.Component] | None:
    """A resource's task and its UID; None when it holds no task. `EventError` when it isn't
    iCalendar."""
    todo = todo_of(ical.parse(text))
    if todo is None:
        return None
    return str(todo.get("uid") or "").strip(), todo


def _set(todo: icalendar.Component, name: str, value: Any) -> None:
    todo.pop(name, None)
    if value not in (None, "", []):
        todo.add(name, value)


def _due_out(due: str | None) -> date | datetime | None:
    if not due:
        return None
    return date.fromisoformat(due) if len(due) == 10 else datetime.fromisoformat(due)


def written(t: Task, statuses: Statuses, parent_uid: str | None) -> str:
    """A task's VTODO in a calendar, over the copy last read or sent (`t.remote.ics`): only the
    fields that differ from what that copy reads as are set, and it's marked changed."""
    kept = t.remote.ics if t.remote else None
    cal: icalendar.Calendar | None = None
    todo = None
    if kept:
        try:
            cal = ical.parse(kept)
            todo = todo_of(cal)
        except EventError:
            cal = todo = None
    if cal is None or todo is None:
        cal = icalendar.Calendar()
        cal.add("prodid", PRODID)
        cal.add("version", "2.0")
        todo = icalendar.Todo()
        todo.add("uid", t.uid)
        todo.add("created", datetime.fromtimestamp(t.created, UTC).replace(microsecond=0))
        cal.add_component(todo)
        was: dict[str, Any] = {}
    else:
        was = read(todo, statuses)
    now = {**{k: getattr(t, k) for k in FIELDS}, "parent_uid": parent_uid}
    category = statuses.category(t.status)
    if now["title"] != was.get("title"):
        _set(todo, "summary", t.title)
    if now["notes"] != was.get("notes", ""):
        _set(todo, "description", t.notes)
    if now["due"] != was.get("due"):
        _set(todo, "due", _due_out(t.due))
    if now["status"] != was.get("status") or "status" not in todo:
        _set(todo, "status", STATUS_OUT[category])
    _set(todo, "x-jig-status", t.status)
    if now["priority"] != was.get("priority"):
        _set(todo, "priority", PRIORITY_OUT.get(t.priority or ""))
    if now["tags"] != was.get("tags", []):
        _set(todo, "categories", t.tags)
    if now["completed"] != was.get("completed"):
        done = (
            datetime.fromtimestamp(t.completed, UTC).replace(microsecond=0) if t.completed else None
        )
        _set(todo, "completed", done)
        _set(todo, "percent-complete", 100 if done else None)
    if parent_uid != was.get("parent_uid"):
        # Its parent's RELATED-TO is replaced; any other kind is kept.
        others = [v for v in _many(todo.get("related-to")) if _kind(v) != "PARENT"]
        todo.pop("related-to", None)
        for v in [*others, *([parent_uid] if parent_uid else [])]:
            todo.add("related-to", v)
    ical.touched(todo)
    return ical.text_of(cal)
