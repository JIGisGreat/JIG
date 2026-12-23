"""Tasks: to-do lists for the user and for agents (docs/automation/tasks.md).

A list is one file, `data/tasks/<list id>.json`, holding its tasks in order. Subtasks name their
parent, in the same list, to any depth; walks over them use explicit stacks, never recursion. A
task can name a workflow asset with input values that does it (its Run button), in the same shape
as an automation's (`automations.Target`, `bindings.Binding`).

`TaskStore` keeps the lists in memory and writes a list's file whenever it changes. The operations
over it, with their causes and change events, are in `Operations`."""

from __future__ import annotations

import json
import re
import time
import uuid
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from .automations import Target, validation_message
from .bindings import UNATTENDED, Binding, only
from .document import THEME_COLOUR
from .messages import Message, Value, Wrong, reason
from .storage import ID_PATTERN, write_atomic
from .task_statuses import Status, Statuses, checked

INBOX = "inbox"
PRIORITIES = ("low", "medium", "high", "critical")
# Changes kept in each task's history.
HISTORY_KEPT = 30

Priority = Literal["low", "medium", "high", "critical"]

_DUE = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2})?$")

# What a task's workflow can take from the task (From task, as automations take event data).
EVENT_FIELDS = [
    {"id": "task", "name": "Task ID", "description": "The task's id, for the task nodes"},
    {"id": "title", "name": "Title", "description": "The task's title"},
    {"id": "notes", "name": "Notes", "description": "The task's notes, as Markdown"},
    {"id": "due", "name": "Due", "description": "When it's due, as an ISO date (and time)"},
]


def new_id() -> str:
    return uuid.uuid4().hex[:12]


class Link(BaseModel):
    """Something a task refers to."""

    kind: Literal["workflow", "run", "chat", "file", "task", "url"]
    target: str
    label: str = ""


class Remote(BaseModel):
    """Where a task of a synced list is on its server
    (docs/communication/calendar.md#tasks-over-caldav): its UID when that isn't its id, its
    resource and the ETag it was read at, its VTODO as last read or sent (so what JIG doesn't use
    goes back as it came), and whether a change in JIG is still to send."""

    uid: str | None = None
    href: str | None = None
    etag: str | None = None
    ics: str | None = None
    pending: bool = False


class ListSync(BaseModel):
    """A task list linked to a collection of tasks on an account's server: its address, whether
    the server lets it be changed, the sync token, deletions still to send (`{id, href, etag,
    title, uid, ics}`), and what went wrong last and when it was last synced."""

    account: str
    url: str
    writable: bool = True
    token: str | None = None
    deleted: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None
    error_said: dict[str, Any] | None = None  # its message, translated where it's shown
    fetched: float | None = None


