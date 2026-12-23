"""A DOCX written from Markdown's blocks (docs/nodes/documents/word-documents.md#writing-documents),
by python-docx: headings in Heading 1 to 6, quotes in Quote, code in Code (made when the template
hasn't it), tables in Table Grid with their first row repeated as a heading, links, pictures
fitted to the page with their descriptions, and lists numbered by a definition of their own, one
for each list, so every list starts at its own number in any template. A template's styles,
page and headers are kept, its text left out."""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from typing import Any

import docx
from docx.document import _Body
from docx.enum.style import WD_STYLE_TYPE
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Emu, Inches, Pt, RGBColor

from ..messages import Said
from .markdown import BREAK, Block, Code, Heading, List, Para, Quote, Rule, Span, Table
from .writing import Find, fitted, runs

_MONO = "Courier New"
_BULLETS = "•◦▪"
_INDENT = 720  # twentieths of a point a level indents
_TEMPLATE = re.compile(rb"wordprocessingml\.template\.main\+xml")
_CHUNK = 100  # blocks written aside before they're moved into the body


class DocxWriteError(Said, ValueError):
    pass


def write_docx(blocks: list[Block], title: str, find: Find, template: Path | None) -> bytes:
    """The DOCX's bytes, in `template`'s styles (a DOCX or DOTX) when there is one."""
    document: Any = _open(template) if template else docx.Document()
    if template:
        body = document.element.body
        for child in list(body):
            if child.tag != qn("w:sectPr"):
                body.remove(child)
    writer = _Writer(document, find)
    aside = _Aside(document, writer.width)
    body = document.element.body
    end = body.sectPr
    for at in range(0, len(blocks), _CHUNK):
        writer.blocks(blocks[at : at + _CHUNK], aside, False)
        for child in list(aside.element):
            if end is not None:
                end.addprevious(child)
            else:
                body.append(child)
    if title:
        document.core_properties.title = title
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def _open(template: Path) -> Any:
    """A template opened as a document: a DOTX's main part is a template's, which python-docx
    won't open, so it's read as a document's."""
    try:
        data = template.read_bytes()
        if template.suffix.lower() in (".dotx", ".dotm"):
            data = _as_document(data)
        return docx.Document(io.BytesIO(data))
    except (zipfile.BadZipFile, KeyError, ValueError) as e:
        raise DocxWriteError("{name} isn't a DOCX template JIG can use", name=template.name) from e


def _as_document(data: bytes) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as source, zipfile.ZipFile(out, "w") as made:
        for info in source.infolist():
            content = source.read(info)
            if info.filename == "[Content_Types].xml":
                content = _TEMPLATE.sub(b"wordprocessingml.document.main+xml", content)
            made.writestr(info, content)
    return out.getvalue()


def _width(document: Any) -> int:
    """The width between the margins of the last section, or Letter's with an inch each side,
    Word's default, for a template whose page has no size or margins (or no section)."""
    if len(document.sections):
        s = document.sections[-1]
        if None not in (s.page_width, s.left_margin, s.right_margin):
            return int(s.page_width - s.left_margin - s.right_margin)
    return int(Inches(6.5))


class _Aside:
    """Where blocks are written before they're moved into the body: python-docx looks through
    every element of the body for each one it adds, so a long document took time by the square
    of its length (40,000 paragraphs, 14 s)."""

    def __init__(self, document: Any, width: int):
        self.element: Any = OxmlElement("w:body")
        self.body = _Body(self.element, document)
        self.width = Emu(width)

    def add_paragraph(self) -> Any:
        return self.body.add_paragraph()

    def add_table(self, rows: int, cols: int) -> Any:
        return self.body.add_table(rows, cols, self.width)


