"""The documents: an automation, its triggers and its target, and the event data each
trigger carries."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from datetime import time as clock_time
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from ..bindings import UNATTENDED, Binding, only
from ..messages import Message, Said, Value, Wrong, reason
from ..projects import project_key
from ..prompts import format_text
from ..storage import ID_PATTERN
from .cron import Cron, _zone_ok


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


Repeat = Literal["once", "interval", "days", "cron"]
Unit = Literal["minutes", "hours", "days"]
# The furthest a Calendar event trigger's time is from its event's start or end, in minutes:
# four weeks, as a reminder's.
MOST_OFFSET = 4 * 7 * 24 * 60
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
FileChange = Literal["created", "changed", "deleted"]
FILE_CHANGES: list[FileChange] = ["created", "changed", "deleted"]
# The deepest a File changed trigger's subfolders go, short of all of them (-1).
MOST_DEPTH = 32


# How far a schedule's dates and its steps reach: a time must be in these years, and `every` no
# more than this (so 1,000,000 minutes is about two years, and days well under the calendar).
FIRST_YEAR, LAST_YEAR = 1971, 9000
MOST_EVERY = 1_000_000


def _local(text: str) -> datetime:
    """A local date and time as the editor writes it: "2026-10-06T08:00"."""
    try:
        found = datetime.fromisoformat(text).replace(tzinfo=None)
    except ValueError as e:
        raise Wrong("“{text}” isn't a date and time", text=text) from e
    if not FIRST_YEAR <= found.year <= LAST_YEAR:
        raise Wrong(
            "“{text}” is outside the years {first} to {last}",
            text=text,
            first=FIRST_YEAR,
            last=LAST_YEAR,
        )
    return found


def _clock(text: str) -> clock_time:
    try:
        h, m = text.strip().split(":")
        return clock_time(int(h), int(m))
    except ValueError as e:
        raise Wrong("“{text}” isn't a time like 08:00", text=text) from e


class Trigger(BaseModel):
    """When an automation runs (docs/automation/triggers.md#kinds). A schedule repeats `once` (at
    `at`), at an `interval` (`every` minutes, hours or days from `start`), on `days` of the week
    (Monday is 0) at `times`, or by a `cron` expression, in `timezone` ("" is the system's). A
    Calendar event trigger fires `offset` minutes from the `at` ("start" or "end") of events in
    `calendars` (any when empty) whose title holds `match`. A Mail received trigger fires for
    each new message in `folder` of `accounts` (any when empty), from `senders` (addresses or
    domains, stored as `from`; any when empty), whose subject holds `subject`, or is it with
    `subject_is`. A File changed trigger fires for each file `changes` (created, changed, deleted)
    in `folder`, to `depth` (0 the folder alone, -1 all), whose name matches `pattern` (globs
    separated by commas; any when empty). A Form submitted trigger fires for each submission a
    visitor sends through a Form on the pages of `sites` (by id; any when empty) whose name holds
    `match`."""

    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(default_factory=_new_id)
    kind: Literal[
        "schedule", "startup", "calendar_event", "mail_received", "file_changed", "form_submitted"
    ] = "schedule"
    repeat: Repeat = "days"
    at: str | None = None
    every: int = Field(default=1, ge=1, le=MOST_EVERY)
    unit: Unit = "hours"
    start: str | None = None
    days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4])
    times: list[str] = Field(default_factory=lambda: ["08:00"])
    cron: str = ""
    timezone: str = ""
    # A schedule due while the engine was down: skipped, or run once at start-up; mail that
    # came then, or files changed: skipped, or a run for each.
    missed: Literal["skip", "run_once", "run_each"] = "skip"
    calendars: list[str] = Field(default_factory=list)
    match: str = ""
    offset: int = Field(default=0, ge=-MOST_OFFSET, le=MOST_OFFSET)
    accounts: list[str] = Field(default_factory=list)
    folder: str = "inbox"
    senders: list[str] = Field(default_factory=list, alias="from")
    subject: str = ""
    subject_is: bool = False
    pattern: str = ""
    depth: int = Field(default=0, ge=-1, le=MOST_DEPTH)
    changes: list[FileChange] = Field(default_factory=lambda: ["created"])
    sites: list[str] = Field(default_factory=list)

    @field_validator("days")
    @classmethod
    def _days(cls, v: list[int]) -> list[int]:
        if any(d < 0 or d > 6 for d in v):
            raise Wrong("days of the week are 0 (Monday) to 6 (Sunday)")
        return sorted(set(v))

    @field_validator("times")
    @classmethod
    def _times(cls, v: list[str]) -> list[str]:
        return sorted({_clock(t).strftime("%H:%M") for t in v})

    @field_validator("timezone")
    @classmethod
    def _timezone(cls, v: str) -> str:
        if v and not _zone_ok(v):
            raise Wrong("“{zone}” isn't a time zone", zone=v)
        return v

    @field_validator("accounts", "calendars")
    @classmethod
    def _named(cls, v: list[str]) -> list[str]:
        """An empty name chooses none: left in, it read "the Inbox of " and took nothing."""
        return [x for x in v if x.strip()]

    @field_validator("senders")
    @classmethod
    def _senders(cls, v: list[str]) -> list[str]:
        return [s.strip().lower() for s in v if s.strip()]

    @field_validator("changes")
    @classmethod
    def _changes(cls, v: list[FileChange]) -> list[FileChange]:
        return [c for c in FILE_CHANGES if c in v]

    @model_validator(mode="after")
    def _check(self) -> Trigger:
        # Missed mail and files run for each, a missed time once: either word is read as its own.
        if self.missed != "skip":
            each = self.kind in ("mail_received", "file_changed")
            self.missed = "run_each" if each else "run_once"
        if self.kind == "file_changed":
            # A file trigger's folder is a path, none until it's chosen (mail's is the Inbox).
            self.folder = self.folder.strip() if "folder" in self.model_fields_set else ""
            self.pattern = self.pattern.strip()
            return self
        if self.kind == "mail_received":
            self.folder = self.folder.strip() or "inbox"
            return self
        if self.kind == "form_submitted":
            self.sites = list(dict.fromkeys(s.strip().removeprefix("site:") for s in self.sites))
            self.sites = [s for s in self.sites if s]
            self.match = self.match.strip()
            return self
        if self.kind == "calendar_event":
            if self.at not in (None, "start", "end"):
                raise Wrong("a calendar event trigger is at an event's start or end")
            self.at = self.at or "start"
            return self
        if self.kind != "schedule":
            return self
        if self.repeat == "once":
            _local(self.at or "")
        elif self.repeat == "interval" and self.start:
            _local(self.start)
        elif self.repeat == "cron":
            Cron(self.cron)
        # Worked out once here, so a schedule the clock can't hold is refused when it's saved.
        from .due import next_after

        try:
            next_after(self, datetime.now(UTC))
        except (OverflowError, ValueError) as e:
            raise Wrong("this schedule is out of range") from e
        return self

    def dump(self) -> dict[str, Any]:
        """The fields this kind of trigger uses, as stored."""
        out: dict[str, Any] = {"id": self.id, "kind": self.kind}
        if self.kind == "calendar_event":
            out.update(calendars=self.calendars, match=self.match, at=self.at, offset=self.offset)
            out["missed"] = self.missed
            return out
        if self.kind == "mail_received":
            out.update(accounts=self.accounts, folder=self.folder, subject=self.subject)
            out.update({"from": self.senders, "subject_is": self.subject_is})
            out["missed"] = self.missed
            return out
        if self.kind == "file_changed":
            out.update(folder=self.folder, pattern=self.pattern, depth=self.depth)
            out.update(changes=self.changes, missed=self.missed)
            return out
        if self.kind == "form_submitted":
            out.update(sites=self.sites, match=self.match)
            return out
        if self.kind != "schedule":
            return out
        out["repeat"] = self.repeat
        if self.repeat == "once":
            out["at"] = self.at
        elif self.repeat == "interval":
            out.update(every=self.every, unit=self.unit, start=self.start)
        elif self.repeat == "days":
            out.update(days=self.days, times=self.times)
        else:
            out["cron"] = self.cron
        out.update(timezone=self.timezone, missed=self.missed)
        return out


class Target(BaseModel):
    """What an automation or a task runs: a workflow asset by link key, or an agent with a message
    (docs/automation/automations.md#shape)."""

    workflow: str | None = None
    # An agent ("agent:<id>") instead: it's sent `message`, with `{field}` filled from the event
    # data (`{time}`, a task's `{title}`), and its reply goes to a new chat when `chat` is on.
    agent: str | None = None
    message: str = ""
    chat: bool = True

    def dump(self) -> dict[str, Any]:
        if self.agent is not None:  # an agent target, even before its agent is chosen
            return {"agent": self.agent, "message": self.message, "chat": self.chat}
        return {"workflow": self.workflow}


def fill(text: str, event: dict[str, Any]) -> str:
    """A message with `{field}` replaced by the event's fields, as Format String fills them
    (`format_text`); unknown ones are left as they are, and a message that can't be read is
    sent as it's written."""

    class Fields(dict):
        def __missing__(self, key: str) -> str:
            return "{" + key + "}"

    try:
        return format_text(text, Fields(event))
    except (ValueError, IndexError, KeyError, AttributeError, TypeError):
        return text


class Automation(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    name: str = "Automation"
    description: str = ""
    enabled: bool = True
    # Made off for having nothing to run, and never switched since: the first change that gives
    # it something to run turns it on (docs/automation/automations.md#runs).
    awaiting_run: bool = False
    run: Target = Field(default_factory=Target)
    inputs: dict[str, Binding] = Field(default_factory=dict)
    triggers: list[Trigger] = Field(default_factory=list)
    # Its last run is still queued or running when a trigger fires: skip | queue.
    overlap: Literal["skip", "queue"] = "skip"
    # Toasts for its runs: never | failures | always.
    notify: Literal["never", "failures", "always"] = "failures"
    # The key of the project its runs run in; None for none
    # (docs/library/projects.md#runs-carry-their-project).
    project: str | None = None

    @field_validator("project", mode="before")
    @classmethod
    def _project(cls, v: Any) -> str | None:
        return project_key(v)

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not ID_PATTERN.fullmatch(v):
            raise Wrong("invalid automation id {id}", id=repr(v))
        return v

    @field_validator("inputs")
    @classmethod
    def _inputs(cls, v: dict[str, Binding]) -> dict[str, Binding]:
        only(v.values(), UNATTENDED, Message("an automation's input"))
        return v

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return v.strip() or "Automation"

    def dump(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "enabled": self.enabled,
            **({"awaiting_run": True} if self.awaiting_run else {}),
            "run": self.run.dump(),
            "inputs": {k: b.model_dump(exclude_none=True) for k, b in self.inputs.items()},
            "triggers": [t.dump() for t in self.triggers],
            "overlap": self.overlap,
            "notify": self.notify,
            "project": self.project,
        }


def _where(loc: Any) -> str:
    """Where in a document an error is, in a neutral form that needs no English worked out
    from a field's name: `triggers.0.timezone` is "triggers › 1 › timezone", the fields as the
    document has them and a list's items counted from 1. Pydantic's own steps through a
    validator (`function-after[…]`) are left out."""
    parts = [p for p in loc if not (isinstance(p, str) and "[" in p)]
    return " › ".join(str(p + 1) if isinstance(p, int) else str(p) for p in parts)


def validation_message(e: ValidationError) -> Value:
    """A document's first error, where it is and what: a message when its validator raised one
    (``Wrong``), else Pydantic's own words."""
    first = e.errors()[0]
    where = _where(first.get("loc", ()))
    error = (first.get("ctx") or {}).get("error")
    said: Value = (
        reason(error)
        if isinstance(error, Said)
        else str(first.get("msg", "invalid")).removeprefix("Value error, ")
    )
    if not where:
        return said
    return Message("{where}: {error}", where=where, error=said)


# Event data each trigger kind carries, for From trigger bindings.
EVENT_FIELDS: dict[str, list[dict[str, str]]] = {
    "schedule": [
        {"id": "time", "name": "Time", "description": "When it fired, as an ISO date and time"},
        {"id": "scheduled", "name": "Scheduled", "description": "When it was due"},
    ],
    "startup": [{"id": "time", "name": "Time", "description": "When JIG started"}],
    "calendar_event": [
        {"id": "event", "name": "Event", "description": "The event's id, for the event nodes"},
        {"id": "title", "name": "Title", "description": "The event's title"},
        {"id": "description", "name": "Description", "description": "The event's description"},
        {"id": "location", "name": "Location", "description": "Where the event is"},
        {"id": "start", "name": "Start", "description": "When the event starts"},
        {"id": "end", "name": "End", "description": "When the event ends"},
        {"id": "calendar", "name": "Calendar", "description": "The event's calendar, by id"},
    ],
    "mail_received": [
        {"id": "message", "name": "Message", "description": "The message's id, for the mail nodes"},
        {"id": "from", "name": "From", "description": "The sender's address"},
        {"id": "from_name", "name": "From Name", "description": "The sender's name"},
        {"id": "to", "name": "To", "description": "Who it's to, as addresses"},
        {"id": "subject", "name": "Subject", "description": "The message's subject"},
        {"id": "date", "name": "Date", "description": "When it was sent"},
        {"id": "account", "name": "Account", "description": "Its account, by id"},
        {"id": "folder", "name": "Folder", "description": "Its folder, by path"},
        {"id": "text", "name": "Text", "description": "The message's text"},
    ],
    "file_changed": [
        {"id": "path", "name": "Path", "description": "The file's path"},
        {"id": "folder", "name": "Folder", "description": "The folder it's in"},
        {"id": "name", "name": "Name", "description": "The file's name"},
        {"id": "change", "name": "Change", "description": "created, changed or deleted"},
        {"id": "time", "name": "Time", "description": "When it changed"},
    ],
    "form_submitted": [
        {"id": "record", "name": "Record", "description": "The submission's record, by id"},
        {"id": "fields", "name": "Fields", "description": "What the visitor sent, by field"},
        {"id": "form", "name": "Form", "description": "The form's name"},
        {"id": "page", "name": "Page", "description": "The page it was sent from"},
        {"id": "site", "name": "Site", "description": "The site, by key"},
        {"id": "time", "name": "Time", "description": "When it came"},
    ],
}