class Task(BaseModel):
    id: str = Field(default_factory=new_id)
    title: str = "Task"
    notes: str = ""
    # A status of its list (`task_statuses`), by id.
    status: str = "todo"
    # "user", an agent ("agent:<id>", docs/ai/agents/agents.md), or None for nobody.
    assignee: str | None = "user"
    parent: str | None = None
    # A local date ("2026-10-06") or date and time ("2026-10-06T17:00").
    due: str | None = None
    priority: Priority | None = None
    tags: list[str] = Field(default_factory=list)
    # An Iconify name shown before its title, and its colour (as a list's).
    icon: str | None = None
    icon_colour: str | None = Field(default=None, pattern=THEME_COLOUR)
    links: list[Link] = Field(default_factory=list)
    # The workflow asset that does it, and its inputs (docs/automation/tasks.md#doing-a-task).
    run: Target | None = None
    inputs: dict[str, Binding] = Field(default_factory=dict)
    created: float = Field(default_factory=time.time)
    updated: float = Field(default_factory=time.time)
    completed: float | None = None
    # Who made it, and who changed what since: {"at", "by", "text"}, newest first.
    by: dict[str, Any] = Field(default_factory=dict)
    history: list[dict[str, Any]] = Field(default_factory=list)
    # On its server, in a synced list.
    remote: Remote | None = None

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not ID_PATTERN.fullmatch(v):
            raise Wrong("invalid task id {id}", id=repr(v))
        return v

    @field_validator("status")
    @classmethod
    def _status(cls, v: str) -> str:
        if not ID_PATTERN.fullmatch(v):
            raise Wrong("invalid status {status}", status=repr(v))
        return v

    @field_validator("inputs")
    @classmethod
    def _inputs(cls, v: dict[str, Binding]) -> dict[str, Binding]:
        only(v.values(), UNATTENDED, Message("a task's input"))
        return v

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        return " ".join(v.split()) or "Task"

    @field_validator("assignee", mode="before")
    @classmethod
    def _assignee(cls, v: Any) -> Any:
        if v in (None, ""):
            return None
        if v in ("me", "user", "you"):
            return "user"
        if isinstance(v, str) and v.startswith("agent:") and len(v) > 6:
            return v
        raise Wrong("an assignee is “user”, an agent (“agent:<id>”) or nobody")

    @field_validator("due", mode="before")
    @classmethod
    def _due(cls, v: Any) -> Any:
        if v in (None, ""):
            return None
        if isinstance(v, str) and _DUE.match(v.strip()[:16]):
            v = v.strip()[:16]
            datetime.fromisoformat(v)  # a real date
            return v
        raise Wrong("a due date is “YYYY-MM-DD” or “YYYY-MM-DDTHH:MM”")

    @field_validator("icon", "icon_colour", mode="before")
    @classmethod
    def _none(cls, v: Any) -> Any:
        return v.strip() or None if isinstance(v, str) else v

    @field_validator("priority", mode="before")
    @classmethod
    def _priority(cls, v: Any) -> Any:
        return None if v in ("", "none") else v

    @field_validator("tags", mode="before")
    @classmethod
    def _tags(cls, v: Any) -> Any:
        if isinstance(v, str):
            v = v.split(",")
        if not isinstance(v, list):
            return v
        # Each once, in order.
        return list(dict.fromkeys(t for t in (str(tag).strip() for tag in v) if t))

    def dump(self) -> dict[str, Any]:
        data = self.model_dump(mode="json")
        data["run"] = self.run.dump() if self.run else None
        data["inputs"] = {k: b.model_dump(mode="json") for k, b in self.inputs.items()}
        if data["remote"] is None:
            del data["remote"]
        return data

    @property
    def uid(self) -> str:
        """Its iCalendar UID: its id, unless it came from a server with another."""
        return (self.remote.uid if self.remote else None) or self.id


