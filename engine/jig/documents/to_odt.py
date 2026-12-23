"""An ODT written from Markdown's blocks (docs/nodes/documents/word-documents.md#writing-documents),
by odfpy, in LibreOffice's own style names: Heading 1 to 6, Text Body, Quotations, Preformatted
Text, Table Heading and Contents, each added when the template hasn't it. Marks are automatic
styles, links and pictures (fitted to the page, their descriptions kept) as LibreOffice writes them,
and each list has a list style of its own. A template's (ODT or OTT) styles and pages are kept, its
text left out."""

from __future__ import annotations

import hashlib
import io
import zipfile
from pathlib import Path
from typing import Any

from odf import dc, draw, svg, teletype
from odf import table as t
from odf import text as x
from odf.namespaces import OFFICENS, TEXTNS
from odf.opendocument import OpenDocumentText, load
from odf.style import (
    FontFace,
    ListLevelProperties,
    ParagraphProperties,
    Style,
    TableCellProperties,
    TextProperties,
)

from ..messages import Said
from .markdown import BREAK, Block, Code, Heading, List, Para, Quote, Rule, Span, Table
from .writing import Find, fitted, runs

_MONO = "Liberation Mono"
_WIDTH = 17.0  # centimetres a picture is at most: A4's width less LibreOffice's margins
_BULLETS = "•◦▪"
_TEXT = "application/vnd.oasis.opendocument.text"
_BORDER = "0.5pt solid #000000"
# Named paragraph styles: (name, LibreOffice's display name, properties).
_NAMED: dict[str, tuple[str, dict[str, str], dict[str, str]]] = {
    "Text_20_body": ("Text Body", {"marginbottom": "0.25cm"}, {}),
    "Quotations": ("Quotations", {"marginleft": "1cm", "marginright": "1cm"}, {}),
    "Preformatted_20_Text": ("Preformatted Text", {}, {"fontname": _MONO, "fontsize": "10pt"}),
    "Table_20_Contents": ("Table Contents", {}, {}),
    "Table_20_Heading": ("Table Heading", {}, {"fontweight": "bold"}),
    "Horizontal_20_Line": ("Horizontal Line", {"borderbottom": _BORDER, "padding": "0cm"}, {}),
}
_SIZES = ("130%", "115%", "101%", "95%", "85%", "85%")


class OdtWriteError(Said, ValueError):
    pass


def write_odt(blocks: list[Block], title: str, find: Find, template: Path | None) -> bytes:
    """The ODT's bytes, in `template`'s styles (an ODT or OTT) when there is one."""
    if template:
        try:
            document: Any = load(str(template))
        except (zipfile.BadZipFile, KeyError, ValueError, OSError) as e:
            raise OdtWriteError(
                "{name} isn't an ODT template JIG can use", name=template.name
            ) from e
        document.mimetype = _TEXT
        for child in list(document.text.childNodes):
            if not child.qname[1].endswith("-decls") and child.qname != (OFFICENS, "forms"):
                document.text.removeChild(child)
    else:
        document = OpenDocumentText()
    writer = _Writer(document, find)
    writer.blocks(blocks, document.text, False)
    if title:
        document.meta.addElement(dc.Title(text=title))
    out = io.BytesIO()
    document.write(out)
    return out.getvalue()


