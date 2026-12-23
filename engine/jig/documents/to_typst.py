"""A PDF made from Markdown's blocks (docs/nodes/documents/pdfs.md#making-pdfs), through Typst: the
blocks written as Typst's markup (`typst_source`), which the `typst` wheel's compiler lays out,
in the theme's fonts (Tahoma, Courier New for code and Garamond for quotes, else the nearest the
computer has, else Typst's own), with the page's size, margins, header and numbers set first.
Pictures are files beside the source, `picture-1.png`, and so are charts drawn as SVG by the
renderer (`charts`, by their fence's text: docs/graph/charts.md#in-a-pdf), `chart-1.svg`, a
chart not drawn written as its code. Typst written by hand is compiled by
`compile_pdf` with the folder it's in as its root, which it can't read outside."""

from __future__ import annotations

import json
import re
import tempfile
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import typst

from .. import version
from ..messages import Said
from .markdown import BREAK, Block, Code, Heading, List, Para, Quote, Rule, Span, Table
from .writing import Find, fitted, runs

# The theme's fonts (src/lib/styles/tokens/typography.css), each followed by those nearest it
# that computers have, and last by one Typst has in it, so there's always one.
BODY = ("Tahoma", "Verdana", "DejaVu Sans", "Noto Sans", "Liberation Sans", "Libertinus Serif")
MONO = ("Courier New", "Liberation Mono", "DejaVu Sans Mono")
QUOTE = ("Garamond", "EB Garamond", "Libertinus Serif")
PAPERS = {"a4": "a4", "letter": "us-letter", "legal": "us-legal", "a5": "a5", "a3": "a3"}
# Each paper's width in millimetres, for a chart drawn as wide as the text.
WIDTHS = {"a4": 210, "letter": 215.9, "legal": 215.9, "a5": 148, "a3": 297}
# A chart's height, as a share of its width.
CHART_HEIGHT = 0.5
# The narrowest a chart is drawn, in CSS pixels.
CHART_LEAST = 240
NUMBERS = {"none": "", "number": "1", "of": "1 of 1"}
_KEPT = ("png", "jpg", "jpeg", "gif", "svg", "webp")
# Text Typst's markup reads as more than text, escaped: marks, code, labels and references
# anywhere; a comment (`//`, `/*`), a dash or soft hyphen (`--`, `-?`); and at a line's start, a
# list, heading or term.
_MARKUP = re.compile(r"[\\*_`#$<>@\[\]~]|/(?=[/*])|-(?=[-?])")
_LINE_START = re.compile(r"^(\d+(?=\.)|[-+=/])")
# After a call written into markup, what would carry it on (`#strong[a].b`, `#emph[a](b)`).
_CARRIES = re.compile(r"^[.(\[]")
_WHERE = re.compile(r"\.typ:(\d+):\d+")
_fonts: typst.Fonts | None = None
_fonts_lock = threading.Lock()


class TypstWriteError(Said, ValueError):
    pass


@dataclass
class Page:
    paper: str = "a4"  # a key of PAPERS
    margin: float = 25  # millimetres
    header: str = ""
    numbers: str = "number"  # a key of NUMBERS
    font: str = ""  # empty: the theme's


def is_chart(block: Block) -> bool:
    """Whether a block is a `chart` fence, as Markdown draws one."""
    return isinstance(block, Code) and block.language.lower() == "chart"


def charts_in(blocks: list[Block]) -> list[str]:
    """The text of each chart fence at the top level (one in a list or a quote is code), once."""
    return list(dict.fromkeys(b.text for b in blocks if isinstance(b, Code) and is_chart(b)))


def chart_size(page: Page) -> tuple[float, float]:
    """A chart's size in CSS pixels: as wide as the page's text, so its type is the theme's size,
    and half as high."""
    paper = WIDTHS.get(page.paper, WIDTHS["a4"])
    width = max(CHART_LEAST, (paper - 2 * max(0.0, page.margin)) * 96 / 25.4)
    return round(width), round(width * CHART_HEIGHT)


def fonts() -> typst.Fonts:
    """The computer's fonts, Typst's own and JIG's, found once: finding them takes a moment."""
    global _fonts
    with _fonts_lock:
        if _fonts is None:
            _fonts = typst.Fonts(font_paths=[str(f) for f in jigs_fonts()])
        return _fonts


def jigs_fonts() -> list[Path]:
    """The fonts JIG ships for the editor (`static/fonts/`), which a screenplay's PDF is set in
    as Reading is: Courier Prime. They're in the built editor, else the repository's."""
    places = (version.editor() / "fonts", version.REPO / "static" / "fonts")
    return [f for f in (p / "courier-prime" for p in places) if f.is_dir()][:1]


def write_pdf(
    blocks: list[Block],
    title: str,
    find: Find,
    page: Page,
    charts: Mapping[str, bytes] | None = None,
) -> bytes:
    """The PDF's bytes."""
    source, pictures = typst_source(blocks, title, find, page, charts=charts)
    with tempfile.TemporaryDirectory(prefix="jig-typst-") as folder:
        root = Path(folder)
        for name, data in pictures.items():
            (root / name).write_bytes(data)
        return compile_pdf(source.encode("utf-8"), root)