class TaskList(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str = "List"
    chat: str | None = None  # the chat whose list it is (docs/automation/tasks.md#chats-lists)
    icon: str | None = None
    icon_colour: str | None = Field(default=None, pattern=THEME_COLOUR)
    # Its own statuses in order, or None for the default set (task_statuses.py).
    statuses: list[Status] | None = None
    tasks: list[Task] = Field(default_factory=list)
    # Linked to an account's collection of tasks over CalDAV.
    sync: ListSync | None = None

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not ID_PATTERN.fullmatch(v):
            raise Wrong("invalid list id {id}", id=repr(v))
        return v

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return " ".join(v.split()) or "List"

    @field_validator("icon", "icon_colour", mode="before")
    @classmethod
    def _none(cls, v: Any) -> Any:
        return v.strip() or None if isinstance(v, str) else v

    @field_validator("statuses")
    @classmethod
    def _statuses(cls, v: list[Status] | None) -> list[Status] | None:
        return checked(v) if v is not None else None

    @model_validator(mode="after")
    def _known_statuses(self) -> TaskList:
        """A task whose status the list doesn't have (a file changed by hand) takes the one it
        names, or the first open one."""
        own = self.set
        if any(own.get(t.status) is None for t in self.tasks):
            self.tasks = [
                t
                if own.get(t.status)
                else t.model_copy(update={"status": (own.find(t.status) or own.first("open")).id})
                for t in self.tasks
            ]
        return self

    @property
    def set(self) -> Statuses:
        """Its statuses, its own or the default set."""
        return Statuses(self.statuses)

    def dump(self) -> dict[str, Any]:
        extra = {k: v for k in ("chat", "icon", "icon_colour") if (v := getattr(self, k))}
        if self.statuses is not None:
            extra["statuses"] = [s.dump() for s in self.statuses]
        if self.sync is not None:
            extra["sync"] = self.sync.model_dump(mode="json")
        return {"id": self.id, "name": self.name, **extra, "tasks": [t.dump() for t in self.tasks]}

    def unsynced(self) -> TaskList:
        """A copy kept only in JIG, as packages carry it: no link, and nothing of the server's."""
        if self.sync is None:
            return self
        kept = [t.model_copy(update={"remote": None}) for t in self.tasks]
        return self.model_copy(update={"sync": None, "tasks": kept})

    @property
    def read_only(self) -> bool:
        return self.sync is not None and not self.sync.writable

    def index(self, task_id: str) -> int:
        return next((i for i, t in enumerate(self.tasks) if t.id == task_id), -1)

    def children(self) -> dict[str | None, list[Task]]:
        """Each task's subtasks, in order; top-level tasks under None. A parent that isn't in
        the list leaves its tasks at the top."""
        ids = {t.id for t in self.tasks}
        out: dict[str | None, list[Task]] = {}
        for t in self.tasks:
            out.setdefault(t.parent if t.parent in ids else None, []).append(t)
        return out

    def subtree(self, task_id: str) -> list[Task]:
        """A task and everything under it, in the list's order."""
        inside = self.subtree_ids(task_id, self.children())
        return [t for t in self.tasks if t.id in inside]

    @staticmethod
    def subtree_ids(task_id: str, kids: dict[str | None, list[Task]]) -> set[str]:
        """The ids of a task and everything under it, from `children()`, which a caller looking
        at many tasks works out once."""
        inside: set[str] = set()
        stack = [task_id]
        while stack:
            tid = stack.pop()
            if tid in inside:
                continue
            inside.add(tid)
            stack.extend(c.id for c in kids.get(tid, []))
        return inside

    def tree(self) -> list[tuple[Task, int]]:
        """The tasks in display order (each followed by its subtasks), with their depth."""
        kids = self.children()
        out: list[tuple[Task, int]] = []
        seen: set[str] = set()
        stack = [(t, 0) for t in reversed(kids.get(None, []))]
        while stack:
            t, depth = stack.pop()
            if t.id in seen:
                continue
            seen.add(t.id)
            out.append((t, depth))
            stack.extend((c, depth + 1) for c in reversed(kids.get(t.id, [])))
        # A cycle written by hand: its tasks still show.
        out.extend((t, 0) for t in self.tasks if t.id not in seen)
        return out


def message(e: ValidationError) -> Value:
    return validation_message(e)


# ── Storage ──────────────────────────────────────────────────────────────────


class TaskStore:
    """The task lists, in memory, each written to its own file when it changes."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.lists: dict[str, TaskList] = {}
        self.broken: dict[str, Value] = {}  # files that can't be read: id -> why
        self.load()

    def _path(self, list_id: str) -> Path:
        if not ID_PATTERN.fullmatch(list_id):
            raise ValueError(f"invalid list id {list_id!r}")
        return self.folder / f"{list_id}.json"

    def load(self) -> None:
        self.lists.clear()
        self.broken.clear()
        if self.folder.is_dir():
            for path in sorted(self.folder.glob("*.json")):
                try:
                    lst = TaskList.model_validate({**json.loads(path.read_text()), "id": path.stem})
                except (OSError, ValueError) as e:
                    why = message(e) if isinstance(e, ValidationError) else reason(e)
                    self.broken[path.stem] = why
                    continue
                self.lists[lst.id] = lst
        if INBOX not in self.lists and INBOX not in self.broken:
            self.lists[INBOX] = TaskList(id=INBOX, name="Inbox")

    def save(self, lst: TaskList) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self._path(lst.id)
        write_atomic(path, json.dumps(lst.dump(), indent=2, ensure_ascii=False))
        self.lists[lst.id] = lst
        self.broken.pop(lst.id, None)

    def delete(self, list_id: str) -> None:
        self._path(list_id).unlink(missing_ok=True)
        self.lists.pop(list_id, None)
        self.broken.pop(list_id, None)

    def ordered(self) -> list[TaskList]:
        """The Inbox, then the user's lists by name, then chats' lists by name."""
        rest = [x for x in self.lists.values() if x.id != INBOX]
        rest.sort(key=lambda x: (bool(x.chat), x.name.lower()))
        inbox = self.lists.get(INBOX)
        return [inbox, *rest] if inbox else rest

    def of_chat(self, chat_id: str) -> TaskList | None:
        """A chat's list, if it has one."""
        return next((x for x in self.lists.values() if x.chat == chat_id), None)

    def find(self, task_id: str) -> tuple[TaskList, Task] | None:
        found = ((lst, t) for lst in self.lists.values() for t in lst.tasks if t.id == task_id)
        return next(found, None)

    def all(self) -> Iterable[tuple[TaskList, Task]]:
        for lst in self.ordered():
            for t, _ in lst.tree():
                yield lst, t
