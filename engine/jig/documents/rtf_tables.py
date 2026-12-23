"""The tables at the top of an RTF document (`from_rtf`): its fonts (which are monospaced, and
which code page their text is in), its styles (which are headings) and its lists (which levels
are numbered), read from their control words as the reader meets them."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

TABLES = ("fonttbl", "stylesheet", "listtable", "listoverridetable")
_CHARSETS = {
    0: "cp1252", 77: "mac_roman", 128: "cp932", 129: "cp949", 134: "gbk", 136: "cp950",
    161: "cp1253", 162: "cp1254", 163: "cp1258", 177: "cp1255", 178: "cp1256",
    186: "cp1257", 204: "cp1251", 222: "cp874", 238: "cp1250",
}  # fmt: skip
_MONO = re.compile(r"courier|consolas|mono|menlo|monaco|lucida console", re.I)
_HEADING = re.compile(r"^heading (\d)$", re.I)


@dataclass
class _Entry:
    """A font, a style or a list while its table is read."""

    number: int = -1
    name: list[str] = field(default_factory=list)
    mono: bool = False
    charset: int = -1
    outline: int = -1
    levels: list[bool] = field(default_factory=list)
    ls: int = 0
    list_id: int = 0


class RtfTables:
    def __init__(self) -> None:
        self.codepage = "cp1252"
        self.fonts: dict[int, _Entry] = {}
        self.styles: dict[int, _Entry] = {}
        self.lists: dict[int, list[bool]] = {}
        self.overrides: dict[int, int] = {}
        self.entry: _Entry | None = None

    def charset(self, font: int) -> str:
        """The code page a font's text is in: its charset's, else the document's."""
        found = self.fonts.get(font)
        if found is None or found.charset <= 0:
            return self.codepage
        return _CHARSETS.get(found.charset, self.codepage)

    def mono(self, font: int) -> bool:
        found = self.fonts.get(font)
        return bool(found and found.mono)

    def outline(self, style: int) -> int:
        """A paragraph style's heading level, from 0, or -1 for body text."""
        found = self.styles.get(style)
        return found.outline if found else -1

    def ordered(self, ls: int, level: int) -> bool:
        """Whether a list's level is numbered rather than bulleted."""
        levels = self.lists.get(self.overrides.get(ls, -1), [])
        return levels[level] if level < len(levels) else False

    def word(self, word: str, value: int | None) -> None:
        entry = self.entry = self.entry or _Entry()
        if word in ("f", "s") and value is not None:
            entry.number = value
        elif word == "ls" and value is not None:
            entry.ls = value
        elif word == "fmodern":
            entry.mono = True
        elif word == "fcharset" and value is not None:
            entry.charset = value
        elif word == "outlinelevel" and value is not None:
            entry.outline = value
        elif word == "levelnfc" and value is not None:
            entry.levels.append(value not in (23, 255))  # 23 is a bullet, 255 none
        elif word == "listid" and value is not None:
            entry.list_id = value

    def text(self, dest: str, text: str) -> None:
        """A font's or style's name, which ends at a semicolon, and the entry with it."""
        if dest not in ("fonttbl", "stylesheet"):
            return
        self.entry = self.entry or _Entry()
        self.entry.name.append(text)
        if ";" in text:
            self.finish(dest)

    def closed(self, dest: str, inner: bool) -> None:
        """A group's end in a table: a list's or an override's entry kept at its group's end,
        and the table's last entry at the table's."""
        entry = self.entry
        if (
            not inner
            or entry is not None
            and (
                (dest == "listtable" and entry.list_id)
                or (dest == "listoverridetable" and entry.ls)
            )
        ):
            self.finish(dest)

    def finish(self, dest: str) -> None:
        """The font, style or list being read kept in its table."""
        entry, self.entry = self.entry, None
        if entry is None:
            return
        name = "".join(entry.name).split(";")[0].strip()
        if dest == "fonttbl" and entry.number >= 0:
            entry.mono = entry.mono or bool(_MONO.search(name))
            self.fonts[entry.number] = entry
        elif dest == "stylesheet" and entry.number >= 0:
            heading = _HEADING.match(name)
            if heading and entry.outline < 0:
                entry.outline = int(heading[1]) - 1
            self.styles[entry.number] = entry
        elif dest == "listtable" and entry.list_id:
            self.lists[entry.list_id] = entry.levels
        elif dest == "listoverridetable" and entry.ls > 0:
            self.overrides[entry.ls] = entry.list_id