def compile_pdf(source: bytes, root: Path, packages: Path | None = None) -> bytes:
    """Typst compiled to a PDF, reading files only in `root`, and packages (`@preview/…`)
    downloaded into `packages`. A font it hasn't is left for the next in its list, unsaid."""
    try:
        made, _ = typst.compile_with_warnings(
            source,
            root=str(root),  # pyright: ignore[reportArgumentType] (its stub ties it to source's type)
            font_paths=fonts(),
            format="pdf",
            package_cache_path=str(packages) if packages else None,
        )
    except typst.TypstError as e:
        raise TypstWriteError("Typst couldn't make the PDF: {error}", error=_said(e)) from e
    return bytes(made)


def _said(error: typst.TypstError) -> str:
    """Typst's error as one line: its message, the line it's on and its hints (not those about
    Typst's command line)."""
    where = _WHERE.search(error.diagnostic or "")
    hints = "; ".join(h.strip() for h in error.hints or [] if "--" not in h)
    line = f"at line {where[1]}" if where else ""
    return " ".join(p for p in (error.message.strip(), line, hints and f"({hints})") if p)


def typst_source(
    blocks: list[Block],
    title: str,
    find: Find,
    page: Page,
    folder: str = "",
    charts: Mapping[str, bytes] | None = None,
) -> tuple[str, dict[str, bytes]]:
    """The Typst source and its pictures by name, each to be put in `folder` beside it; a chart
    fence at the top level drawn in `charts` is its SVG."""
    writer = _Writer(find, folder)
    charts = charts or {}
    drawn = (
        writer.chart(charts[b.text], b.text)
        if isinstance(b, Code) and is_chart(b) and charts.get(b.text)
        else writer.block(b)
        for b in blocks
    )
    body = "\n\n".join(t for t in drawn if t)
    return _preamble(title, page) + body + "\n", writer.pictures


def _preamble(title: str, page: Page) -> str:
    body = (page.font.strip(), *BODY) if page.font.strip() else BODY
    paper = PAPERS.get(page.paper, "a4")
    numbering = NUMBERS.get(page.numbers, "1")
    header = ""
    if page.header.strip():
        header = f", header: align(center, text(size: 0.85em)[{_text(page.header.strip())}])"
    lines = [
        f"#set document(title: {typst_string(title)})" if title else "",
        f'#set page(paper: "{paper}", margin: {max(0.0, page.margin):g}mm{header}'
        + (f', numbering: "{numbering}", number-align: center)' if numbering else ")"),
        f'#set text(font: {_fonts_of(body)}, size: 11pt, lang: "en")',
        "#set par(spacing: 1em, leading: 0.6em)",
        f"#show raw: set text(font: {_fonts_of(MONO)})",
        "#show raw.where(block: false): set text(size: 1.15em)",
        "#show raw.where(block: true): block.with(fill: luma(96%), inset: 0.75em, width: 100%)",
        "#show heading: set block(above: 1.4em, below: 0.8em)",
        f"#show quote.where(block: true): set text(font: {_fonts_of(QUOTE)})",
        "#show link: underline",
        "#set table(inset: 0.5em, stroke: 0.5pt + luma(60%))",
        "#show table.cell.where(y: 0): strong",
    ]
    return "\n".join(line for line in lines if line) + "\n\n"


def _fonts_of(names: tuple[str, ...]) -> str:
    return "(" + ", ".join(typst_string(n) for n in names) + ")"


def typst_string(text: str) -> str:
    """Text as a Typst string."""
    out = []
    for char in text:
        if char in '\\"':
            out.append("\\" + char)
        elif char == "\n":
            out.append("\\n")
        elif char == "\t":
            out.append("\\t")
        elif ord(char) < 32:
            out.append(f"\\u{{{ord(char):x}}}")
        else:
            out.append(char)
    return '"' + "".join(out) + '"'


def _text(text: str) -> str:
    """Text as Typst's markup, nothing in it read as more."""
    return _MARKUP.sub(lambda m: "\\" + m[0], text)


