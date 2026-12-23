"""A font file read (docs/library/fonts.md#adding-fonts): FreeType, through Pillow, opens it, so
what JIG keeps is a font a browser can draw, and gives its family and style; a TrueType or
OpenType file's own tables give its weight, whether it's italic, and who made it under which
licence. A WOFF2 file's tables are compressed with Brotli, which Pillow doesn't offer to Python,
so its weight and slant are read from its style's name."""

from __future__ import annotations

import io
import re
import struct
from dataclasses import dataclass
from typing import Literal

from PIL import ImageFont

from ..messages import Wrong

# The files JIG takes, by extension, as CSS's `format()` names them.
FORMATS = {".ttf": "truetype", ".otf": "opentype", ".woff": "woff", ".woff2": "woff2"}
# How big a font file may be: a large CJK font is about 20 MB.
MAX_FONT_BYTES = 40 * 2**20
# A family's name as CSS takes it quoted, and as a theme names it (`themes/values.py`, and the
# editor's `theme-css.ts`, which takes less).
NAME = re.compile(r"[^\"'`\\{}()<>;:@/*!\n\r]{1,100}")
_NOT_NAME = re.compile(r"[\"'`\\{}()<>;:@/*!\n\r]+")
# A style's name's weight, as OpenType names them (the OS/2 table's usWeightClass).
WEIGHTS = (
    ("hairline", 100),
    ("thin", 100),
    ("extralight", 200),
    ("ultralight", 200),
    ("semilight", 300),
    ("light", 300),
    ("medium", 500),
    ("semibold", 600),
    ("demibold", 600),
    ("extrabold", 800),
    ("ultrabold", 800),
    ("bold", 700),
    ("extrablack", 950),
    ("black", 900),
    ("heavy", 900),
)
# A licence's usual URL or words, as the short name the asset's Licence field takes.
LICENCES = (
    (("openfontlicense.org", "scripts.sil.org/ofl", "sil open font license"), "OFL-1.1"),
    (("apache.org/licenses/license-2.0", "apache license"), "Apache-2.0"),
    (("ubuntu.com/legal", "ubuntu font licence"), "Ubuntu Font Licence 1.0"),
)


@dataclass
class Face:
    """What one file is: its family, its style's name, its CSS weight (a range, "100 900", for a
    variable font) and style, and what its file says of who made it."""

    family: str
    style_name: str
    weight: str
    style: Literal["normal", "italic"]
    author: str = ""
    licence: str = ""
    copyright: str = ""


def family_name(text: str) -> str:
    """A family's name as JIG keeps it: what CSS and a theme can't take made spaces."""
    return " ".join(_NOT_NAME.sub(" ", text).split())[:100]


def _tables(data: bytes) -> dict[bytes, bytes]:
    """A TrueType or OpenType file's tables by tag; none for anything else."""
    if data[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
        return {}
    (count,) = struct.unpack_from(">H", data, 4)
    out = {}
    for i in range(min(count, 64)):
        tag, _, offset, length = struct.unpack_from(">4sIII", data, 12 + 16 * i)
        out[tag] = data[offset : offset + length]
    return out


def _names(table: bytes) -> dict[int, str]:
    """The name table's strings by id, Windows' English ones first, then Mac's."""
    if len(table) < 6:
        return {}
    _, count, strings = struct.unpack_from(">HHH", table, 0)
    found: dict[int, tuple[int, str]] = {}
    for i in range(count):
        if 6 + 12 * (i + 1) > len(table):
            break
        platform, _, language, nid, length, offset = struct.unpack_from(">6H", table, 6 + 12 * i)
        raw = table[strings + offset : strings + offset + length]
        if platform == 3:
            text, rank = raw.decode("utf-16-be", "replace"), 0 if language == 0x409 else 1
        elif platform == 1 and language == 0:
            text, rank = raw.decode("latin-1"), 2
        else:
            continue
        if nid not in found or rank < found[nid][0]:
            found[nid] = (rank, text.strip())
    return {k: v for k, (_, v) in found.items()}


def _licence(description: str, url: str) -> str:
    said = f"{url} {description}".lower()
    for marks, name in LICENCES:
        if any(m in said for m in marks):
            return name
    return url or description.split("\n")[0][:200]


def _weight_of(style_name: str) -> int:
    squeezed = style_name.lower().replace(" ", "").replace("-", "")
    return next((w for word, w in WEIGHTS if word in squeezed), 400)


def _axis(name: object) -> str:
    return name.decode("latin-1") if isinstance(name, bytes) else str(name)


def read(data: bytes, file_name: str) -> Face:
    """What a font file is; refused, naming it, when it isn't one JIG takes."""
    ext = "." + file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
    if ext not in FORMATS:
        raise Wrong("{name} isn't a TTF, OTF, WOFF or WOFF2 file", name=repr(file_name))
    if len(data) > MAX_FONT_BYTES:
        raise Wrong("a font file is at most {n} MB", n=MAX_FONT_BYTES // 2**20)
    try:
        font = ImageFont.truetype(io.BytesIO(data), 12)
        family, style_name = font.getname()
    except (OSError, ValueError) as e:
        raise Wrong("{name} isn't a font JIG can read", name=repr(file_name)) from e
    tables = _tables(data)
    names = _names(tables.get(b"name", b""))
    weight = _weight_of(style_name or "")
    italic = any(w in (style_name or "").lower() for w in ("italic", "oblique"))
    os2 = tables.get(b"OS/2", b"")
    if len(os2) >= 64:
        weight = struct.unpack_from(">H", os2, 4)[0] or weight
        italic = bool(struct.unpack_from(">H", os2, 62)[0] & 1)
    shown = str(max(1, min(1000, weight)))
    try:
        axes = font.get_variation_axes()
    except OSError:
        axes = []  # not a variable font
    wght = next((a for a in axes if _axis(a.get("name")) == "Weight"), None)
    low, high = (wght.get("minimum"), wght.get("maximum")) if wght else (None, None)
    if low is not None and high is not None and low < high:
        shown = f"{int(low)} {int(high)}"
    named = family_name(names.get(16) or family or "")
    if not named:
        raise Wrong("{name} has no family's name", name=repr(file_name))
    return Face(
        family=named,
        style_name=names.get(17) or style_name or "Regular",
        weight=shown,
        style="italic" if italic else "normal",
        author=(names.get(9) or names.get(8) or "")[:200],
        licence=_licence(names.get(13, ""), names.get(14, "")),
        copyright=names.get(0, "")[:500],
    )
