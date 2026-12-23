"""Each task list's statuses (docs/automation/tasks.md#statuses-per-list), as Linear's teams have
them: a list keeps its own, in order, each in one of five fixed categories that views across
lists, filters and agents go by. A list without its own has the default set, the eight every
list had before F9, whose ids tasks saved then still hold.

A status is named by its id, its name (case aside) or a category, meaning the list's first in it.
So that those never disagree, an id or a name that's a category's word must be in that category,
and every category keeps at least one status, so a move or Complete Task always has somewhere to
go."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import Any, Literal, get_args

from pydantic import BaseModel, field_validator

from .messages import msg
from .storage import ID_PATTERN

Category = Literal["planned", "open", "active", "done", "cancelled"]
CATEGORIES: tuple[Category, ...] = get_args(Category)
# Open as filters mean it: not finished, whether waiting, under way or held.
UNFINISHED: tuple[Category, ...] = ("planned", "open", "active")
CATEGORY_WORDS: dict[Category, str] = {
    "planned": msg("Planned"),
    "open": msg("Open"),
    "active": msg("Active"),
    "done": msg("Done"),
    "cancelled": msg("Cancelled"),
}
CATEGORY_BY_WORD: dict[str, Category] = {c: c for c in CATEGORIES}
# An icon's colours, and the theme's that the default set uses.
STATUS_COLOUR = r"^(primary|accent|success|warning|info|secondary|tertiary|#[0-9a-fA-F]{6})$"
_COLOUR = re.compile(STATUS_COLOUR)


class Status(BaseModel):
    id: str
    name: str
    icon: str | None = None
    colour: str | None = None
    category: Category

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not ID_PATTERN.fullmatch(v):
            raise ValueError(f"invalid status id {v!r}")
        return v

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("a status has a name")
        return v

    @field_validator("icon", "colour", mode="before")
    @classmethod
    def _none(cls, v: Any) -> Any:
        return v.strip() or None if isinstance(v, str) else v

    @field_validator("colour")
    @classmethod
    def _colour(cls, v: str | None) -> str | None:
        if v is not None and not _COLOUR.match(v):
            raise ValueError(f"a status's colour is a theme's or #rrggbb, not {v!r}")
        return v

    def dump(self) -> dict[str, Any]:
        return self.model_dump(exclude_none=True)


def _default(id: str, name: str, icon: str, colour: str, category: Category) -> Status:
    return Status(id=id, name=name, icon=f"lucide:{icon}", colour=colour, category=category)


DEFAULT: tuple[Status, ...] = (
    _default("planned", "Planned", "circle-dashed", "tertiary", "planned"),
    _default("todo", "To Do", "circle", "tertiary", "open"),
    _default("doing", "Doing", "circle-dot", "primary", "active"),
    _default("for_review", "For Review", "circle-ellipsis", "warning", "active"),
    _default("approved", "Approved", "badge-check", "info", "active"),
    _default("done", "Done", "circle-check", "success", "done"),
    _default("on_hold", "On Hold", "circle-pause", "secondary", "active"),
    _default("cancelled", "Cancelled", "circle-slash", "tertiary", "cancelled"),
)
DEFAULT_NAMES = frozenset(s.name for s in DEFAULT)


def checked(statuses: Sequence[Status]) -> list[Status]:
    """A list's own set as it may be kept: ids and names each once, every category kept, and a
    category's word only in it."""
    ids: set[str] = set()
    names: set[str] = set()
    for s in statuses:
        name = s.name.casefold()
        if s.id in ids:
            raise ValueError(f"two statuses have the id {s.id!r}")
        if name in names:
            raise ValueError(f"two statuses are named “{s.name}”")
        for word in (s.id.casefold(), name):
            if word in CATEGORIES and word != s.category:
                raise ValueError(f"“{s.name}” names the {word} category, so it has to be in it")
        ids.add(s.id)
        names.add(name)
    missing = [c for c in CATEGORIES if not any(s.category == c for s in statuses)]
    if missing:
        raise ValueError(f"every category keeps a status, and {missing[0]} has none")
    return list(statuses)


def new_id(name: str, taken: Iterable[str]) -> str:
    """An id for a status made without one, from its name: `in_progress`, `in_progress_2`."""
    base = re.sub(r"[^a-z0-9]+", "_", name.casefold()).strip("_")[:56] or "status"
    taken = set(taken)
    out, n = base, 2
    while out in taken:
        out, n = f"{base}_{n}", n + 1
    return out


def lost(status_id: Any, name: Any, category: Any) -> Status | None:
    """A status a task kept that its list has since deleted, as far as the task said it, for
    `Statuses.carry`: a task brought back by undo."""
    try:
        cat = category if category in CATEGORIES else "open"
        return Status(id=str(status_id), name=str(name or status_id), category=cat)
    except ValueError:
        return None


class Statuses:
    """A list's set, looked up."""

    def __init__(self, items: Sequence[Status] | None):
        self.items: tuple[Status, ...] = tuple(items) if items else DEFAULT
        self._by_id = {s.id: s for s in self.items}

    def get(self, status_id: str) -> Status | None:
        return self._by_id.get(status_id)

    def category(self, status_id: str) -> Category:
        s = self.get(status_id)
        return s.category if s else "open"

    def name(self, status_id: str) -> str:
        s = self.get(status_id)
        return s.name if s else status_id

    def first(self, category: Category) -> Status:
        return next(s for s in self.items if s.category == category)

    def find(self, ref: Any, new: Iterable[str] = ()) -> Status | None:
        """The status a node or a request names: by id, by name, or a category's first. The ids
        of those just added without one (`new`) were named by their names, matched first."""
        ref = str(ref if ref is not None else "").strip()
        word = ref.casefold()
        new = set(new)
        named = next((s for s in self.items if s.id in new and s.name.casefold() == word), None)
        found = named or self.get(ref)
        found = found or next((s for s in self.items if s.name.casefold() == word), None)
        category = CATEGORY_BY_WORD.get(word)
        return found or (self.first(category) if category else None)

    def carry(self, status: Status | None) -> Status:
        """Where a task with this status (another list's) goes in this list: the same id, else
        the same name, else the first of its category."""
        if status is None:
            return self.first("open")
        same = self.get(status.id)
        if same is None:
            name = status.name.casefold()
            same = next((s for s in self.items if s.name.casefold() == name), None)
        return same or self.first(status.category)

    def matches(self, status_id: str, wanted: Any) -> bool:
        """Whether a task's status passes a filter's value: open (not finished), any, a category,
        or a status by id or name."""
        word = str(wanted).strip().casefold()
        category = self.category(status_id)
        if word == "any":
            return True
        if word == "open":
            return category in UNFINISHED
        if word in CATEGORIES:
            return category == word
        s = self.get(status_id)
        return str(wanted).strip() == status_id or (s is not None and s.name.casefold() == word)
