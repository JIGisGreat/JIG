"""A task's history in words (docs/automation/tasks.md#model): what a change did, "Marked
done", "Assigned to you", "Changed the title and the notes", each a message the editor translates
(docs/architecture/i18n/engine.md#the-engines-messages), and a task carried to another set of
statuses with the change recorded, as a shipped list put back does."""

from __future__ import annotations

from typing import Any

from .change_history import changed, entry, then
from .messages import Message, msg
from .task_statuses import DEFAULT, Status, Statuses
from .tasks import HISTORY_KEPT, Task, TaskList

FIELD_WORDS = {
    "title": msg("the title"),
    "notes": msg("the notes"),
    "due": msg("the due date"),
    "priority": msg("the priority"),
    "tags": msg("the tags"),
    "icon": msg("the icon"),
    "icon_colour": msg("the icon"),
    "links": msg("the links"),
    "run": msg("the workflow"),
    "inputs": msg("the workflow's inputs"),
}
# A status of the default set's, by its name, read as words.
SET_TO = {
    "Planned": msg("Set to planned"),
    "To Do": msg("Set to to do"),
    "Doing": msg("Set to doing"),
    "For Review": msg("Set to for review"),
    "Approved": msg("Set to approved"),
    "Done": msg("Set to done"),
    "On Hold": msg("Set to on hold"),
    "Cancelled": msg("Set to cancelled"),
}
assert set(SET_TO) == {s.name for s in DEFAULT}


def status_text(was: Status | None, now: Status | None) -> Message | None:
    """ "Marked done", "Reopened", "Set to on hold", "Set to “Shipped”": the default set's names
    read as words, a list's own as its names."""
    if now is None:
        return None
    if now.category == "done" and now.name == "Done":
        return Message("Marked done")
    if was and was.category in ("done", "cancelled") and now.category == "open":
        return Message("Reopened")
    if now.name in SET_TO:
        return Message(SET_TO[now.name])
    return Message("Set to “{status}”", status=now.name)


def change_text(
    old: Task,
    new: Task,
    moved_to: str | None = None,
    was: Statuses | None = None,
    now: Statuses | None = None,
) -> Message | None:
    """ "Marked done", "Assigned to you", "Changed the title and the notes", None for nothing.
    `was` and `now` are the statuses of the lists it was and is in, the default set if not
    given. A change of more than one is each, "Marked done, changed the notes"."""
    parts: list[Message] = []
    was, now = was or Statuses(None), now or was or Statuses(None)
    if new.status != old.status and (said := status_text(was.get(old.status), now.get(new.status))):
        parts.append(said)
    if new.assignee != old.assignee:
        parts.append(
            Message("Unassigned")
            if new.assignee is None
            else Message("Assigned to you")
            if new.assignee == "user"
            else Message("Assigned to {name}", name=new.assignee.removeprefix("agent:"))
        )
    if moved_to:
        parts.append(Message("Moved to “{list}”", list=moved_to))
    elif new.parent != old.parent:
        parts.append(Message("Made a subtask" if new.parent else "Moved to the top level"))
    if fields := changed(FIELD_WORDS, old, new):
        parts.append(then(parts.pop(), fields) if parts else fields)
    if not parts:
        return None
    said = parts[0]
    for p in parts[1:]:
        said = Message("{done}, {then}", done=said, then=p)
    return said


# A run's end in a task's history, by how it ended, and with its error.
RAN = {
    "succeeded": (msg("Ran “{name}”: it succeeded"), msg("Ran “{name}”: it succeeded ({error})")),
    "failed": (msg("Ran “{name}”: it failed"), msg("Ran “{name}”: it failed ({error})")),
    "cancelled": (
        msg("Ran “{name}”: it was cancelled"),
        msg("Ran “{name}”: it was cancelled ({error})"),
    ),
}


def ran(name: str, status: str, error: dict[str, Any] | None) -> Message:
    """How a task's run `name` ended, with its `error` as a run gives it."""
    plain, failed = RAN.get(status, RAN["failed"])
    if not error:
        return Message(plain, name=name)
    said = Message.taken(str(error.get("message") or ""), error.get("said"))
    return Message(failed, name=name, error=said)


def carried(
    t: Task, was: Statuses, now: Statuses, at: float, by: dict[str, Any], to: Status | None = None
) -> Task:
    """A task given a status of another set, `to` or else carried by id, name or category:
    finished or reopened with it, and the change in its history."""
    to = to or now.carry(was.get(t.status))
    new = t.model_copy(update={"status": to.id, "updated": at})
    if (to.category == "done") != (was.category(t.status) == "done"):
        new = new.model_copy(update={"completed": at if to.category == "done" else None})
    if said := change_text(t, new, was=was, now=now):
        new = new.model_copy(update={"history": [entry(at, by, said), *t.history][:HISTORY_KEPT]})
    return new


def restored(shipped: TaskList, here: TaskList | None, at: float, by: dict[str, Any]) -> TaskList:
    """A shipped list put back: its tasks, a done one finished as it's seeded, then the user's own
    kept, carried to the shipped statuses when a set of the list's own is gone."""
    ids, new = {t.id for t in shipped.tasks}, shipped.set
    first = [
        t.model_copy(update={"completed": at})
        if new.category(t.status) == "done" and t.completed is None
        else t
        for t in shipped.tasks
    ]
    was, mine = (here.set, here.tasks) if here else (new, [])
    own = [
        t if new.get(t.status) else carried(t, was, new, at, by) for t in mine if t.id not in ids
    ]
    return shipped.model_copy(update={"tasks": [*first, *own]})
