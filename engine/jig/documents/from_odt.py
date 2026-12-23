"""ODT read as Markdown's blocks (docs/nodes/documents/word-documents.md#reading-documents): the
OpenDocument text LibreOffice writes, its `content.xml` read with lxml. Headings by their outline
level, lists bulleted or numbered by their list style, quotes and code by their paragraph styles'
names, tables, bold, italic, struck and monospaced text by its styles, links, line breaks and
pictures, each a `Pictures` name."""

from __future__ import annotations

import posixpath
import re
import zipfile
from pathlib import Path

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from ..messages import Said
from .markdown import (
    BREAK,
    Block,
    Code,
    Heading,
    Item,
    Para,
    Pictures,
    Quote,
    Rule,
    Span,
    Table,
    nest,
)

_NS = {
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "style": "urn:oasis:names:tc:opendocument:xmlns:style:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "draw": "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0",
    "fo": "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0",
    "xlink": "http://www.w3.org/1999/xlink",
    "svg": "urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0",
    "dc": "http://purl.org/dc/elements/1.1/",
}
T, S, TB, D = (f"{{{_NS[k]}}}" for k in ("text", "style", "table", "draw"))
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)
_MONO = re.compile(r"courier|consolas|mono|menlo|monaco|lucida console", re.I)
# Most of a document is pictures at most, so a part this big isn't one.
_MOST = 200 * 1024 * 1024


class OdtError(Said, ValueError):
    pass


def read_odt(path: Path, pictures: Pictures) -> tuple[str, list[Block]]:
    """An ODT's title, from its metadata, and its blocks."""
    try:
        with zipfile.ZipFile(path) as z:
            content = _xml(z, "content.xml")
            styles = _xml(z, "styles.xml") if "styles.xml" in z.namelist() else None
            meta = _xml(z, "meta.xml") if "meta.xml" in z.namelist() else None
            reader = _Reader(z, pictures, [x for x in (styles, content) if x is not None])
            body = content.find("office:body/office:text", _NS)
            if body is None:
                raise OdtError("{name} isn't a text document", name=path.name)
            blocks = nest(reader.entries(body, 0, ""))
    except (zipfile.BadZipFile, KeyError, etree.XMLSyntaxError, OSError) as e:
        raise OdtError("{name} isn't an ODT JIG can read", name=path.name) from e
    title = meta.findtext(".//dc:title", "", _NS) if meta is not None else ""
    return " ".join(title.split()), blocks


def _xml(z: zipfile.ZipFile, name: str) -> etree._Element:
    if z.getinfo(name).file_size > _MOST:
        raise KeyError(name)
    return etree.fromstring(z.read(name), _PARSER)


