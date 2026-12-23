"""DOCX read as Markdown's blocks (docs/nodes/documents/word-documents.md#reading-documents), by
`python-docx`: headings by their styles (Heading 1 to 6, Title, or a style's outline level), lists
by Word's numbering, bulleted or numbered at their level, quotes and code by their styles' names,
tables (a merged cell's text once), bold, italic, struck and code runs, links, line breaks and
pictures, each a `Pictures` name."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any

import docx
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table as DocxTable
from docx.text.hyperlink import Hyperlink
from docx.text.paragraph import Paragraph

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

_HEADING = re.compile(r"^(?:heading\s*(\d)|title)$", re.I)
_LISTED = re.compile(r"^list (bullet|number)(?: (\d))?$")
_MONO = re.compile(r"courier|consolas|mono|menlo|monaco|lucida console", re.I)
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_T = f"{_W}t"
_R = f"{_W}r"
_RPR = f"{_W}rPr"
_FONTS = f"{_W}rFonts"
_LINK = f"{_W}hyperlink"
_OFF = ("0", "false", "off")
_VAL = f"{_W}val"
_PATHS: dict[tuple[str, ...], str] = {}  # each path `_value` looks up, joined once
_BLIP = "{http://schemas.openxmlformats.org/drawingml/2006/main}blip"
_DOC_PR = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}docPr"


class DocxError(Said, ValueError):
    pass


def read_docx(path: Path, pictures: Pictures) -> tuple[str, list[Block]]:
    """A DOCX's title, from its properties, and its blocks."""
    try:
        document: Any = docx.Document(str(path))
    except (PackageNotFoundError, zipfile.BadZipFile, KeyError, ValueError) as e:
        raise DocxError("{name} isn't a DOCX JIG can read", name=path.name) from e
    return document.core_properties.title or "", _Reader(document, pictures).read()


class _Reader:
    def __init__(self, document: Any, pictures: Pictures):
        self.document = document
        self.pictures = pictures
        self.formats = _number_formats(document)
        # Styles by id, read once: python-docx's lookups search them all for each run.
        self.styles: dict[str, tuple[str, str, Any]] = {}
        self.default = ""
        for style in document.styles.element.findall(f"{_W}style"):
            sid, name, based = (
                style.get(f"{_W}styleId", ""),
                style.find(f"{_W}name"),
                style.find(f"{_W}basedOn"),
            )
            self.styles[sid] = (
                (name.get(f"{_W}val", "") if name is not None else "").lower(),
                based.get(f"{_W}val", "") if based is not None else "",
                style,
            )
            if style.get(f"{_W}type") == "paragraph" and style.get(f"{_W}default") in ("1", "true"):
                self.default = sid
        self.chains: dict[str, list[str]] = {}

    def names(self, sid: str) -> list[str]:
        """A style's name and those of the styles it's based on, lower case."""
        if sid not in self.chains:
            names, at = [], sid
            while at in self.styles and len(names) < 10:
                names.append(self.styles[at][0])
                at = self.styles[at][1]
            self.chains[sid] = names or [""]
        return self.chains[sid]

    def style_of(self, paragraph: Paragraph) -> str:
        return _value(paragraph._p, "pPr", "pStyle") or self.default

    def read(self) -> list[Block]:
        entries: list[Block | Item] = []
        for block in self.document.iter_inner_content():
            if isinstance(block, DocxTable):
                entries.append(self.table(block))
                continue
            sid = self.style_of(block)
            styles = self.names(sid)
            spans = self.spans(block)
            level = next((_heading(s) for s in styles if _heading(s)), 0) or _outline(block)
            numbered = _numbering(block, self.styles[sid][2] if sid in self.styles else None)
            # Word's List Bullet 2 and the like are a list of their own at level 0, indented.
            listed = _LISTED.match(styles[0])
            if level:
                entries.append(Heading(level, spans))
            elif listed:
                depth = int(listed[2]) - 1 if listed[2] else 0
                entries.append(Item(depth, listed[1] == "number", [Para(spans)]))
            elif numbered:
                num, depth = numbered
                kind, start = self.formats.get((num, depth), ("bullet", 1))
                ordered = kind not in ("bullet", "none")
                entries.append(Item(depth, ordered, [Para(spans)], start))
            elif any(s in ("quote", "intense quote", "block text") for s in styles):
                last = entries[-1] if entries else None
                if isinstance(last, Quote):
                    last.blocks.append(Para(spans))
                else:
                    entries.append(Quote([Para(spans)]))
            elif any("code" in s or "preformatted" in s for s in styles):
                last = entries[-1] if entries else None
                if isinstance(last, Code):
                    last.text += "\n" + block.text
                else:
                    entries.append(Code(block.text))
            elif not spans and _value(block._p, "pPr", "pBdr", "bottom") not in ("", "nil", "none"):
                entries.append(Rule())  # an empty paragraph with a line under it
            else:
                entries.append(Para(spans))
        return nest(entries)

    def table(self, table: DocxTable) -> Table:
        rows = []
        for row in table.rows:
            cells, seen = [], set()
            for cell in row.cells:
                merged = id(cell._tc) in seen
                seen.add(id(cell._tc))
                spans: list[Span] = []
                for i, p in enumerate([] if merged else cell.paragraphs):
                    spans += ([Span(raw=BREAK)] if i else []) + self.spans(p)
                cells.append(spans)
            rows.append(cells)
        return Table(rows)

    def spans(self, paragraph: Paragraph) -> list[Span]:
        """Its runs and links' runs, as python-docx's `iter_inner_content` gives them, read
        from the elements: its xpath and properties were most of the time a long one took."""
        out: list[Span] = []
        for part in paragraph._p:
            if part.tag == _R:
                out += self.run(part, "")
            elif part.tag == _LINK:
                url = Hyperlink(part, paragraph).url
                for r in part.iterchildren(_R):
                    out += self.run(r, url)
        return out

    def run(self, r: Any, link: str) -> list[Span]:
        props = r.find(_RPR)
        found = _value(r, "rPr", "rStyle")
        style = self.styles[found][0] if found in self.styles else ""
        fonts = props.find(_FONTS) if props is not None else None
        font = fonts.get(f"{_W}ascii", "") if fonts is not None else ""
        marks = Span(
            bold=_on(props, "b") or style in ("strong", "bold"),
            italic=_on(props, "i") or style in ("emphasis", "intense emphasis"),
            strike=_on(props, "strike") or _on(props, "dstrike"),
            code="code" in style or "verbatim" in style or bool(font and _MONO.search(font)),
            link=link,
        )
        out: list[Span] = []
        for i, line in enumerate(_text(r).split("\n")):
            if i:
                out.append(Span(raw=BREAK))
            if line:
                out.append(Span(**{**vars(marks), "text": line.replace("\t", " ")}))
        for blip in r.iter(_BLIP):
            rid = blip.get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
            )
            part = self.document.part.related_parts.get(rid) if rid else None
            if part is None:
                continue
            alt = [d.get("descr", "") for d in r.iter(_DOC_PR)]
            out.append(self.pictures.add(part.blob, str(part.partname), alt[0] if alt else "", rid))
        return out