class _Writer:
    def __init__(self, document: Any, find: Find):
        self.document = document
        self.find = find
        self.styles: dict[str, str | None] = {}
        self.width = _width(document)

    def style(self, name: str) -> str | None:
        """A style's id, or None when the document hasn't it. Ids are set on the XML, as
        python-docx looks up the default style for each style set through it."""
        if name not in self.styles:
            try:
                self.styles[name] = self.document.styles[name].style_id
            except KeyError:
                self.styles[name] = None
        return self.styles[name]

    def code_style(self) -> str | None:
        if self.style("Code") is None:
            made = self.document.styles.add_style("Code", WD_STYLE_TYPE.PARAGRAPH)
            made.base_style = self.document.styles.default(WD_STYLE_TYPE.PARAGRAPH)
            made.font.name = _MONO
            made.font.size = Pt(10)
            made.paragraph_format.space_after = Pt(0)
            self.styles["Code"] = made.style_id
        return self.styles["Code"]

    # ── Blocks ──────────────────────────────────────────────────────────

    def blocks(self, blocks: list[Block], into: Any, quoted: bool) -> None:
        for block in blocks:
            self.block(block, into, quoted)

    def block(self, block: Block, into: Any, quoted: bool) -> None:
        if isinstance(block, Heading):
            level = max(1, min(block.level, 6))
            style = self.style(f"Heading {level}")
            spans = block.spans if style else [_bold(s) for s in block.spans]
            self.fill(_paragraph(into, style), spans)
        elif isinstance(block, Para):
            style = self.style("Quote") if quoted else None
            self.fill(_paragraph(into, style), block.spans)
        elif isinstance(block, Quote):
            self.blocks(block.blocks, into, True)
        elif isinstance(block, Code):
            paragraph = _paragraph(into, self.code_style())
            lines = block.text.strip("\n").split("\n")
            for i, line in enumerate(lines):
                run = paragraph.add_run(line)
                if i < len(lines) - 1:
                    run.add_break()
        elif isinstance(block, Rule):
            _rule(_paragraph(into, None))
        elif isinstance(block, List):
            self.list(block, into, quoted, _Numbering(self.document, block).id, 0)
        else:
            self.table(block, into)

    def list(self, block: List, into: Any, quoted: bool, number: int, level: int) -> None:
        for item in block.items:
            first = True
            for inner in item:
                if isinstance(inner, List):
                    self.list(inner, into, quoted, number, min(level + 1, 8))
                elif isinstance(inner, Para):
                    paragraph = _paragraph(into, self.style("List Paragraph"))
                    if first:
                        _numbered(paragraph, number, level)
                    else:
                        paragraph.paragraph_format.left_indent = Emu(_INDENT * (level + 1) * 635)
                    self.fill(paragraph, inner.spans)
                else:
                    self.block(inner, into, quoted)
                first = False

    def table(self, block: Table, into: Any) -> None:
        rows = [row for row in block.rows if row]
        if not rows:
            return
        width = max(len(row) for row in rows)
        table = into.add_table(rows=len(rows), cols=width)
        if style := self.style("Table Grid"):
            table._tbl.tblStyle_val = style
        for r, (row, line) in enumerate(zip(rows, table.rows, strict=True)):
            for spans, cell in zip(row, line.cells[: len(row)], strict=True):
                self.fill(cell.paragraphs[0], [_bold(s) for s in spans] if r == 0 else spans)
        table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))

    # ── Text ────────────────────────────────────────────────────────────

    def fill(self, paragraph: Any, spans: list[Span]) -> None:
        for span in runs(spans):
            if span.raw == BREAK:
                paragraph.add_run().add_break()
            elif span.image:
                self.picture(paragraph, span)
            elif span.link:
                self.link(paragraph, span)
            else:
                _marked(paragraph.add_run(span.text), span)

    def link(self, paragraph: Any, span: Span) -> None:
        made = OxmlElement("w:hyperlink")
        if span.link.startswith("#"):
            made.set(qn("w:anchor"), span.link[1:])
        else:
            rid = paragraph.part.relate_to(span.link, RELATIONSHIP_TYPE.HYPERLINK, True)
            made.set(qn("r:id"), rid)
        run = _marked(paragraph.add_run(span.text), span)
        if style := self.style("Hyperlink"):
            run._r.style = style
        else:
            run.font.underline = True
            run.font.color.rgb = RGBColor(0x05, 0x63, 0xC1)
        made.append(run._r)
        paragraph._p.append(made)

    def picture(self, paragraph: Any, span: Span) -> None:
        found = fitted(self.find(span.image))
        if found is None:
            if span.text:
                paragraph.add_run(span.text)
            return
        natural = int(found.width / found.dpi * 914400)
        run = paragraph.add_run()
        run.add_picture(io.BytesIO(found.data), width=Emu(min(natural, self.width)))
        if span.text:
            for described in run._r.iter(qn("wp:docPr")):
                described.set("descr", span.text)


