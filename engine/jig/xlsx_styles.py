"""An XLSX's cell formats, as the Spreadsheet editor shows them
(docs/editors/spreadsheet.md#styles): each of `styles.xml`'s cell formats read as a look (its
font, fill and alignment, in the terms the editor draws: `bold`, `size` against the workbook's own
font, `colour` and `fill` as `#rrggbb`) and its number format's code. A theme's colours come from
its theme part, tinted as Excel tints them, and the old indexed ones from Excel's palette or the
file's own. Black text and white fills are left out, so a sheet follows JIG's theme, dark too, as
it would a cell with neither."""

from __future__ import annotations

import colorsys
import re
import zipfile
from dataclasses import dataclass, field
from typing import Any

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from .number_formats import BUILTIN

# Excel's 64 indexed colours (ECMA-376 18.8.27); 64 and 65 are the system's, left to the theme.
_INDEXED = (
    "000000 FFFFFF FF0000 00FF00 0000FF FFFF00 FF00FF 00FFFF 000000 FFFFFF FF0000 00FF00 0000FF "
    "FFFF00 FF00FF 00FFFF 800000 008000 000080 808000 800080 008080 C0C0C0 808080 9999FF 993366 "
    "FFFFCC CCFFFF 660066 FF8080 0066CC CCCCFF 000080 FF00FF FFFF00 00FFFF 800080 800000 008080 "
    "0000FF 00CCFF CCFFFF CCFFCC FFFF99 99CCFF FF99CC CC99FF FFCC99 3366FF 33CCCC 99CC00 FFCC00 "
    "FF9900 FF6600 666699 969696 003366 339966 003300 333300 993300 993366 333399 333333"
)
INDEXED = [str(c) for c in _INDEXED.split()]

# A theme's colours in its file's order, and the order Excel numbers them: light 1 first.
_COLOURS = "dk1 lt1 dk2 lt2 accent1 accent2 accent3 accent4 accent5 accent6 hlink folHlink"
_SCHEME = _COLOURS.split()
_THEME_ORDER = [1, 0, 3, 2, 4, 5, 6, 7, 8, 9, 10, 11]
_HORIZONTAL = {
    "left": "start", "right": "end", "center": "center", "centerContinuous": "center",
    "justify": "justify", "distributed": "justify", "fill": "start",
}  # fmt: skip
# A colour as the editor takes one, so a file's can't carry more CSS into a cell's style.
_HEX = re.compile(r"#[0-9a-fA-F]{6}")
_VERTICAL = {"top": "start", "center": "center", "justify": "center", "distributed": "center"}


@dataclass
class Styles:
    """By cell format, from 0: `looks`, what to draw (empty for a plain cell), and `formats`,
    the number format's code."""

    looks: list[dict[str, Any]] = field(default_factory=list)
    formats: list[str] = field(default_factory=list)


def _local(el: Any) -> str:
    return etree.QName(el).localname if isinstance(el.tag, str) else ""


def _children(el: Any, name: str) -> list[Any]:
    return [c for c in el if _local(c) == name] if el is not None else []


def _child(el: Any, name: str) -> Any:
    found = _children(el, name)
    return found[0] if found else None


def _parse(z: zipfile.ZipFile, part: str) -> Any:
    try:
        data = z.read(part)
    except KeyError:
        return None
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)
    try:
        return etree.fromstring(data, parser)
    except etree.XMLSyntaxError:
        return None


def _theme(z: zipfile.ZipFile) -> list[str]:
    root = _parse(z, "xl/theme/theme1.xml")
    scheme = (
        next((el for el in root.iter() if _local(el) == "clrScheme"), None)
        if root is not None
        else None
    )
    found: dict[str, str] = {}
    for el in scheme if scheme is not None else []:
        colour = next(iter(el), None)
        if colour is not None:
            found[_local(el)] = (
                colour.get("val") if _local(colour) == "srgbClr" else colour.get("lastClr", "")
            )
    named = [found.get(n, "") for n in _SCHEME]
    return [named[i] for i in _THEME_ORDER]


def _tint(rgb: str, tint: float) -> str:
    r, g, b = (int(rgb[i : i + 2], 16) / 255 for i in (0, 2, 4))
    h, lum, s = colorsys.rgb_to_hls(r, g, b)
    lum = lum * (1 + tint) if tint < 0 else lum * (1 - tint) + tint
    r, g, b = colorsys.hls_to_rgb(h, min(max(lum, 0), 1), s)
    return "".join(f"{round(v * 255):02X}" for v in (r, g, b))


