"""A project or a collection as it's kept (docs/library/projects.md#what-a-project-is): a name
and its pointers, resources' keys and files' paths. A collection is the same record with
`type: collection` and its parents, projects and other collections, as one of Blender's
collections can be linked into several scenes (docs/library/projects.md#collections).

The pointers are worked on here as plain data, without the store: what a deleted thing or a moved
file leaves of a record's, and where a record sits among its parents.
"""

from __future__ import annotations

import os
import re
import uuid
from collections.abc import Iterable
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field, field_validator, model_validator

from ..old_names import upgraded_key
from ..storage import ID_PATTERN
from .settings import ProjectSettings

PROJECT_FORMAT = "jig.project"
PROJECT_VERSION: Literal[1] = 1
KINDS = ("project", "collection")
Kind = Literal["project", "collection"]

# A resource's key: its kind, a colon and what names it (`agent:<id>`, `lib:<workflow>:<group>`).
# A kind has two letters or more, so a Windows path's drive (`C:`) is never taken for one.
KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]+:\S+$")
# The kinds of key that aren't the resource's own name for what it is: a workflow's link key.
KEY_KINDS = {"lib": "workflow"}


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def is_key(text: str) -> bool:
    return bool(KEY_PATTERN.fullmatch(text))


def key_kind(key: str) -> str:
    """What a key names, by its kind: `agent`, `workflow`, `chat`…"""
    kind = key.split(":", 1)[0]
    return KEY_KINDS.get(kind, kind)


def record_id(ref: str) -> str:
    """The id a key (`project:<id>`, `collection:<id>`) or a bare id names."""
    ref = ref.strip()
    for kind in KINDS:
        if ref.startswith(f"{kind}:"):
            return ref.removeprefix(f"{kind}:")
    return ref


def project_key(v: Any) -> str | None:
    """The project something that starts runs names for them (an automation, a chat, a layout,
    docs/library/projects.md#runs-carry-their-project): a project's key, a bare id made one, or
    None for none."""
    text = str(v or "").strip()
    if not text:
        return None
    kind, _, pid = text.rpartition(":")
    if kind not in ("", "project") or not ID_PATTERN.fullmatch(pid):
        raise ValueError(f"{text!r} isn't a project's key (project:<id>)")
    return f"project:{pid}"


def _once(items: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(items))


class Project(BaseModel):
    format: Literal["jig.project"] = PROJECT_FORMAT
    version: Literal[1] = PROJECT_VERSION
    id: str = Field(default_factory=new_id)
    type: Kind = "project"
    name: str = "Project"
    # A collection's: the keys of the projects and collections it's in, each once; none for one
    # in no project.
    parents: list[str] = Field(default_factory=list)
    # Resources' keys and files' and folders' absolute paths, each once, in the order added.
    keys: list[str] = Field(default_factory=list)
    paths: list[str] = Field(default_factory=list)
    # A project's overrides of Preferences (docs/library/projects.md#settings); a collection has
    # none.
    settings: ProjectSettings = Field(default_factory=ProjectSettings)

    @property
    def key(self) -> str:
        return f"{self.type}:{self.id}"

    @model_validator(mode="before")
    @classmethod
    def _one_parent(cls, data: Any) -> Any:
        # Written before a collection could be in several (F8e): its one `parent`.
        if isinstance(data, dict) and "parent" in data and "parents" not in data:
            data = dict(data)
            one = data.pop("parent")
            data["parents"] = [one] if one else []
        return data

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not ID_PATTERN.fullmatch(v):
            raise ValueError(f"invalid id {v!r}")
        return v

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("a name can't be empty")
        return v  # cleaned and cut as it's set (`names.py`), never as it's read

    @field_validator("keys")
    @classmethod
    def _keys(cls, v: list[str]) -> list[str]:
        v = [upgraded_key(k) for k in v]  # a widget's from before F20d (`old_names.py`)
        for k in v:
            if not is_key(k):
                raise ValueError(f"{k!r} isn't a key (agent:<id>, lib:<workflow>:<group>…)")
        return _once(v)

    @field_validator("paths")
    @classmethod
    def _paths(cls, v: list[str]) -> list[str]:
        for p in v:
            if not os.path.isabs(p):
                raise ValueError(f"{p!r} isn't an absolute path")
        return _once(os.path.normpath(p) for p in v)

    @field_validator("parents")
    @classmethod
    def _parents(cls, v: list[str]) -> list[str]:
        for k in v:
            kind, _, pid = k.partition(":")
            if kind not in KINDS or not ID_PATTERN.fullmatch(pid):
                raise ValueError(f"{k!r} isn't a project's or a collection's key")
        return _once(v)

    @model_validator(mode="after")
    def _parent(self) -> Project:
        if self.parents and self.type == "project":
            raise ValueError("a project isn't in anything: only a collection has a parent")
        if any(record_id(k) == self.id for k in self.parents):
            raise ValueError("a collection can't be in itself")
        if self.type == "collection" and not self.settings.empty():
            raise ValueError("a collection has no settings: its project's are used")
        return self


# ── Pointers ──────────────────────────────────────────────────────────────────


def inside(path: str, folder: str) -> bool:
    """Whether `path` is `folder` or in it. Both are normalized and absolute, as pointers are
    kept, so it's compared as text: a project's pointers are checked on every move and delete."""
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def with_move(p: Project, source: str, target: str) -> Project | None:
    """The record with a moved or renamed file's pointers following it, and a folder's and those
    inside it; None when it had none."""
    moved = [target + x[len(source) :] if inside(x, source) else x for x in p.paths]
    if moved == p.paths:
        return None
    return p.model_copy(update={"paths": [os.path.normpath(x) for x in _once(moved)]})


# ── Parents ───────────────────────────────────────────────────────────────────


class Lookup(Protocol):
    """Where records are found by id: a dict of them, or the store, which reads only those
    asked for."""

    def get(self, key: str, /) -> Project | None: ...


def ancestors(p: Project, records: Lookup) -> list[Project]:
    """Every record `p` is in, through any of its parents, each once, found with an explicit
    stack (never recursion) that passes over a parent that's missing or met before."""
    out: list[Project] = []
    seen = {p.id}
    stack = list(reversed(p.parents))
    while stack:
        up = records.get(record_id(stack.pop()))
        if up is None or up.id in seen:
            continue
        out.append(up)
        seen.add(up.id)
        stack.extend(reversed(up.parents))
    return out


def projects_of(p: Project, records: Lookup) -> list[Project]:
    """The projects a record belongs to: itself for a project, those at the top of a
    collection's parents, none for a collection in no project."""
    if p.type == "project":
        return [p]
    return [a for a in ancestors(p, records) if a.type == "project"]


def children(records: dict[str, Project]) -> dict[str, list[Project]]:
    """The records directly in each, by its id."""
    out: dict[str, list[Project]] = {}
    for r in records.values():
        for k in r.parents:
            out.setdefault(record_id(k), []).append(r)
    return out


def descendants(p: Project, records: dict[str, Project]) -> list[Project]:
    """The collections in `p`, and in those, each once, with an explicit stack."""
    inside = children(records)
    out: list[Project] = []
    seen = {p.id}
    stack = [p.id]
    while stack:
        for child in inside.get(stack.pop(), []):
            if child.id not in seen:
                seen.add(child.id)
                out.append(child)
                stack.append(child.id)
    return out