class _Numbering:
    """A list's numbering: a definition whose levels are bulleted or numbered as the list's
    are, each level's first list deciding, and an instance of it."""

    def __init__(self, document: Any, block: List):
        numbering = document.part.numbering_part.element
        kinds: dict[int, List] = {}
        stack = [(block, 0)]
        while stack:
            found, level = stack.pop()
            kinds.setdefault(min(level, 8), found)
            stack += [(b, level + 1) for item in found.items for b in item if isinstance(b, List)]
        abstract = 1 + max(_ids(numbering, "w:abstractNum", "w:abstractNumId"), default=-1)
        self.id = 1 + max(_ids(numbering, "w:num", "w:numId"), default=0)
        levels = "".join(_level(level, kinds.get(level)) for level in range(9))
        definition = parse_xml(
            f'<w:abstractNum {nsdecls("w")} w:abstractNumId="{abstract}">'
            f'<w:multiLevelType w:val="hybridMultilevel"/>{levels}</w:abstractNum>'
        )
        nums = _all(numbering, "w:num")
        if nums:
            nums[0].addprevious(definition)
        else:
            numbering.append(definition)
        numbering.append(
            parse_xml(
                f'<w:num {nsdecls("w")} w:numId="{self.id}">'
                f'<w:abstractNumId w:val="{abstract}"/></w:num>'
            )
        )


def _all(element: Any, tag: str) -> list[Any]:
    return element.findall(qn(tag))


def _ids(element: Any, tag: str, attribute: str) -> list[int]:
    return [
        int(found) for e in _all(element, tag) if (found := e.get(qn(attribute)) or "").isdigit()
    ]


def _level(level: int, block: List | None) -> str:
    indent = f'<w:pPr><w:ind w:left="{_INDENT * (level + 1)}" w:hanging="360"/></w:pPr>'
    if block is not None and block.ordered:
        return (
            f'<w:lvl w:ilvl="{level}"><w:start w:val="{max(0, block.start)}"/>'
            f'<w:numFmt w:val="decimal"/><w:lvlText w:val="%{level + 1}."/>'
            f'<w:lvlJc w:val="left"/>{indent}</w:lvl>'
        )
    return (
        f'<w:lvl w:ilvl="{level}"><w:start w:val="1"/><w:numFmt w:val="bullet"/>'
        f'<w:lvlText w:val="{_BULLETS[level % 3]}"/><w:lvlJc w:val="left"/>{indent}</w:lvl>'
    )


def _numbered(paragraph: Any, number: int, level: int) -> None:
    numbered = paragraph._p.get_or_add_pPr().get_or_add_numPr()
    numbered.get_or_add_ilvl().val = level
    numbered.get_or_add_numId().val = number


def _rule(paragraph: Any) -> None:
    paragraph._p.get_or_add_pPr().append(
        parse_xml(
            f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="1"/></w:pBdr>'
        )
    )


def _bold(span: Span) -> Span:
    return Span(
        span.text, True, span.italic, span.strike, span.code, span.link, span.raw, span.image
    )


def _paragraph(into: Any, style: str | None) -> Any:
    made = into.add_paragraph()
    if style:
        made._p.style = style
    return made


def _marked(run: Any, span: Span) -> Any:
    if span.bold:
        run.bold = True
    if span.italic:
        run.italic = True
    if span.strike:
        run.font.strike = True
    if span.code:
        run.font.name = _MONO
    return run