class _Colours:
    def __init__(self, theme: list[str], indexed: list[str]) -> None:
        self.theme, self.indexed = theme, indexed

    def __call__(self, el: Any) -> str | None:
        """A colour element as `#rrggbb`, None for automatic or one not known."""
        if el is None or el.get("auto") in ("1", "true"):
            return None
        rgb = None
        if (value := el.get("rgb")) and len(value) in (6, 8):
            rgb = value[-6:]
        elif (theme := el.get("theme")) is not None and theme.isdigit():
            rgb = self.theme[int(theme)] if int(theme) < len(self.theme) else None
        elif (index := el.get("indexed")) is not None and index.isdigit():
            rgb = self.indexed[int(index)] if int(index) < len(self.indexed) else None
        if not rgb or not _HEX.fullmatch("#" + rgb):
            return None
        try:
            if tint := float(el.get("tint", "0") or 0):
                rgb = _tint(rgb, tint)
        except ValueError:
            return None
        return "#" + rgb.lower()


def _on(el: Any) -> bool:
    return el is not None and el.get("val", "1") not in ("0", "false", "none")


def _font(el: Any, colour: _Colours) -> dict[str, Any]:
    size = _child(el, "sz")
    name = _child(el, "name")
    found: dict[str, Any] = {
        "bold": _on(_child(el, "b")),
        "italic": _on(_child(el, "i")),
        "underline": _on(_child(el, "u")),
        "strike": _on(_child(el, "strike")),
        "colour": colour(_child(el, "color")),
        "font": name.get("val") if name is not None else None,
    }
    try:
        found["size"] = float(size.get("val")) if size is not None else None
    except (TypeError, ValueError):
        found["size"] = None
    return found


def _fill(el: Any, colour: _Colours) -> str | None:
    pattern = _child(el, "patternFill")
    if pattern is None or pattern.get("patternType", "none") in ("none", "gray125"):
        return None
    return colour(_child(pattern, "fgColor")) or colour(_child(pattern, "bgColor"))


def _pick(items: list[Any], at: str | None) -> Any:
    try:
        return items[int(at or 0)]
    except (ValueError, IndexError):
        return None


def read(z: zipfile.ZipFile) -> Styles:
    root = _parse(z, "xl/styles.xml")
    if root is None:
        return Styles()
    custom = [
        c.get("rgb", "")[-6:]
        for c in _children(_child(_child(root, "colors"), "indexedColors"), "rgbColor")
    ]
    colour = _Colours(_theme(z), custom or INDEXED)
    codes = dict(BUILTIN)
    for el in _children(_child(root, "numFmts"), "numFmt"):
        if (n := el.get("numFmtId", "")).isdigit():
            codes[int(n)] = el.get("formatCode", "General")
    fonts = [_font(el, colour) for el in _children(_child(root, "fonts"), "font")]
    fills = [_fill(el, colour) for el in _children(_child(root, "fills"), "fill")]
    base = fonts[0] if fonts else {}
    found = Styles()
    for xf in _children(_child(root, "cellXfs"), "xf"):
        number = xf.get("numFmtId", "0")
        found.formats.append(codes.get(int(number), "General") if number.isdigit() else "General")
        found.looks.append(
            _look(
                _pick(fonts, xf.get("fontId")) or base,
                _pick(fills, xf.get("fillId")),
                base,
                _child(xf, "alignment"),
            )
        )
    return found


def _look(
    font: dict[str, Any], fill: str | None, base: dict[str, Any], align: Any
) -> dict[str, Any]:
    look: dict[str, Any] = {
        k: True for k in ("bold", "italic", "underline", "strike") if font.get(k)
    }
    size, plain = font.get("size"), base.get("size")
    if size and plain and abs(size - plain) > 0.01:
        look["size"] = round(size / plain, 3)
    if font.get("font") and font.get("font") != base.get("font"):
        look["font"] = font["font"]
    coloured(look, font.get("colour"), fill)
    if align is not None:
        if side := _HORIZONTAL.get(align.get("horizontal", "")):
            look["align"] = side
        if up := _VERTICAL.get(align.get("vertical", "")):
            look["valign"] = up
        if align.get("wrapText") in ("1", "true"):
            look["wrap"] = True
    return look


def coloured(look: dict[str, Any], text: str | None, fill: str | None) -> None:
    """A look's colours, `#rrggbb`: black text and a white fill left out, so the cell follows the
    theme, and a fill's text black when it has none, as on paper. Anything else isn't taken."""
    text = text.lower() if text and _HEX.fullmatch(text) else None
    fill = fill.lower() if fill and _HEX.fullmatch(fill) else None
    if fill and fill != "#ffffff":
        look["fill"] = fill
        look["colour"] = text or "#000000"
    elif text and text != "#000000":
        look["colour"] = text
