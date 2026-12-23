"""Themes (docs/library/themes.md): the document and the store. A theme is a document in
`data/themes/<id>.json`, key `theme:<id>`, always an asset, its metadata its own fields. The
themes JIG ships, JIG Default and JIG Classic first, are built in: read from `built_in/` beside
this module, never copied into the data folder, and read-only for everyone (Duplicate makes one
to change), so they're on every install and follow each version of JIG."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from ..storage import ID_PATTERN, read_json, write_json

THEME_FORMAT = "jig.theme"
# The format's version (docs/library/themes.md#saved-as).
THEME_VERSION: Literal[2] = 2
THEME_PREFIX = "theme:"
BUILT_IN = Path(__file__).parent / "built_in"
# JIG Default, the design system as it is: a theme that sets nothing.
JIG_DEFAULT = "jig-default"
# JIG Classic, JIG Default's look before version 2 (E78), listed after it.
JIG_CLASSIC = "jig-classic"
# What JIG Default had before version 2, where it differs from now: a version 1 theme is given
# each that it doesn't set, so it keeps the look it was made with.
_VERSION_1_DEFAULTS: dict[str, dict[str, str]] = {
    "palettes": {"primary": "indigo", "accent": "rose", "neutral": "neutral"},
    "light": {
        "text-on-primary": "neutral-0",
        "text-link": "primary-600",
        "text-link-hover": "primary-700",
    },
}
# How much a theme may hold, as JSON.
MAX_THEME_BYTES = 256_000


class Theme(BaseModel):
    """A theme: its name and asset metadata, and what it sets, only what differs from JIG
    Default (`values.py` checks a value as it's set). What's read is kept as it is, a later
    JIG's keys too, so a theme from one isn't changed by reading it here; an earlier version's
    is brought up to date (`_upgraded`)."""

    format: Literal["jig.theme"] = THEME_FORMAT
    version: int = THEME_VERSION
    id: str = Field(pattern=ID_PATTERN.pattern)
    name: str = "Theme"
    description: str = ""
    # Its asset metadata (docs/library/assets.md#assets): always an asset, so always there.
    catalogue: str | None = None
    tags: list[str] = Field(default_factory=list)
    author: str = ""
    licence: str = ""
    copyright: str = ""
    preview: str = ""
    palettes: dict[str, Any] = Field(default_factory=dict)
    light: dict[str, Any] = Field(default_factory=dict)
    dark: dict[str, Any] = Field(default_factory=dict)
    tokens: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def _upgraded(cls, v: Any) -> Any:
        # Version 2 (E78): JIG Default's palettes and links changed, so a version 1 theme is
        # given the old default of each it doesn't set. Without a version is this version.
        if not isinstance(v, dict) or v.get("version") != 1:
            return v
        v = {**v, "version": 2}
        for name, was in _VERSION_1_DEFAULTS.items():
            own = v.get(name) or {}
            if isinstance(own, dict):
                v[name] = {**was, **own}
        return v

    @field_validator("name")
    @classmethod
    def _named(cls, v: str) -> str:
        return v.strip() or "Theme"

    @property
    def key(self) -> str:
        return f"{THEME_PREFIX}{self.id}"


def theme_id(key: str) -> str:
    """The id a theme key (`theme:<id>`) or a bare id names."""
    return key.strip().removeprefix(THEME_PREFIX)


def _read(path: Path) -> Theme | None:
    try:
        return Theme.model_validate(read_json(path))
    except (ValidationError, OSError, ValueError):
        return None


class ThemeStore:
    """Themes, one file each in `data/themes/`, and the built-in ones."""

    def __init__(self, folder: Path, built_in: Path | None = None):
        self.folder = folder
        # Read as the store's made, so tests can leave them out (`tests/conftest.py`).
        self.built_in_folder = built_in or BUILT_IN
        self._built_in: dict[str, Theme] | None = None

    def built_in(self) -> dict[str, Theme]:
        """The built-in themes by id, JIG Default and JIG Classic first, read once: they're
        part of the app."""
        if self._built_in is None:
            found = [t for p in sorted(self.built_in_folder.glob("*.json")) if (t := _read(p))]
            found.sort(key=lambda t: (t.id != JIG_DEFAULT, t.id != JIG_CLASSIC, t.name.lower()))
            self._built_in = {t.id: t for t in found}
        return self._built_in

    def is_built_in(self, tid: str) -> bool:
        return theme_id(tid) in self.built_in()

    def _path(self, tid: str) -> Path:
        if not ID_PATTERN.fullmatch(tid):
            raise ValueError(f"invalid theme id {tid!r}")
        return self.folder / f"{tid}.json"

    def list(self) -> list[tuple[Theme, float | None]]:
        """Every theme, the built-in ones first (with no time: they change only with JIG), then
        every readable one of the user's, with when its file last changed."""
        out: list[tuple[Theme, float | None]] = [(t, None) for t in self.built_in().values()]
        if not self.folder.is_dir():
            return out
        for path in sorted(self.folder.glob("*.json")):
            t = _read(path)
            if t is not None and t.id not in self.built_in():
                out.append((t, path.stat().st_mtime))
        return out

    def get(self, ref: str) -> Theme | None:
        tid = theme_id(ref)
        if tid in self.built_in():
            return self.built_in()[tid]
        try:
            path = self._path(tid)
        except ValueError:
            return None
        return _read(path) if path.is_file() else None

    def updated(self, tid: str) -> float | None:
        if self.is_built_in(tid):
            return None
        try:
            return self._path(theme_id(tid)).stat().st_mtime
        except (OSError, ValueError):
            return None

    def put(self, t: Theme) -> None:
        if t.id in self.built_in():
            raise ValueError(f"{t.name!r} is built in")
        write_json(self._path(t.id), t.model_dump(mode="json"))

    def delete(self, tid: str) -> bool:
        tid = theme_id(tid)
        if tid in self.built_in():
            raise ValueError(f"{tid!r} is built in")
        path = self._path(tid)
        if not path.is_file():
            return False
        path.unlink()
        return True
