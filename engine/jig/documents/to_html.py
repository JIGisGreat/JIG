"""An HTML page written from Markdown's blocks
(docs/nodes/documents/word-documents.md#writing-documents): one file that stands alone, its pictures
in it as `data:` addresses and a little style of its own, which a template's `<style>` replaces. A
picture on the web keeps its address; a link that isn't to the web, mail or the page itself is left
out, as a page's script could be in it."""

from __future__ import annotations

import base64
import re
from html import escape
from pathlib import Path

from lxml import html as lhtml  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from ..messages import Said
from .markdown import BREAK, Block, Code, Heading, List, Para, Quote, Rule, Span, Table
from .writing import Find, fitted, runs

_SAFE = re.compile(r"^(?:https?:|mailto:|#|(?![a-z][a-z0-9+.-]*:))", re.I)
_WEB = re.compile(r"^https?://", re.I)
_TYPES = {
    "png": "png",
    "jpg": "jpeg",
    "jpeg": "jpeg",
    "gif": "gif",
    "webp": "webp",
    "svg": "svg+xml",
}
# JIG's plain style for a page, in a file of its own as CSS is.
_STYLE = (Path(__file__).parent / "page.css").read_text(encoding="utf-8")


class HtmlWriteError(Said, ValueError):
    pass


def write_html(blocks: list[Block], title: str, find: Find, template: Path | None) -> bytes:
    """The page's bytes, UTF-8, with `template`'s `<style>`s and `<link>`s to style sheets in
    place of JIG's own when there is one."""
    style = f"<style>{_STYLE}</style>"
    if template:
        style = _template_style(template)
    body = "\n".join(_Writer(find).block(b, False) for b in blocks)
    page = (
        '<!DOCTYPE html>\n<html>\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{escape(title)}</title>\n{style}\n</head>\n<body>\n{body}\n</body>\n</html>\n"
    )
    return page.encode("utf-8")


def _template_style(template: Path) -> str:
    try:
        root = lhtml.document_fromstring(template.read_bytes())
    except (ValueError, OSError) as e:
        raise HtmlWriteError("{name} isn't an HTML template JIG can use", name=template.name) from e
    kept = root.xpath("//style | //link[@rel='stylesheet']")
    return "\n".join(str(lhtml.tostring(e, encoding="unicode")).strip() for e in kept)


class _Writer:
    def __init__(self, find: Find):
        self.find = find

    def block(self, block: Block, quoted: bool) -> str:
        if isinstance(block, Heading):
            level = max(1, min(block.level, 6))
            return f"<h{level}>{self.inline(block.spans)}</h{level}>"
        if isinstance(block, Para):
            return f"<p>{self.inline(block.spans)}</p>"
        if isinstance(block, Quote):
            inner = "\n".join(self.block(b, True) for b in block.blocks)
            return f"<blockquote>\n{inner}\n</blockquote>"
        if isinstance(block, Code):
            language = re.sub(r"[^\w+-]", "", block.language)
            named = f' class="language-{language}"' if language else ""
            return f"<pre><code{named}>{escape(block.text.strip(chr(10)))}</code></pre>"
        if isinstance(block, Rule):
            return "<hr>"
        if isinstance(block, List):
            return self.list(block, quoted)
        return self.table(block)

    def list(self, block: List, quoted: bool) -> str:
        tag = "ol" if block.ordered else "ul"
        start = f' start="{block.start}"' if block.ordered and block.start != 1 else ""
        items = []
        for item in block.items:
            # An item of a paragraph and lists is tight, as GitHub draws it.
            if item and isinstance(item[0], Para) and all(isinstance(b, List) for b in item[1:]):
                rest = "".join("\n" + self.list(b, quoted) for b in item[1:] if isinstance(b, List))
                items.append(f"<li>{self.inline(item[0].spans)}{rest}</li>")
            else:
                inner = "\n".join(self.block(b, quoted) for b in item)
                items.append(f"<li>\n{inner}\n</li>")
        return f"<{tag}{start}>\n" + "\n".join(items) + f"\n</{tag}>"

    def table(self, block: Table) -> str:
        rows = [row for row in block.rows if row]
        if not rows:
            return ""
        width = max(len(row) for row in rows)

        def line(row: list[list[Span]], cell: str) -> str:
            cells = [self.inline(row[c]) if c < len(row) else "" for c in range(width)]
            return "<tr>" + "".join(f"<{cell}>{c}</{cell}>" for c in cells) + "</tr>"

        body = "\n".join(line(row, "td") for row in rows[1:])
        return (
            f"<table>\n<thead>\n{line(rows[0], 'th')}\n</thead>\n"
            + (f"<tbody>\n{body}\n</tbody>\n" if body else "")
            + "</table>"
        )

    def inline(self, spans: list[Span]) -> str:
        out: list[str] = []
        link, linked = "", []  # the link open and what's in it so far
        for span in [*runs(spans), Span(raw="end")]:
            wanted = span.link.strip() if not span.raw and _SAFE.match(span.link.strip()) else ""
            if wanted != link:
                if link:
                    out.append(f'<a href="{escape(link)}">{"".join(linked)}</a>')
                link, linked = wanted, []
            (linked if link else out).append(self.piece(span))
        return "".join(out)

    def piece(self, span: Span) -> str:
        if span.raw:
            return "<br>" if span.raw == BREAK else ""
        if span.image:
            return self.picture(span)
        text = escape(span.text)
        if span.code:
            text = f"<code>{text}</code>"
        if span.strike:
            text = f"<del>{text}</del>"
        if span.italic:
            text = f"<em>{text}</em>"
        if span.bold:
            text = f"<strong>{text}</strong>"
        return text

    def picture(self, span: Span) -> str:
        alt = escape(span.text)
        found = self.find(span.image)
        if found is None:
            if _WEB.match(span.image):
                return f'<img src="{escape(span.image)}" alt="{alt}">'
            return alt
        data, name = found
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext not in _TYPES:
            made = fitted(found)
            if made is None:
                return alt
            data, ext = made.data, made.ext
        encoded = base64.b64encode(data).decode("ascii")
        return f'<img src="data:image/{_TYPES[ext]};base64,{encoded}" alt="{alt}">'
