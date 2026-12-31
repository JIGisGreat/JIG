"""Calendars (docs/communication/calendar/calendars.md): a name, a colour, an icon and where its
events come from. One file each, `data/calendars/<id>.json`, key `calendar:<id>`; their events
are records in the database (`events.py`).

`CalendarStore` keeps them in memory and writes a calendar's file whenever it changes."""

from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from ..automations import validation_message
from ..document import THEME_COLOUR
from ..messages import Value, msg, reason
from ..storage import ID_PATTERN, write_atomic

# What a new calendar gets: the first colour no calendar has, in this order.
COLOURS = ("#039be5", "#33b679", "#f4511e", "#8e24aa", "#f6bf26", "#e67c73", "#3f51b5", "#616161")
# A new calendar's default reminder, minutes before its events start.
REMINDERS = [10]
# How often a subscribed calendar is fetched, in minutes, unless set; and the least it may be.
REFRESH, LEAST_REFRESH = 60, 5
# The longest a reminder may be before its event: four weeks, as Google's.
MOST_REMINDER = 4 * 7 * 24 * 60

# How often an account's calendar is synced, in minutes, unless set.
SYNC = 5

Kind = Literal["local", "account", "subscribed"]
KINDS: dict[str, str] = {
    "local": msg("Local"),
    "account": msg("Account"),
    "subscribed": msg("Subscribed"),
}


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def subscribed_address(url: str) -> str:
    """A subscribed calendar's address as it's fetched: `webcal:` is `https:`."""
    url = url.strip()
    if re.match(r"^webcals?://", url, re.IGNORECASE):
        url = "https://" + url.split("://", 1)[1]
    if not re.match(r"^https?://\S+$", url, re.IGNORECASE):
        raise ValueError(
            f"{url!r} isn't a calendar's address: it starts with webcal:// or https://"
        )
    return url


