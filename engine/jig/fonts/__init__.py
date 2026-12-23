"""Fonts (docs/library/fonts.md): `reading.py` a font file read, its family, weight and style and
who made it; `store.py` the document, a family and its files, and the store."""

from .reading import FORMATS, MAX_FONT_BYTES, NAME, Face, family_name, read
from .store import (
    FONT_FORMAT,
    FONT_PREFIX,
    FONT_VERSION,
    MAX_FILES,
    Font,
    FontFile,
    FontStore,
    font_id,
)

__all__ = [
    "FONT_FORMAT",
    "FONT_PREFIX",
    "FONT_VERSION",
    "FORMATS",
    "MAX_FILES",
    "MAX_FONT_BYTES",
    "NAME",
    "Face",
    "Font",
    "FontFile",
    "FontStore",
    "family_name",
    "font_id",
    "read",
]