class _Writer:
    def __init__(self, find: Find, folder: str):
        self.find = find
        self.folder = folder
        self.pictures: dict[str, bytes] = {}
        self.named: dict[str, str] = {}  # a picture's address → its name

    def block(self, block: Block) -> str:
        if isinstance(block, Heading):
            level = max(1, min(block.level, 6))
            return "=" * level + " " + self.inline(block.spans)
        if isinstance(block, Para):
            return self.inline(block.spans)
        if isinstance(block, Quote):
            inner = "\n\n".join(t for t in (self.block(b) for b in block.blocks) if t)
            return f"#quote(block: true)[\n{inner}\n]"
        if isinstance(block, Code):
            language = re.sub(r"[^\w+-]", "", block.language)
            named = f"lang: {typst_string(language)}, " if language else ""
            return f"#raw(block: true, {named}{typst_string(block.text.strip(chr(10)))})"
        if isinstance(block, Rule):
            return "#line(length: 100%, stroke: 0.5pt + luma(60%))"
        if isinstance(block, List):
            return self.list(block)
        return self.table(block)

    def chart(self, svg: bytes, text: str) -> str:
        """A chart drawn as SVG, as wide as the text, its title the picture's description."""
        name = self.named.get(text)
        if name is None:
            name = f"chart-{sum(n.startswith('chart-') for n in self.pictures) + 1}.svg"
            self.pictures[name] = svg
            self.named[text] = name
        path = f"{self.folder}/{name}" if self.folder else name
        alt = _chart_title(text)
        said = f", alt: {typst_string(alt)}" if alt else ""
        return f"#align(center, image({typst_string(path)}, width: 100%{said}))"

    def list(self, block: List) -> str:
        """A list as Typst's markup: `-` or the item's number, what's in it indented under it."""
        loose = any(len(item) > 1 and not isinstance(item[1], List) for item in block.items)
        items = []
        for i, item in enumerate(block.items):
            marker = f"{block.start + i}." if block.ordered else "-"
            inner = self.item(item) or " "
            pad = " " * (len(marker) + 1)
            first, *rest = inner.split("\n")
            items.append(f"{marker} " + "\n".join([first, *(pad + x if x else x for x in rest)]))
        return ("\n\n" if loose else "\n").join(items)

    def item(self, blocks: list[Block]) -> str:
        """What's in a list's item, a list under its paragraph without a blank line between."""
        out = ""
        for i, block in enumerate(blocks):
            text = self.block(block)
            if text:
                tight = isinstance(block, List) and i and isinstance(blocks[i - 1], Para)
                out += ("\n" if tight else "\n\n") + text if out else text
        return out

    def table(self, block: Table) -> str:
        rows = [row for row in block.rows if row]
        if not rows:
            return ""
        width = max(len(row) for row in rows)

        def line(row: list[list[Span]]) -> str:
            cells = (self.inline(row[c]) if c < len(row) else "" for c in range(width))
            return ", ".join(f"[{cell}]" for cell in cells)

        body = "".join(f"  {line(row)},\n" for row in rows[1:])
        return f"#table(\n  columns: {width},\n  table.header({line(rows[0])}),\n{body})"

    def inline(self, spans: list[Span]) -> str:
        out: list[str] = []
        link, linked = "", []  # the link open and what's in it so far
        for span in [*runs(spans), Span(raw="end")]:
            wanted = span.link.strip() if not span.raw else ""
            if wanted != link:
                if link:
                    out.append(f"#link({typst_string(link)})[{_joined(linked)}]")
                link, linked = wanted, []
            if piece := self.piece(span):
                (linked if link else out).append(piece)
        text = _joined(out)
        return _LINE_START.sub(lambda m: m[0] + "\\" if m[0][0].isdigit() else "\\" + m[0], text)

    def piece(self, span: Span) -> str:
        if span.raw:
            return "#linebreak()" if span.raw == BREAK else ""
        if span.image:
            return self.picture(span)
        text = f"#raw({typst_string(span.text)})" if span.code else _text(span.text)
        for mark, call in (("strike", "strike"), ("italic", "emph"), ("bold", "strong")):
            if getattr(span, mark):
                text = f"#{call}[{text}]"
        return text

    def picture(self, span: Span) -> str:
        found = self.find(span.image)
        if found is None:
            return _text(span.text)
        name = self.named.get(span.image)
        if name is None:
            data, given = found
            ext = given.rsplit(".", 1)[-1].lower() if "." in given else ""
            if ext not in _KEPT:
                made = fitted(found)
                if made is None:
                    return _text(span.text)
                data, ext = made.data, made.ext
            name = f"picture-{len(self.pictures) + 1}.{ext}"
            self.pictures[name] = data
            self.named[span.image] = name
        path = f"{self.folder}/{name}" if self.folder else name
        alt = f", alt: {typst_string(span.text)}" if span.text else ""
        return f"#box(image({typst_string(path)}{alt}))"


def _chart_title(text: str) -> str:
    """A chart's title, its first title's text, else nothing."""
    try:
        option = json.loads(text)
    except ValueError:
        return ""
    title = option.get("title") if isinstance(option, dict) else None
    title = title[0] if isinstance(title, list) and title else title
    found = title.get("text") if isinstance(title, dict) else None
    return found.strip() if isinstance(found, str) else ""


def _joined(pieces: list[str]) -> str:
    """Markup's pieces one after another, a `;` after a call that the next would carry on
    (`#strong[a];.b`, not `#strong[a].b`)."""
    out: list[str] = []
    for piece in pieces:
        if out and out[-1].startswith("#") and _CARRIES.match(piece):
            out.append(";")
        out.append(piece)
    return "".join(out)
