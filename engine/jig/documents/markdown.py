"""Markdown written from a document read (docs/nodes/documents/word-documents.md#reading-documents):
each reader (`from_html`, `from_docx`, `from_odt`, `from_rtf`) gives blocks of spans, and `render`
writes them as GitHub's Markdown, which JIG's `Markdown` draws. Lists come flat from word
processors, an item and its depth a paragraph, and `nest` makes them lists within lists. Pictures
are named in order (`picture-1.png`) and their bytes kept by `Pictures`, for Read Document's
Pictures output."""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass, field, replace

MARKS = ("link", "strike", "bold", "italic")  # outermost first
_OPEN = {"strike": "~~", "bold": "**", "italic": "*"}
_ESCAPE = re.compile(r"([\\`*\[\]<]|(?<!\w)_|_(?!\w))")
_BLOCK_START = re.compile(r"^(#{1,6}\s|>|[-+*]\s|\d{1,9}[.)]\s|={3,}\s*$|-{3,}\s*$)")
_SPACE = re.compile(r"\s+")
_EXTENSION = re.compile(r"\.[a-z0-9]{1,5}")  # a picture's, kept as its name has it
BREAK = "\n"  # a span's raw text that's a line break


@dataclass
class Span:
    """A piece of a paragraph's text with its marks, or `raw` Markdown (a picture, a line
    break) put in as it is. A picture parsed from Markdown, to write, is `image`, its address,
    its description the text."""

    text: str = ""
    bold: bool = False
    italic: bool = False
    strike: bool = False
    code: bool = False
    link: str = ""
    raw: str = ""
    image: str = ""


@dataclass
class Heading:
    level: int
    spans: list[Span]


@dataclass
class Para:
    spans: list[Span]


@dataclass
class Quote:
    blocks: list[Block]


@dataclass
class Code:
    text: str
    language: str = ""


@dataclass
class Table:
    rows: list[list[list[Span]]]


@dataclass
class Rule:
    pass


@dataclass
class List:
    ordered: bool
    items: list[list[Block]] = field(default_factory=list)
    start: int = 1


Block = Heading | Para | Quote | Code | Table | Rule | List


@dataclass
class Item:
    """A list item as a word processor has it: a paragraph at a depth, from 0."""

    depth: int
    ordered: bool
    blocks: list[Block]
    start: int = 1  # the number a list it begins starts at


@dataclass
class Picture:
    name: str
    data: bytes
    alt: str


class Pictures:
    """The pictures a document has, each named once in the order found, its bytes kept only
    when they're wanted."""

    def __init__(self, keep: bool = False):
        self.keep = keep
        self.found: list[Picture] = []
        self._names: dict[object, str] = {}

    def add(self, data: bytes, source: str, alt: str = "", key: object = None) -> Span:
        """A picture's span, `![alt](picture-1.png)`, its extension from `source`'s name."""
        key = key if key is not None else source
        name = self._names.get(key)
        if name is None:
            ext = posixpath.splitext(source.split("?")[0])[1].lower()
            ext = ".jpg" if ext == ".jpeg" else ext
            if not _EXTENSION.fullmatch(ext):  # none, or what isn't one (`.b\..\x`)
                ext = ".png"
            name = self._names[key] = f"picture-{len(self._names) + 1}{ext}"
            self.found.append(Picture(name, data if self.keep else b"", alt))
        return picture(name, alt)


def picture(address: str, alt: str = "") -> Span:
    alt = _SPACE.sub(" ", alt).strip().replace("[", "\\[").replace("]", "\\]")
    return Span(raw=f"![{alt}]({_address(address)})")


def text_of(spans: list[Span]) -> str:
    return "".join(s.text for s in spans)


def nest(entries: list[Block | Item]) -> list[Block]:
    """Blocks with each run of items made into lists, a deeper item's list inside the item
    before it."""
    out: list[Block] = []
    stack: list[tuple[int, List]] = []
    for entry in entries:
        if not isinstance(entry, Item):
            stack.clear()
            out.append(entry)
            continue
        while stack and stack[-1][0] > entry.depth:
            stack.pop()
        if stack and stack[-1][0] == entry.depth and stack[-1][1].ordered != entry.ordered:
            stack.pop()
        if not stack or stack[-1][0] < entry.depth:
            made = List(entry.ordered, start=entry.start)
            (stack[-1][1].items[-1] if stack else out).append(made)
            stack.append((entry.depth, made))
        stack[-1][1].items.append(list(entry.blocks))
    return out


