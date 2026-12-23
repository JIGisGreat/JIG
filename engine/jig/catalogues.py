"""Catalogues (docs/library/assets.md#catalogues): the models stored in `data/catalogues.json`, and
the path helpers `library.Library`'s catalogue operations share."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field, field_validator

from .names import unique_name


class Catalogue(BaseModel):
    """A catalogue: a place in the tree of asset folders. Assets name it by id, so renaming
    or moving one (changing its path) never touches the workflows."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    path: str

    @field_validator("path")
    @classmethod
    def _clean(cls, v: str) -> str:
        return clean_path(v)


class Catalogues(BaseModel):
    catalogues: list[Catalogue] = Field(default_factory=list)


def clean_path(path: str) -> str:
    parts = [p.strip() for p in path.split("/") if p.strip()]
    if not parts:
        raise ValueError("a catalogue needs a name")
    return "/".join(parts)


def _parent(path: str) -> str:
    return path.rpartition("/")[0]


def _leaf(path: str) -> str:
    return path.rpartition("/")[2]


def _join(parent: str, name: str) -> str:
    return f"{parent}/{name}" if parent else name


def _free(cats: list[dict[str, Any]], parent: str, base: str, except_id: str | None = None) -> str:
    """A name not taken among `parent`'s children: "Catalogue", "Catalogue.001", …"""
    taken = {
        _leaf(c["path"]) for c in cats if c["id"] != except_id and _parent(c["path"]) == parent
    }
    return unique_name(base, taken)


def _with_parents(cats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Catalogues with every parent present."""
    by_path = {c["path"]: c for c in cats}
    for c in cats:
        p = _parent(c["path"])
        while p and p not in by_path:
            by_path[p] = {"id": str(uuid.uuid4()), "path": p}
            p = _parent(p)
    return list(by_path.values())
