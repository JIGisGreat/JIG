"""HTML read as Markdown's blocks (docs/nodes/documents/word-documents.md#reading-documents): a web
page saved as a file, and each chapter of an EPUB (`documents`). Headings, paragraphs, lists,
quotes, code, tables, rules, links and pictures are kept; scripts, styles and forms' controls are
left out. A picture is found by the reader's `picture`, which gives its span or None to keep its
address."""

from __future__ import annotations

import re
from collections.abc import Callable

import lxml.html
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from .markdown import (
    BREAK,
    Block,
    Code,
    Heading,
    List,
    Para,
    Quote,
    Rule,
    Span,
    Table,
    picture,
)

FindPicture = Callable[[str, str], Span | None]

_SKIP = {
    "head", "script", "style", "template", "noscript", "svg", "math", "iframe", "object",
    "button", "input", "select", "textarea", "canvas", "audio", "video", "map",
}  # fmt: skip
_BLOCKS = {
    "address", "article", "aside", "body", "center", "details", "dialog", "div", "dl", "dd",
    "dt", "fieldset", "figcaption", "figure", "footer", "form", "header", "hgroup", "html",
    "li", "main", "nav", "section", "summary", "tbody", "thead", "tfoot", "tr", "td", "th",
    "caption", "legend", "menu", "p", "pre", "blockquote", "ul", "ol", "table", "hr",
    "h1", "h2", "h3", "h4", "h5", "h6",
}  # fmt: skip
_MARKS = {
    "b": "bold", "strong": "bold", "i": "italic", "em": "italic", "cite": "italic",
    "var": "italic", "dfn": "italic", "s": "strike", "del": "strike", "strike": "strike",
    "code": "code", "kbd": "code", "samp": "code", "tt": "code",
}  # fmt: skip
# A code block's language as highlighters mark it: language-py, or Pandoc's sourceCode py.
_LANGUAGE = re.compile(r"(?:language|lang)-([\w+#-]+)|sourceCode (\w+)")


def read_html(data: str | bytes, find: FindPicture | None = None) -> tuple[str, list[Block]]:
    """An HTML document's title (its <title>, else empty) and its body's blocks."""
    if not data.strip():
        return "", []
    try:
        root = lxml.html.document_fromstring(data)
    except (etree.ParserError, ValueError):
        return "", []
    title = " ".join((root.findtext(".//title") or "").split())
    return title, _Reader(find).blocks(root)


def _tag(el: etree._Element) -> str:
    tag = el.tag
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


class _Reader:
    def __init__(self, find: FindPicture | None):
        self.find = find

    def blocks(self, el: etree._Element) -> list[Block]:
        out: list[Block] = []
        spans: list[Span] = []

        def flush() -> None:
            if any(s.raw or s.text.strip() for s in spans):
                out.append(Para(spans[:]))
            spans.clear()

        if el.text:
            spans.append(Span(el.text))
        for child in el:
            tag = _tag(child)
            if tag in _SKIP or not tag:
                pass
            elif tag in _BLOCKS:
                flush()
                out.extend(self.block(child, tag))
            else:
                spans.extend(self.spans(child, Span()))
            if child.tail:
                spans.append(Span(child.tail))
        flush()
        return out

    def block(self, el: etree._Element, tag: str) -> list[Block]:
        if tag[0] == "h" and tag[1:].isdigit():
            return [Heading(int(tag[1]), self.spans(el, Span()))]
        if tag == "p":
            return self.blocks(el)
        if tag in ("ul", "ol", "menu"):
            items = [self.blocks(li) for li in el if _tag(li) == "li"]
            start = el.get("start", "1")
            return [List(tag == "ol", items, int(start) if start.isdigit() else 1)]
        if tag == "blockquote":
            return [Quote(self.blocks(el))]
        if tag == "pre":
            names = " ".join(e.get("class", "") for e in (el, *el.iter("code")))
            language = _LANGUAGE.search(names)
            return [Code(el.text_content(), (language[1] or language[2]) if language else "")]
        if tag == "table":
            return [Table([[self.cell(c) for c in row] for row in self.rows(el)])]
        if tag == "hr":
            return [Rule()]
        if tag == "dt":
            return [Para([Span(el.text_content(), bold=True)])]
        return self.blocks(el)

    def rows(self, table: etree._Element) -> list[list[etree._Element]]:
        """A table's rows, its head's, body's and foot's, each a list of its cells, a cell
        spanning columns followed by empty ones."""
        rows = []
        for part in table:
            tag = _tag(part)
            group = list(part) if tag in ("thead", "tbody", "tfoot") else [part]
            for row in (r for r in group if _tag(r) == "tr"):
                cells: list[etree._Element] = []
                for cell in (c for c in row if _tag(c) in ("td", "th")):
                    span = cell.get("colspan", "1")
                    more = min(int(span), 100) - 1 if span.isdigit() and int(span) > 0 else 0
                    cells.extend([cell, *(etree.Element("td") for _ in range(more))])
                rows.append(cells)
        return rows

    def cell(self, cell: etree._Element) -> list[Span]:
        spans = self.spans(cell, Span())
        while spans and spans[-1].raw == BREAK:
            spans.pop()
        return spans

    def spans(self, el: etree._Element, marks: Span) -> list[Span]:
        """An element's text as spans with the marks it and those around it give."""
        tag = _tag(el)
        if tag in _SKIP or not tag:
            return []
        if tag == "br":
            return [Span(raw=BREAK)]
        if tag == "img":
            src, alt = el.get("src", "").strip(), el.get("alt", "")
            found = self.find(src, alt) if self.find and src else None
            return [found or (picture(src, alt) if src else Span(alt))]
        mark = _MARKS.get(tag)
        if mark or tag == "a":
            marks = Span(**{**vars(marks), "text": ""})
            if mark:
                setattr(marks, mark, True)
            if tag == "a" and (href := (el.get("href") or "").strip()):
                marks.link = href
        out: list[Span] = []
        if el.text:
            out.append(Span(**{**vars(marks), "text": el.text}))
        for child in el:
            out.extend(self.spans(child, marks))
            if child.tail:
                out.append(Span(**{**vars(marks), "text": child.tail}))
        if tag in _BLOCKS and out:
            out.append(Span(raw=BREAK))
        return out