def inline(spans: list[Span], br: str = "\\\n") -> str:
    """Spans as Markdown, runs of space as one, marks opened and closed around words rather than
    spaces, a link around its marks. `br` is what a line break becomes."""
    out: list[str] = []
    stack: list[tuple[str, str]] = []  # (mark, link address)
    pending = ""

    def close_to(depth: int) -> None:
        while len(stack) > depth:
            mark, address = stack.pop()
            out.append(f"]({_address(address)})" if mark == "link" else _OPEN[mark])

    for span in spans:
        if span.image:
            span = picture(span.image, span.text)
        if span.raw:
            if span.raw == BREAK:
                close_to(0)
                out.append(br)
                pending = ""
            else:
                out.append(pending + span.raw)
                pending = ""
            continue
        text = span.text if span.code else _SPACE.sub(" ", span.text)
        core = text.strip()
        if not core:
            pending = pending or (" " if text else "")
            continue
        lead, trail = text[: len(text) - len(text.lstrip())], text[len(text.rstrip()) :]
        wanted = [(m, span.link if m == "link" else "") for m in MARKS if getattr(span, m)]
        keep = 0
        while keep < len(stack) and stack[keep] in wanted:
            keep += 1
        close_to(keep)
        out.append(" " if (pending or lead) and out else "")
        for mark in wanted:
            if mark not in stack:
                stack.append(mark)
                out.append("[" if mark[0] == "link" else _OPEN[mark[0]])
        out.append(_code(core) if span.code else _ESCAPE.sub(r"\\\1", core))
        pending = " " if trail else ""
    close_to(0)
    return "".join(out).strip()


def _address(address: str) -> str:
    """A link's address as Markdown's: a line break in it encoded, a backslash, `<` or `>`
    escaped, and in `<…>` when it has a space or a bracket."""
    address = address.replace("\r", "%0D").replace("\n", "%0A")
    escaped = re.sub(r"([\\<>])", r"\\\1", address)
    return f"<{escaped}>" if re.search(r"[\s()<>]", address) else escaped


def _code(text: str) -> str:
    ticks = "`" * (max((len(t) for t in re.findall(r"`+", text)), default=0) + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{ticks}{pad}{text}{pad}{ticks}"


def render(blocks: list[Block]) -> str:
    """Blocks as a Markdown document, a blank line between blocks."""
    return "\n\n".join(md for b in blocks if (md := _block(b))).strip("\n") + "\n"


def _block(block: Block) -> str:
    if isinstance(block, Heading):
        # A heading is bold already, so its bold isn't marked.
        text = inline([replace(s, bold=False) for s in block.spans], " ")
        return f"{'#' * max(1, min(block.level, 6))} {text}" if text else ""
    if isinstance(block, Para):
        text = inline(block.spans)
        if number := re.match(r"\d{1,9}(?=[.)]\s)", text):
            return f"{number[0]}\\{text[number.end() :]}"
        return "\\" + text if _BLOCK_START.match(text) else text
    if isinstance(block, Quote):
        inner = render(block.blocks).rstrip("\n")
        return "\n".join(f"> {line}" if line else ">" for line in inner.split("\n"))
    if isinstance(block, Code):
        fence = "`" * max(3, *(len(t) + 1 for t in re.findall(r"`{3,}", block.text)), 3)
        return f"{fence}{block.language}\n{block.text.strip(chr(10))}\n{fence}"
    if isinstance(block, Rule):
        return "---"
    if isinstance(block, List):
        return _list(block)
    return _table(block)


def _list(block: List) -> str:
    lines: list[str] = []
    for i, item in enumerate(block.items):
        marker = f"{block.start + i}." if block.ordered else "-"
        parts = [(b, md) for b in item if (md := _block(b))]
        # A list straight after a paragraph keeps the item tight, as a word processor's are.
        body = "".join(
            ("" if i == 0 else "\n" if isinstance(b, List) else "\n\n") + md
            for i, (b, md) in enumerate(parts)
        )
        pad = " " * (len(marker) + 1)
        first, *rest = body.split("\n") if body else [""]
        lines.append(f"{marker} {first}".rstrip())
        lines.extend(f"{pad}{line}" if line else "" for line in rest)
    return "\n".join(lines)


def _table(block: Table) -> str:
    # A table's first row is bold already, as a heading is, so its bold isn't marked.
    rows = [
        [inline([replace(s, bold=False) for s in cell] if r == 0 else cell, "<br>") for cell in row]
        for r, row in enumerate(block.rows)
    ]
    rows = [[cell.replace("|", "\\|") for cell in row] for row in rows]
    rows = [row for row in rows if row]
    if not rows:
        return ""
    width = max(len(row) for row in rows)
    rows = [row + [""] * (width - len(row)) for row in rows]
    lines = [rows[0], ["---"] * width, *rows[1:]]
    return "\n".join("| " + " | ".join(row) + " |" for row in lines)