class _Writer:
    def __init__(self, document: Any, find: Find):
        self.document = document
        self.find = find
        self.named = {s.getAttribute("name") for s in document.styles.getElementsByType(Style)}
        self.marks: dict[tuple[bool, bool, bool, bool], str] = {}
        self.counts = {"list": 0, "frame": 0, "table": 0}
        self.mono = False
        # Tables in a list's items, which ODF doesn't allow there, put after the list.
        self.after: list[Any] = []
        self.cell = self.automatic(
            "TableCell", "table-cell", TableCellProperties(border=_BORDER, padding="0.1cm")
        )

    def automatic(self, name: str, family: str, *properties: Any) -> str:
        made = Style(name=name, family=family)
        for p in properties:
            made.addElement(p)
        self.document.automaticstyles.addElement(made)
        return name

    def style(self, name: str) -> str:
        """A named paragraph style, added to the document's styles when it hasn't it."""
        if name in self.named:
            return name
        self.named.add(name)
        if name.startswith("Heading_20_"):
            level = int(name[-1])
            made = Style(name=name, displayname=f"Heading {level}", family="paragraph")
            made.setAttribute("defaultoutlinelevel", str(level))
            made.addElement(ParagraphProperties(margintop="0.42cm", marginbottom="0.21cm"))
            made.addElement(TextProperties(fontsize=_SIZES[level - 1], fontweight="bold"))
        else:
            display, paragraph, text = _NAMED[name]
            made = Style(name=name, displayname=display, family="paragraph")
            if paragraph:
                made.addElement(ParagraphProperties(**paragraph))
            if text:
                self.font()
                made.addElement(TextProperties(**text))
        self.document.styles.addElement(made)
        return name

    def font(self) -> None:
        if not self.mono:
            self.mono = True
            self.document.fontfacedecls.addElement(
                FontFace(
                    name=_MONO,
                    fontfamily=f"'{_MONO}'",
                    fontfamilygeneric="modern",
                    fontpitch="fixed",
                )
            )

    def mark(self, span: Span) -> str:
        """The automatic text style for a span's marks, made the first time they're used."""
        key = (span.bold, span.italic, span.strike, span.code)
        if key not in self.marks:
            props: dict[str, str] = {}
            if span.bold:
                props["fontweight"] = "bold"
            if span.italic:
                props["fontstyle"] = "italic"
            if span.strike:
                props["textlinethroughstyle"] = "solid"
            if span.code:
                self.font()
                props["fontname"] = _MONO
            self.marks[key] = self.automatic(
                f"T{len(self.marks) + 1}", "text", TextProperties(**props)
            )
        return self.marks[key]

    # ── Blocks ──────────────────────────────────────────────────────────

    def blocks(self, blocks: list[Block], into: Any, quoted: bool) -> None:
        for block in blocks:
            self.block(block, into, quoted)

    def block(self, block: Block, into: Any, quoted: bool) -> None:
        if isinstance(block, Heading):
            level = max(1, min(block.level, 6))
            made = x.H(outlinelevel=level, stylename=self.style(f"Heading_20_{level}"))
            into.addElement(self.fill(made, block.spans))
        elif isinstance(block, Para):
            style = self.style("Quotations" if quoted else "Text_20_body")
            into.addElement(self.fill(x.P(stylename=style), block.spans))
        elif isinstance(block, Quote):
            self.blocks(block.blocks, into, True)
        elif isinstance(block, Code):
            style = self.style("Preformatted_20_Text")
            for line in block.text.strip("\n").split("\n"):
                made = x.P(stylename=style)
                teletype.addTextToElement(made, line)
                into.addElement(made)
        elif isinstance(block, Rule):
            into.addElement(x.P(stylename=self.style("Horizontal_20_Line")))
        elif isinstance(block, List):
            made = x.List(stylename=self.list_style(block))
            inside = into.qname == (TEXTNS, "list-item")  # its tables go after the outer list
            outer, self.after = (self.after, self.after) if inside else (self.after, [])
            self.list(block, made, quoted)
            into.addElement(made)
            for table in [] if inside else self.after:
                into.addElement(table)
            self.after = outer
        else:
            self.table(block, into)

    def list(self, block: List, made: Any, quoted: bool) -> None:
        for i, item in enumerate(block.items):
            entry = x.ListItem()
            if i == 0 and block.ordered and block.start != 1:
                entry.setAttrNS(TEXTNS, "start-value", str(max(0, block.start)))
            for inner in item:
                if isinstance(inner, List):
                    nested = x.List()
                    self.list(inner, nested, quoted)
                    entry.addElement(nested)
                else:
                    self.block(inner, entry, quoted)
            made.addElement(entry)

    def list_style(self, block: List) -> str:
        """A list style for a list and those in it, each level bulleted or numbered as the
        level's first list is."""
        kinds: dict[int, List] = {}
        stack = [(block, 1)]
        while stack:
            found, level = stack.pop()
            kinds.setdefault(min(level, 10), found)
            stack += [(b, level + 1) for item in found.items for b in item if isinstance(b, List)]
        self.counts["list"] += 1
        name = f"L{self.counts['list']}"
        made = x.ListStyle(name=name)
        for level in range(1, 11):
            space = ListLevelProperties(
                spacebefore=f"{0.635 * level:.3f}cm", minlabelwidth="0.635cm"
            )
            found = kinds.get(level)
            if found is not None and found.ordered:
                kind = x.ListLevelStyleNumber(level=level, numformat="1", numsuffix=".")
                kind.setAttribute("startvalue", str(max(0, found.start)))
            else:
                kind = x.ListLevelStyleBullet(level=level, bulletchar=_BULLETS[(level - 1) % 3])
            kind.addElement(space)
            made.addElement(kind)
        self.document.automaticstyles.addElement(made)
        return name

    def table(self, block: Table, into: Any) -> None:
        rows = [row for row in block.rows if row]
        if not rows:
            return
        width = max(len(row) for row in rows)
        self.counts["table"] += 1
        made = t.Table(name=f"Table{self.counts['table']}")
        made.addElement(t.TableColumn(numbercolumnsrepeated=width))
        heading = t.TableHeaderRows()
        made.addElement(heading)
        for r, row in enumerate(rows):
            line = t.TableRow()
            style = self.style("Table_20_Heading" if r == 0 else "Table_20_Contents")
            for c in range(width):
                cell = t.TableCell(valuetype="string", stylename=self.cell)
                cell.addElement(self.fill(x.P(stylename=style), row[c] if c < len(row) else []))
                line.addElement(cell)
            (heading if r == 0 else made).addElement(line)
        if into.qname == (TEXTNS, "list-item"):
            self.after.append(made)
        else:
            into.addElement(made)

    # ── Text ────────────────────────────────────────────────────────────

    def fill(self, paragraph: Any, spans: list[Span]) -> Any:
        for span in runs(spans):
            if span.raw == BREAK:
                paragraph.addElement(x.LineBreak())
            elif span.image:
                self.picture(paragraph, span)
            else:
                into = paragraph
                if span.link:
                    into = x.A(href=span.link, type="simple")
                    paragraph.addElement(into)
                if span.bold or span.italic or span.strike or span.code:
                    marked = x.Span(stylename=self.mark(span))
                    into.addElement(marked)
                    into = marked
                teletype.addTextToElement(into, span.text)
        return paragraph

    def picture(self, paragraph: Any, span: Span) -> None:
        found = fitted(self.find(span.image))
        if found is None:
            if span.text:
                teletype.addTextToElement(paragraph, span.text)
            return
        width = found.width / found.dpi * 2.54
        scale = min(1.0, _WIDTH / width) if width else 1.0
        height = found.height / found.dpi * 2.54 * scale
        name = f"Pictures/{hashlib.sha256(found.data).hexdigest()[:32]}.{found.ext}"
        href = self.document.addPicture(
            name, f"image/{'jpeg' if found.ext == 'jpg' else found.ext}", found.data
        )
        self.counts["frame"] += 1
        frame = draw.Frame(
            name=f"Picture {self.counts['frame']}",
            anchortype="as-char",
            width=f"{width * scale:.3f}cm",
            height=f"{height:.3f}cm",
        )
        frame.addElement(draw.Image(href=href, type="simple", show="embed", actuate="onLoad"))
        if span.text:
            frame.addElement(svg.Desc(text=span.text))
        paragraph.addElement(frame)
