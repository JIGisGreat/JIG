"""Fonts (docs/library/fonts.md): the document and the store. A font is a family: its document in
`data/fonts/<id>.json`, key `font:<id>`, always an asset, and its files, its weights and styles,
in `data/fonts/<id>/`, as an agent keeps its pictures. Its name is the family's, as a theme's
font families name it."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

from .. import files
from ..storage import ID_PATTERN, read_json, write_json
from .reading import FORMATS, NAME, family_name

FONT_FORMAT = "jig.font"
FONT_VERSION: Literal[1] = 1
FONT_PREFIX = "font:"
# A family's files: as many as its weights and styles, and a few over.
MAX_FILES = 40
# A file's name in its font's folder.
FILE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._()+-]{0,99}")


class FontFile(BaseModel):
    """One of a family's files: its name in the font's folder, its CSS weight (a range,
    "100 900", for a variable font), and its style."""

    file: str
    weight: str = "400"
    style: Literal["normal", "italic"] = "normal"
    # Its style's name as the file gives it ("Bold Italic"), to show.
    style_name: str = ""

    @field_validator("file")
    @classmethod
    def _named(cls, v: str) -> str:
        if not FILE_NAME.fullmatch(v) or Path(v).suffix.lower() not in FORMATS:
            raise ValueError(f"{v!r} isn't a font file's name")
        return v

    @field_validator("weight")
    @classmethod
    def _weight(cls, v: str) -> str:
        parts = v.split()
        if not 1 <= len(parts) <= 2 or not all(p.isdigit() and 1 <= int(p) <= 1000 for p in parts):
            raise ValueError(f"{v!r} isn't a font's weight")
        return " ".join(parts)


class Font(BaseModel):
    """A font: its family's name, its asset metadata and its files."""

    format: Literal["jig.font"] = FONT_FORMAT
    version: int = FONT_VERSION
    id: str = Field(pattern=ID_PATTERN.pattern)
    name: str = "Font"
    description: str = ""
    catalogue: str | None = None
    tags: list[str] = Field(default_factory=list)
    author: str = ""
    licence: str = ""
    copyright: str = ""
    preview: str = ""
    files: list[FontFile] = Field(default_factory=list, max_length=MAX_FILES)

    @field_validator("name")
    @classmethod
    def _family(cls, v: str) -> str:
        named = family_name(v)
        if not NAME.fullmatch(named):
            raise ValueError(f"{v!r} isn't a font family's name")
        return named

    @property
    def key(self) -> str:
        return f"{FONT_PREFIX}{self.id}"


def font_id(key: str) -> str:
    """The id a font key (`font:<id>`) or a bare id names."""
    return key.strip().removeprefix(FONT_PREFIX)


def _read(path: Path) -> Font | None:
    try:
        return Font.model_validate(read_json(path))
    except (ValidationError, OSError, ValueError):
        return None


class FontStore:
    """Fonts, a document each in `data/fonts/`, with a folder of its files beside it."""

    def __init__(self, folder: Path):
        self.folder = folder

    def _path(self, fid: str) -> Path:
        if not ID_PATTERN.fullmatch(fid):
            raise ValueError(f"invalid font id {fid!r}")
        return self.folder / f"{fid}.json"

    def files(self, fid: str) -> Path:
        """The folder of a font's files."""
        return self._path(fid).with_suffix("")

    def file(self, fid: str, name: str) -> Path | None:
        """One of a font's files, if it's there."""
        if not FILE_NAME.fullmatch(name):
            return None
        path = self.files(fid) / name
        return path if path.is_file() else None

    def list(self) -> list[tuple[Font, float]]:
        """Every readable font, with when its document last changed."""
        if not self.folder.is_dir():
            return []
        out = []
        for path in sorted(self.folder.glob("*.json")):
            f = _read(path)
            if f is not None:
                out.append((f, path.stat().st_mtime))
        return out

    def get(self, ref: str) -> Font | None:
        try:
            path = self._path(font_id(ref))
        except ValueError:
            return None
        return _read(path) if path.is_file() else None

    def updated(self, fid: str) -> float | None:
        try:
            return self._path(font_id(fid)).stat().st_mtime
        except (OSError, ValueError):
            return None

    def put(self, f: Font) -> None:
        write_json(self._path(f.id), f.model_dump(mode="json"))

    def write_file(self, fid: str, name: str, data: bytes) -> None:
        folder = self.files(fid)
        folder.mkdir(parents=True, exist_ok=True)
        tmp = folder / f".{name}.part"
        tmp.write_bytes(data)
        tmp.replace(folder / name)

    def remove_file(self, fid: str, name: str) -> None:
        if path := self.file(fid, name):
            path.unlink()

    def delete(self, fid: str) -> bool:
        """Delete a font, its files too."""
        path = self._path(font_id(fid))
        folder = self.files(font_id(fid))
        if folder.is_dir():
            files.remove(folder)
        if not path.is_file():
            return False
        path.unlink()
        return True
