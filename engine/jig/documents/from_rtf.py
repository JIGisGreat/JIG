"""RTF read as Markdown's blocks (docs/nodes/documents/word-documents.md#reading-documents), by
JIG's own reader of RTF's control words, as Word, WordPad, TextEdit and LibreOffice write them:
paragraphs, headings by their style's outline level or name, lists by Word's list table, tables,
bold, italic, struck and monospaced text, links (HYPERLINK fields) and PNG and JPEG pictures. Text
in a code page (`\\ansicpg`, a font's `\\fcharset`) and Unicode (`\\u`) are decoded."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from ..messages import Said
from .markdown import (
    BREAK,
    Block,
    Code,
    Heading,
    Item,
    Para,
    Pictures,
    Span,
    Table,
    nest,
    text_of,
)
from .rtf_tables import TABLES, RtfTables

_TOKEN = re.compile(
    rb"\\([a-zA-Z]{1,32})(-?\d{1,10})? ?|\\'([0-9a-fA-F]{2})|\\(.)|([{}])|[\r\n]+|([^\\{}\r\n]+)",
    re.S,
)
# Destinations whose text isn't the document's.
_SKIP = {
    "author", "buptim", "colortbl", "comment", "creatim", "doccomm", "footer", "footerf",
    "footerl", "footerr", "footnote", "ftncn", "ftnsep", "ftnsepc", "header", "headerf",
    "headerl", "headerr", "keywords", "listtext", "nonshppict", "operator", "pntext",
    "pntxta", "pntxtb", "printim", "revtim", "rsidtbl", "subject", "themedata", "xe", "tc",
    "colorschememapping", "datastore", "latentstyles", "generator", "pgdsctbl", "xmlnstbl",
    "mmathpr", "company", "category", "manager", "hlinkbase", "bkmkstart", "bkmkend",
    "fldtype", "objdata", "objclass", "shpinst", "sp", "sn", "sv", "blipuid", "txfieldcode",
}  # fmt: skip
_SYMBOLS = {
    "emdash": "\u2014", "endash": "\u2013", "bullet": "\u2022", "lquote": "\u2018",
    "rquote": "\u2019", "ldblquote": "\u201c", "rdblquote": "\u201d", "tab": "\t",
    "emspace": " ", "enspace": " ", "qmspace": " ",
}  # fmt: skip
_HEX = re.compile(rb"\\'([0-9a-fA-F]{2})")
_HYPERLINK = re.compile(r'HYPERLINK\s+(?:\\l\s+)?"([^"]*)"|HYPERLINK\s+(\S+)')
_MARKER = re.compile(r"^(?:[\u2022\u25e6\u25aa\u00b7\u2013o-]|(\d{1,9})[.)])\t")


class RtfError(Said, ValueError):
    pass


@dataclass
class _State:
    dest: str = ""  # "" is the document's text
    bold: bool = False
    italic: bool = False
    strike: bool = False
    font: int = -1
    skip: int = 1  # characters after \u to skip
    link: str = ""
    # Paragraph properties, kept by groups as Word writes them.
    style: int = 0
    outline: int = -1
    ls: int = 0
    ilvl: int = 0
    table: bool = False
    indent: int = 0  # \\li, in twips
    pn: str = ""  # a list as older writers mark it: "bullet" or "number"


def read_rtf(data: bytes, pictures: Pictures, name: str = "The file") -> tuple[str, list[Block]]:
    """An RTF document's title, from its info, and its blocks."""
    if not data.lstrip().startswith(b"{\\rtf"):
        raise RtfError("{name} isn't an RTF JIG can read", name=name)
    return _Reader(pictures).read(data)