class _Reader:
    def __init__(self, z: zipfile.ZipFile, pictures: Pictures, trees: list[etree._Element]):
        self.zip = z
        self.pictures = pictures
        self.styles: dict[str, etree._Element] = {}
        self.lists: dict[str, dict[int, bool]] = {}  # each level, ordered or not
        self.starts: dict[str, dict[int, int]] = {}  # each numbered level's first number
        for tree in trees:
            for style in tree.iter(f"{S}style"):
                self.styles[style.get(f"{S}name", "")] = style
            for ls in tree.iter(f"{T}list-style"):
                levels = self.lists.setdefault(ls.get(f"{S}name", ""), {})
                starts = self.starts.setdefault(ls.get(f"{S}name", ""), {})
                for level in ls:
                    depth = int(level.get(f"{T}level", "1")) - 1
                    levels[depth] = level.tag == f"{T}list-level-style-number"
                    start = level.get(f"{T}start-value", "1")
                    starts[depth] = int(start) if start.isdigit() else 1
        self.marks: dict[str, Span] = {}

    def entries(self, el: etree._Element, depth: int, list_style: str) -> list[Block | Item]:
        out: list[Block | Item] = []
        for child in el:
            tag = child.tag
            if tag == f"{T}h":
                level = child.get(f"{T}outline-level", "1")
                out.append(Heading(int(level) if level.isdigit() else 1, self.spans(child)))
            elif (
                tag == f"{T}p" and "title" in self.style_names(child.get(f"{T}style-name", ""))[:1]
            ):
                out.append(Heading(1, self.spans(child)))
            elif tag == f"{T}p" and (para := self.para(child, out)) is not None:
                out.append(para)
            elif tag == f"{T}list":
                style = child.get(f"{T}style-name") or list_style
                out.extend(self.items(child, depth, style))
            elif tag == f"{TB}table":
                out.append(self.table(child))
            elif tag in (f"{T}section", f"{T}index-body", f"{T}table-of-content"):
                out.extend(self.entries(child, depth, list_style))
        return out

    def items(self, el: etree._Element, depth: int, style: str) -> list[Block | Item]:
        """A list's items at a depth, a list inside one as items deeper, after it."""
        ordered = self.lists.get(style, {}).get(depth, False)
        start = self.starts.get(style, {}).get(depth, 1)
        out: list[Block | Item] = []
        for item in el:
            if item.tag not in (f"{T}list-item", f"{T}list-header"):
                continue
            first = item.get(f"{T}start-value", "")
            start = int(first) if first.isdigit() else start
            own: Item | None = None
            for entry in self.entries(item, depth + 1, style):
                if isinstance(entry, Item):
                    out.append(entry)
                elif own is None:
                    own = Item(depth, ordered, [entry], start)
                    out.append(own)
                else:
                    own.blocks.append(entry)
        return out

    def para(self, p: etree._Element, before: list) -> Block | None:
        names = self.style_names(p.get(f"{T}style-name", ""))
        if any("preformatted" in n or "code" in n for n in names):
            text = "".join(_plain(p))
            if before and isinstance(before[-1], Code):
                before[-1].text += "\n" + text
                return None
            return Code(text)
        spans = self.spans(p)
        if not spans and "horizontal line" in names:
            return Rule()
        if any("quotation" in n or n == "quote" for n in names):
            if before and isinstance(before[-1], Quote):
                before[-1].blocks.append(Para(spans))
                return None
            return Quote([Para(spans)])
        return Para(spans)

    def style_names(self, name: str) -> list[str]:
        """A paragraph style's names and its parents', lower case, as LibreOffice shows them."""
        names = []
        while name and len(names) < 10:
            style = self.styles.get(name)
            shown = style.get(f"{S}display-name") if style is not None else None
            names.append((shown or name).replace("_20_", " ").lower())
            name = style.get(f"{S}parent-style-name", "") if style is not None else ""
        return names

    def mark(self, name: str) -> Span:
        """The marks a text style gives, its parents' too."""
        key = name
        if key not in self.marks:
            span, chain = Span(), []
            while name and len(chain) < 10:
                style = self.styles.get(name)
                if style is None:
                    break
                chain.append(style)
                name = style.get(f"{S}parent-style-name", "")
            for style in reversed(chain):
                props = style.find(f"{S}text-properties")
                if props is None:
                    continue
                if (weight := props.get(f"{{{_NS['fo']}}}font-weight")) is not None:
                    span.bold = weight in ("bold", "600", "700", "800", "900")
                if (italic := props.get(f"{{{_NS['fo']}}}font-style")) is not None:
                    span.italic = italic in ("italic", "oblique")
                if (strike := props.get(f"{S}text-line-through-style")) is not None:
                    span.strike = strike != "none"
                if font := props.get(f"{S}font-name"):
                    span.code = bool(_MONO.search(font))
            self.marks[key] = span
        return self.marks[key]

    def spans(self, el: etree._Element, marks: Span | None = None) -> list[Span]:
        marks = marks or Span()
        out: list[Span] = []
        if el.text:
            out.append(Span(**{**vars(marks), "text": el.text}))
        for child in el:
            tag = child.tag
            if tag == f"{T}span":
                own = self.mark(child.get(f"{T}style-name", ""))
                merged = Span(
                    bold=marks.bold or own.bold,
                    italic=marks.italic or own.italic,
                    strike=marks.strike or own.strike,
                    code=marks.code or own.code,
                    link=marks.link,
                )
                out += self.spans(child, merged)
            elif tag == f"{T}a":
                href = child.get(f"{{{_NS['xlink']}}}href", "")
                out += self.spans(child, Span(**{**vars(marks), "link": href}))
            elif tag == f"{T}s":
                count = child.get(f"{T}c", "1")
                out.append(Span(" " * (int(count) if count.isdigit() else 1)))
            elif tag == f"{T}tab":
                out.append(Span(" "))
            elif tag == f"{T}line-break":
                out.append(Span(raw=BREAK))
            elif tag == f"{D}frame":
                out += self.frame(child)
            elif tag not in (f"{T}note", f"{T}bookmark-ref", f"{{{_NS['office']}}}annotation"):
                out += self.spans(child, marks)
            if child.tail:
                out.append(Span(**{**vars(marks), "text": child.tail}))
        return out

    def frame(self, frame: etree._Element) -> list[Span]:
        alt = frame.findtext("svg:desc", "", _NS) or frame.findtext("svg:title", "", _NS)
        for image in frame.iter(f"{D}image"):
            href = image.get(f"{{{_NS['xlink']}}}href", "")
            name = posixpath.normpath(href.removeprefix("./"))
            if href and not href.startswith(("http:", "https:", "/", "..")):
                try:
                    info = self.zip.getinfo(name)
                except KeyError:
                    continue
                if info.file_size <= _MOST:
                    return [self.pictures.add(self.zip.read(info), name, alt)]
        text = frame.find(f"{D}text-box")
        return self.spans(text) if text is not None else []

    def table(self, table: etree._Element) -> Table:
        rows = []
        for row in table.iter(f"{TB}table-row"):
            cells = []
            for cell in row:
                if cell.tag not in (f"{TB}table-cell", f"{TB}covered-table-cell"):
                    continue
                spans: list[Span] = []
                for i, p in enumerate(c for c in cell if c.tag in (f"{T}p", f"{T}h")):
                    spans += ([Span(raw=BREAK)] if i else []) + self.spans(p)
                repeat = cell.get(f"{TB}number-columns-repeated", "1")
                cells += [spans] * min(int(repeat) if repeat.isdigit() else 1, 100)
            rows.append(cells)
        while rows and all(not c for c in rows[-1]):
            rows.pop()
        # LibreOffice repeats an empty cell to the sheet's edge.
        width = max((i + 1 for row in rows for i, c in enumerate(row) if c), default=0)
        return Table([row[:width] for row in rows])


def _plain(el: etree._Element) -> list[str]:
    """An element's text as it shows, spaces and tabs as written."""
    out = [el.text or ""]
    for child in el:
        if child.tag == f"{T}s":
            count = child.get(f"{T}c", "1")
            out.append(" " * (int(count) if count.isdigit() else 1))
        elif child.tag == f"{T}tab":
            out.append("\t")
        elif child.tag == f"{T}line-break":
            out.append("\n")
        else:
            out += _plain(child)
        out.append(child.tail or "")
    return out