class Calendar(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str = "Calendar"
    colour: str | None = Field(default=None, pattern=THEME_COLOUR)
    icon: str | None = None
    kind: Kind = "local"
    # A subscribed calendar's address, or an account's calendar's on its server; and how often
    # it's fetched or synced, in minutes.
    url: str | None = None
    refresh: int = Field(default=REFRESH, ge=LEAST_REFRESH)
    # An account's calendar (docs/communication/calendar/syncing.md): the account's id, whether
    # the server lets it be changed, the sync token it last gave, and events deleted in JIG
    # still to delete there (each `{href, etag, title}`).
    account: str | None = None
    writable: bool = True
    sync_token: str | None = None
    deleted: list[dict[str, Any]] = Field(default_factory=list)
    # Events on the server left out for their size, each href's ETag then: not fetched again
    # until it changes.
    too_big: dict[str, str] = Field(default_factory=dict)
    # Its new events' reminders, minutes before they start, and whether JIG gives them
    # (docs/communication/calendar/reminders.md#reminders).
    reminders: list[int] = Field(default_factory=lambda: list(REMINDERS))
    remind_here: bool = True
    # A subscribed calendar's last fetch, or an account's calendar's last sync: the ETag it
    # answered with, when, and what went wrong.
    etag: str | None = None
    fetched: float | None = None
    error: str | None = None
    error_said: dict[str, Any] | None = None  # its message, translated where it's shown
    created: float = Field(default_factory=time.time)
    updated: float = Field(default_factory=time.time)

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not ID_PATTERN.fullmatch(v):
            raise ValueError(f"invalid calendar id {v!r}")
        return v

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return " ".join(v.split()) or "Calendar"

    @model_validator(mode="before")
    @classmethod
    def _sync(cls, v: Any) -> Any:
        # An account's calendar is synced every five minutes unless set.
        if isinstance(v, dict) and v.get("kind") == "account" and v.get("refresh") is None:
            return {**v, "refresh": SYNC}
        return v

    @field_validator("colour", "icon", "url", "account", mode="before")
    @classmethod
    def _none(cls, v: Any) -> Any:
        return v.strip() or None if isinstance(v, str) else v

    @field_validator("url")
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        return subscribed_address(v) if v else None

    @field_validator("reminders")
    @classmethod
    def _reminders(cls, v: list[int]) -> list[int]:
        return reminders(v)

    @property
    def key(self) -> str:
        return f"calendar:{self.id}"

    @property
    def read_only(self) -> bool:
        """Its events come from elsewhere and can't be changed in JIG: a subscribed calendar,
        or an account's the server allows only reading."""
        return self.kind == "subscribed" or (self.kind == "account" and not self.writable)

    def dump(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_none=True)


def reminders(given: Any) -> list[int]:
    """Reminders as minutes before an event starts, each once and soonest last, as Google lists
    them: 0 is as it starts."""
    if given is None or given == "":
        return []
    if not isinstance(given, list):
        given = [given]
    out: set[int] = set()
    for m in given:
        if isinstance(m, bool) or not isinstance(m, int | float | str):
            raise ValueError(f"a reminder is minutes before the event, not {m!r}")
        try:
            n = int(float(m))
        except ValueError as e:
            raise ValueError(f"a reminder is minutes before the event, not {m!r}") from e
        if not 0 <= n <= MOST_REMINDER:
            raise ValueError(f"a reminder is 0 to {MOST_REMINDER} minutes before, not {n}")
        out.add(n)
    return sorted(out, reverse=True)


def message(e: ValidationError) -> Value:
    return validation_message(e)


class Kept(Protocol):
    @property
    def id(self) -> str: ...
    @property
    def name(self) -> str: ...
    @property
    def kind(self) -> str: ...
    @property
    def colour(self) -> str | None: ...

    def dump(self) -> dict[str, Any]: ...


class Store[T: Kept]:
    """Records kept in memory, each written to its own file when it changes: calendars, and
    address books (`contacts/books.py`), each with its model, kinds and key."""

    model: Any
    kinds: dict[str, str]
    prefix: str
    what: str

    def __init__(self, folder: Path):
        self.folder = folder
        self.items: dict[str, T] = {}
        self.broken: dict[str, Value] = {}  # files that can't be read: id -> why
        self.load()

    def _path(self, calendar_id: str) -> Path:
        if not ID_PATTERN.fullmatch(calendar_id):
            raise ValueError(f"invalid {self.what} id {calendar_id!r}")
        return self.folder / f"{calendar_id}.json"

    def load(self) -> None:
        self.items.clear()
        self.broken.clear()
        if self.folder.is_dir():
            for path in sorted(self.folder.glob("*.json")):
                try:
                    data = {**json.loads(path.read_text()), "id": path.stem}
                    cal: T = self.model.model_validate(data)
                except (OSError, ValueError) as e:
                    why = message(e) if isinstance(e, ValidationError) else reason(e)
                    self.broken[path.stem] = why
                    continue
                self.items[cal.id] = cal

    def save(self, cal: T) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        write_atomic(self._path(cal.id), json.dumps(cal.dump(), indent=2, ensure_ascii=False))
        self.items[cal.id] = cal
        self.broken.pop(cal.id, None)

    def delete(self, calendar_id: str) -> None:
        self._path(calendar_id).unlink(missing_ok=True)
        self.items.pop(calendar_id, None)
        self.broken.pop(calendar_id, None)

    def ordered(self) -> list[T]:
        """Local calendars, then accounts', then subscribed ones, each by name."""
        order = {k: i for i, k in enumerate(self.kinds)}
        return sorted(self.items.values(), key=lambda c: (order[c.kind], c.name.lower()))

    def find(self, ref: str) -> T | None:
        """A calendar by id, key or name."""
        ref = ref.strip().removeprefix(self.prefix)
        if ref in self.items:
            return self.items[ref]
        return next((c for c in self.ordered() if c.name.lower() == ref.lower()), None)

    def next_colour(self) -> str:
        used = {c.colour for c in self.items.values()}
        return next((c for c in COLOURS if c not in used), COLOURS[len(self.items) % len(COLOURS)])


class CalendarStore(Store[Calendar]):
    """The calendars."""

    model = Calendar
    kinds = KINDS
    prefix = "calendar:"
    what = "calendar"