class _Reader:
    def __init__(self, pictures: Pictures):
        self.pictures = pictures
        self.tables = RtfTables()
        self.entries: list[Block | Item] = []
        self.spans: list[Span] = []
        self.rows: list[list[list[Span]]] = []
        self.cells: list[list[Span]] = []
        self.title: list[str] = []
        self.field: list[str] = []
        self.hex: list[str] = []
        self.binary: list[bytes] = []
        self.kind = ""
        self.high = 0  # a \\u that's the first half of a surrogate pair

    def read(self, data: bytes) -> tuple[str, list[Block]]:
        stack: list[_State] = []
        state = _State()
        pos, end = 0, len(data)
        while pos < end:
            found = _TOKEN.match(data, pos)
            if found is None:
                pos += 1
                continue
            pos = found.end()
            word, number, hexed, symbol, brace, text = found.groups()
            if brace == b"{":
                stack.append(state)
                state = replace(state)
                state.dest = "skip" if state.dest in ("skip", "pict") else state.dest
                continue
            if brace == b"}":
                self.closed(state, stack[-1] if stack else None)
                if not stack:
                    break
                state = stack.pop()
                continue
            if text is not None:
                self.text(state, text.decode(self.tables.charset(state.font), "replace"))
            elif hexed is not None:
                raw = bytearray([int(hexed, 16)])
                while (more := _HEX.match(data, pos)) is not None:
                    raw.append(int(more[1], 16))
                    pos = more.end()
                self.text(state, raw.decode(self.tables.charset(state.font), "replace"))
            elif symbol is not None:
                self.symbol(state, symbol)
            elif word is not None:
                word_s = word.decode()
                value = int(number) if number is not None else None
                if word_s == "bin" and value:
                    if state.dest == "pict":
                        self.binary.append(data[pos : pos + value])
                    pos += value
                    continue
                if word_s == "u" and value is not None:
                    self.unicode(state, value % 65536)
                    pos = self.skip_after_unicode(data, pos, state.skip)
                    continue
                self.word(state, word_s, value)
        self.end_paragraph(state, final=True)
        title = " ".join("".join(self.title).split())
        return title, nest(self.entries)

    def unicode(self, state: _State, code: int) -> None:
        """A \\u's character, a surrogate pair's two halves joined."""
        if 0xD800 <= code < 0xDC00:
            self.high = code
            return
        if 0xDC00 <= code < 0xE000:
            code = 0x10000 + ((self.high - 0xD800) << 10) + code - 0xDC00 if self.high else 0xFFFD
        self.high = 0
        self.text(state, chr(code))

    def skip_after_unicode(self, data: bytes, pos: int, count: int) -> int:
        """Past the characters that stand in for a \\u for readers without Unicode."""
        while count > 0 and pos < len(data):
            found = _TOKEN.match(data, pos)
            if found is None or found.group(5) or found.group(1) is not None:
                break
            if not any(found.groups()):  # a line's end, which isn't a character
                pos = found.end()
                continue
            if found.group(6) is not None:  # plain text: skip characters of it
                take = min(count, len(found.group(6)))
                pos += take
                count -= take
                continue
            pos = found.end()
            count -= 1
        return pos

    def symbol(self, state: _State, symbol: bytes) -> None:
        if symbol == b"*":
            if state.dest == "":
                state.dest = "star"  # an optional destination: skipped unless it's known
        elif symbol == b"~":
            self.text(state, "\u00a0")
        elif symbol == b"_":
            self.text(state, "\u2011")
        elif symbol in (b"\n", b"\r"):
            self.word(state, "par", None)
        elif symbol in (b"\\", b"{", b"}"):
            self.text(state, symbol.decode())

    def word(self, state: _State, word: str, value: int | None) -> None:
        on = value != 0
        dest = state.dest
        if dest == "skip":
            return
        if dest == "pict":
            if word in ("pngblip", "jpegblip"):
                self.kind = ".png" if word == "pngblip" else ".jpg"
            elif word in ("emfblip", "wmetafile", "macpict", "dibitmap", "wbitmap"):
                self.kind = ""
            return
        if dest == "star" or word in _SKIP:
            known = {"fldinst", "listtable", "listoverridetable", "shppict", "pict", "title"}
            state.dest = word if word in known else "skip"
            if word == "pict":
                self.hex, self.binary, self.kind = [], [], ""
            if word == "fldinst":
                self.field = []
            return
        if word in ("fonttbl", "stylesheet", "info", "title", "listtable", "listoverridetable"):
            state.dest = word
            return
        if word == "pict":
            state.dest, self.hex, self.binary, self.kind = "pict", [], [], ""
            return
        if word == "fldinst":
            state.dest, self.field = "fldinst", []
            return
        if word == "fldrslt":
            state.link = _link("".join(self.field))
            return
        if dest in TABLES:
            self.tables.word(word, value)
            return
        if dest in ("info", "fldinst", "title"):
            return
        if word == "ansicpg" and value:
            self.tables.codepage = f"cp{value}"
        elif word == "uc" and value is not None:
            state.skip = value
        elif word == "b":
            state.bold = on
        elif word == "i":
            state.italic = on
        elif word in ("strike", "striked"):
            state.strike = on
        elif word == "plain":
            state.bold = state.italic = state.strike = False
            state.font = -1
        elif word == "f" and value is not None:
            state.font = value
        elif word == "pard":
            state.style, state.outline, state.ls, state.ilvl = 0, -1, 0, 0
            state.table, state.pn, state.indent = False, "", 0
        elif word == "s" and value is not None:
            state.style = value
        elif word == "outlinelevel" and value is not None:
            state.outline = value
        elif word == "ls" and value is not None:
            state.ls = value
        elif word == "ilvl" and value is not None:
            state.ilvl = value
        elif word == "li" and value is not None:
            state.indent = value
        elif word == "intbl":
            state.table = True
        elif word in ("pnlvlblt", "pnlvlbody", "pndec"):
            state.pn = "bullet" if word == "pnlvlblt" else "number"
        elif word in ("par", "sect", "page"):
            self.end_paragraph(state)
        elif word == "line":
            self.spans.append(Span(raw=BREAK))
        elif word in ("cell", "nestcell"):
            while self.spans and self.spans[-1].raw == BREAK:
                self.spans.pop()
            self.cells.append(self.spans)
            self.spans = []
        elif word in ("row", "nestrow"):
            self.rows.append(self.cells)
            self.cells = []
        elif word in _SYMBOLS:
            self.text(state, _SYMBOLS[word])

    def text(self, state: _State, text: str) -> None:
        dest = state.dest
        if dest == "":
            self.spans.append(
                Span(
                    text,
                    bold=state.bold,
                    italic=state.italic,
                    strike=state.strike,
                    code=self.tables.mono(state.font),
                    link=state.link,
                )
            )
        elif dest == "fldinst":
            self.field.append(text)
        elif dest == "title":
            self.title.append(text)
        elif dest == "pict":
            self.hex.append(text)
        else:
            self.tables.text(dest, text)

    def closed(self, state: _State, outer: _State | None) -> None:
        """A group's end: a table's entry kept, a picture added."""
        dest = state.dest
        inner = outer is not None and outer.dest == dest
        if dest in TABLES:
            self.tables.closed(dest, inner)
        elif dest == "pict" and not inner:
            hexed = re.sub(r"[^0-9a-fA-F]", "", "".join(self.hex))
            data = b"".join(self.binary) or bytes.fromhex(hexed[: len(hexed) // 2 * 2])
            if data and self.kind:
                key = len(self.pictures.found)
                self.spans.append(self.pictures.add(data, self.kind, key=key))
            self.hex, self.binary = [], []

    def end_paragraph(self, state: _State, final: bool = False) -> None:
        spans, self.spans = self.spans, []
        if state.table and not final:
            self.spans = spans + [Span(raw=BREAK)] if spans else []
            return
        if self.rows or self.cells:
            if self.cells:
                self.rows.append(self.cells)
            self.entries.append(Table(self.rows))
            self.rows, self.cells = [], []
        if not any(s.raw or s.text.strip() for s in spans):
            return
        outline = state.outline if state.outline >= 0 else self.tables.outline(state.style)
        if 0 <= outline < 6:
            self.entries.append(Heading(outline + 1, spans))
        elif state.ls:
            ordered = self.tables.ordered(state.ls, state.ilvl)
            self.entries.append(Item(state.ilvl, ordered, [Para(spans)]))
        elif state.pn:
            self.entries.append(Item(0, state.pn == "number", [Para(spans)]))
        elif typed := _MARKER.match(text_of(spans).lstrip()):
            # A list as writers without a list table write it, its bullet or number typed.
            text = text_of(spans)
            spans = _drop(spans, len(text) - len(text.lstrip()) + typed.end())
            depth = max(0, round(state.indent / 360) - 1)
            self.entries.append(Item(depth, typed[1] is not None, [Para(spans)]))
        elif all(s.code for s in spans if s.text.strip()) and not any(s.raw for s in spans):
            last = self.entries[-1] if self.entries else None
            if isinstance(last, Code):
                last.text += "\n" + text_of(spans)
            else:
                self.entries.append(Code(text_of(spans)))
        else:
            self.entries.append(Para(spans))


def _drop(spans: list[Span], count: int) -> list[Span]:
    """Spans without their first `count` characters."""
    out = []
    for span in spans:
        if count > 0 and not span.raw:
            take = min(count, len(span.text))
            count -= take
            span = replace(span, text=span.text[take:])
        out.append(span)
    return out


def _link(instruction: str) -> str:
    found = _HYPERLINK.search(instruction)
    return (found[1] or found[2] or "") if found else ""