def _text(r: Any) -> str:
    """A run's text, its tabs and line breaks, as python-docx's `Run.text` has it without its
    xpath, which is most of the time a long document takes."""
    out = []
    for child in r:
        tag = child.tag
        if tag == _T:
            out.append(child.text or "")
        elif tag == f"{_W}tab":
            out.append("\t")
        elif tag in (f"{_W}br", f"{_W}cr") and child.get(f"{_W}type") in (None, "textWrapping"):
            out.append("\n")
        elif tag == f"{_W}noBreakHyphen":
            out.append("-")
    return "".join(out)


def _on(props: Any, tag: str) -> bool:
    """Whether a run's toggle (`b`, `i`, `strike`…) is on, as python-docx reads it: there, and
    its w:val not off."""
    found = props.find(_W + tag) if props is not None else None
    return found is not None and found.get(f"{_W}val", "true").lower() not in _OFF


def _value(element: Any, *path: str) -> str:
    """The w:val of the element at a path of Word's tags under `element`, or empty. A path
    found with `find`, as python-docx's `xpath` compiles each one it's given."""
    if (at := _PATHS.get(path)) is None:
        at = _PATHS[path] = "/".join(_W + tag for tag in path)
    found = element.find(at)
    return found.get(_VAL, "") if found is not None else ""


def _heading(name: str) -> int:
    found = _HEADING.match(name)
    return (int(found[1]) if found[1] else 1) if found else 0


def _outline(paragraph: Paragraph) -> int:
    """A heading level from an outline level, 0 for body text."""
    found = _value(paragraph._p, "pPr", "outlineLvl")
    level = int(found) + 1 if found.isdigit() else 0
    return level if level <= 6 else 0


def _numbering(paragraph: Paragraph, style: Any) -> tuple[str, int] | None:
    """A list paragraph's numbering and level, its own or its style's."""
    for element in (paragraph._p, style):
        if element is None:
            continue
        num = _value(element, "pPr", "numPr", "numId")
        if num and num != "0":
            level = _value(element, "pPr", "numPr", "ilvl")
            return num, int(level) if level.isdigit() else 0
    return None


def _number_formats(document: Any) -> dict[tuple[str, int], tuple[str, int]]:
    """Each numbering's levels' formats (`bullet`, `decimal`…) and the numbers they start at,
    by its id and level."""
    try:
        numbering = document.part.numbering_part.element
    except (NotImplementedError, KeyError):
        return {}
    abstract: dict[str, dict[int, tuple[str, int]]] = {}
    for a in numbering.findall(f"{_W}abstractNum"):
        levels = abstract.setdefault(a.get(f"{_W}abstractNumId"), {})
        for lvl in a.findall(f"{_W}lvl"):
            level = _number(lvl.get(f"{_W}ilvl", "0"), 0)
            levels[level] = (_value(lvl, "numFmt"), _number(_value(lvl, "start"), 1))
    formats = {}
    for num in numbering.findall(f"{_W}num"):
        ref = num.find(f"{_W}abstractNumId")
        over = {
            _number(o.get(f"{_W}ilvl", "0"), 0): _number(_value(o, "startOverride"), 1)
            for o in num.findall(f"{_W}lvlOverride")
            if _value(o, "startOverride")
        }
        for level, (fmt, start) in abstract.get(
            ref.get(f"{_W}val") if ref is not None else "", {}
        ).items():
            formats[(num.get(f"{_W}numId"), level)] = (fmt, over.get(level, start))
    return formats


def _number(text: str, default: int) -> int:
    return int(text) if text.isdigit() else default
