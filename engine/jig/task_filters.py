"""Tasks' filters, for List Tasks and the editor's (docs/automation/tasks.md#operations-and-nodes):
which tasks pass, and how soon each is due."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from . import matching
from .task_statuses import Statuses
from .tasks import Task


def due_at(due: str) -> datetime:
    """A due date as a local time: a date alone is due by the end of that day."""
    d = datetime.fromisoformat(due)
    return d + timedelta(days=1) if len(due) == 10 else d


def due_bucket(task: Task, now: datetime | None = None) -> str:
    """none | overdue | today | week (the next seven days) | later."""
    if not task.due:
        return "none"
    now = now or datetime.now()
    at = due_at(task.due)
    if at <= now:
        return "overdue"
    day = date.fromisoformat(task.due[:10])
    if day == now.date():
        return "today"
    if day < now.date() + timedelta(days=7):
        return "week"
    return "later"


def matches(
    task: Task, f: dict[str, Any], now: datetime | None = None, statuses: Statuses | None = None
) -> bool:
    """Whether a task, with its list's `statuses` (the default set if not given), passes a
    filter: `status` (open, the default, any, a category, or a status by id or name, or a list of
    them, any of which it passes: `Statuses.matches`), `assignee` ("user", "agents", "nobody", an
    agent, or "anyone"), `tag`, `due` (overdue, today, week, none, any) and `query` (each of its
    words in the title, notes or tags, matched as the editor's search matches, `matching.py`)."""
    wanted = f.get("status") or "open"
    own = statuses or Statuses(None)
    wanted = [wanted] if isinstance(wanted, str) else wanted
    if not any(own.matches(task.status, w) for w in wanted):
        return False
    who = f.get("assignee") or "anyone"
    if who in ("me", "user") and task.assignee != "user":
        return False
    if who == "agents" and not (task.assignee or "").startswith("agent:"):
        return False
    if who == "nobody" and task.assignee is not None:
        return False
    if who.startswith("agent:") and task.assignee != who:
        return False
    tag = (f.get("tag") or "").strip().lower()
    if tag and tag not in (t.lower() for t in task.tags):
        return False
    due = f.get("due") or "any"
    if due != "any":
        bucket = due_bucket(task, now)
        if due == "week" and bucket not in ("overdue", "today", "week"):
            return False
        if due == "today" and bucket not in ("overdue", "today"):
            return False
        if due in ("overdue", "none") and bucket != due:
            return False
    return matching.matches(f.get("query") or "", task.title, task.notes, *task.tags)
