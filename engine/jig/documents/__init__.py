"""Documents read as Markdown (docs/nodes/documents/word-documents.md#reading-documents), for Read
Document and Load File: DOCX (`from_docx`), ODT (`from_odt`), RTF (`from_rtf`), HTML (`from_html`)
and EPUB, its chapters in reading order as HTML, by EbookLib. A PDF's text and a Markdown, Fountain
or text file are read by the operation, which has them already. Pictures are named in the Markdown,
`picture-1.png`, and kept by `Pictures` when they're wanted.

And written from Markdown (#writing-documents), for Write Document and Convert Document: parsed
into the same blocks (`from_markdown`), then written as DOCX (`to_docx`), ODT (`to_odt`) or HTML
(`to_html`), each picture's address found by the operation's `Find`; and as a PDF through Typst
(`to_typst`, #making-pdfs)."""

from __future__ import annotations

import base64
import binascii
import posixpath
import re
import warnings
import zipfile
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import unquote

from ebooklib import ITEM_DOCUMENT, epub
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from ..messages import Said
from .from_docx import read_docx
from .from_html import read_html
from .from_markdown import parse_markdown
from .from_odt import read_odt
from .from_rtf import read_rtf
from .markdown import BREAK, Block, Heading, Para, Pictures, Span, render, text_of
from .to_docx import write_docx
from .to_html import write_html
from .to_odt import write_odt
from .to_typst import Page, charts_in, typst_source, write_pdf
from .writing import Find

# What each format is read by, by its extension.
FORMATS = {
    "docx": "docx",
    "odt": "odt",
    "rtf": "rtf",
    "html": "html",
    "htm": "html",
    "xhtml": "html",
    "epub": "epub",
    "pdf": "pdf",
    "md": "markdown",
    "markdown": "markdown",
    "fountain": "fountain",
    "txt": "text",
}
# What each format is written by, and the templates it takes, by their extensions.
WRITERS = {"docx": write_docx, "odt": write_odt, "html": write_html}
TEMPLATES = {"docx": ("docx", "dotx"), "odt": ("odt", "ott"), "html": ("html", "htm")}
# A picture bigger than this, in an HTML page's folder, isn't read.
_MOST = 100 * 1024 * 1024
_DATA = re.compile(r"^data:image/(\w+)(?:;[^,]*)?;base64,(.*)$", re.S | re.I)


class DocumentError(Said, ValueError):
    pass


def kind(path: Path) -> str:
    """The format a file is read as, by its extension, or empty if it isn't one."""
    return FORMATS.get(path.suffix.lower().lstrip("."), "")


def read(path: Path, pictures: Pictures) -> tuple[str, str]:
    """A DOCX, ODT, RTF, HTML or EPUB file's title and its text as Markdown. The title is its
    metadata's, else its first heading's."""
    found = kind(path)
    if found == "docx":
        title, blocks = read_docx(path, pictures)
    elif found == "odt":
        title, blocks = read_odt(path, pictures)
    elif found == "rtf":
        title, blocks = read_rtf(path.read_bytes(), pictures, path.name)
    elif found == "html":
        title, blocks = read_html(path.read_bytes(), _beside(path, pictures))
    elif found == "epub":
        title, blocks = _epub(path, pictures)
    else:
        raise DocumentError("{name} isn't a document JIG reads", name=path.name)
    return title or _first_heading(blocks), render(blocks) if blocks else ""


def write(
    text: str,
    format: str,
    find: Find,
    template: Path | None = None,
    title: str = "",
    plain: bool = False,
    page: Page | None = None,
    charts: Mapping[str, bytes] | None = None,
) -> bytes:
    """Markdown (or with `plain`, text, its paragraphs kept and nothing else read into it)
    written as `format`, `docx`, `odt`, `html` or `pdf` (on `page`). Its title is `title`, else
    its front matter's, else its first heading's."""
    if format == "pdf":
        title, blocks = _parsed(text, title, plain)
        return write_pdf(blocks, title, find, page or Page(), charts)
    if template and template.suffix.lower().lstrip(".") not in TEMPLATES[format]:
        raise DocumentError(
            "A template for {format} is a {kinds} file, not {name}",
            format=format.upper(),
            kinds=" or ".join(f".{k}" for k in TEMPLATES[format]),
            name=template.name,
        )
    title, blocks = _parsed(text, title, plain)
    return WRITERS[format](blocks, title, find, template)


def typst(
    text: str,
    find: Find,
    title: str,
    page: Page,
    folder: str,
    plain: bool = False,
    charts: Mapping[str, bytes] | None = None,
) -> tuple[str, dict[str, bytes]]:
    """Markdown written as Typst's source, as `write` makes a PDF from it, and its pictures
    by name, to be put in `folder` beside it."""
    title, blocks = _parsed(text, title, plain)
    return typst_source(blocks, title, find, page, folder, charts)


def charts(text: str, plain: bool = False) -> list[str]:
    """The text of each chart fence a PDF made from Markdown draws (`to_typst.charts_in`)."""
    return [] if plain else charts_in(parse_markdown(text)[1])


def _parsed(text: str, title: str, plain: bool) -> tuple[str, list[Block]]:
    found, blocks = ("", paragraphs(text)) if plain else parse_markdown(text)
    return title or found or _first_heading(blocks), blocks


def paragraphs(text: str) -> list[Block]:
    """Text as paragraphs: a blank line between them, a line break within one."""
    out: list[Block] = []
    for part in re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip()):
        spans: list[Span] = []
        for i, line in enumerate(part.split("\n")):
            spans += ([Span(raw=BREAK)] if i else []) + [Span(line)]
        if part.strip():
            out.append(Para(spans))
    return out


def _first_heading(blocks: list[Block]) -> str:
    heading = next((b for b in blocks if isinstance(b, Heading)), None)
    return " ".join(text_of(heading.spans).split()) if heading else ""


def _beside(page: Path, pictures: Pictures):
    """An HTML page's pictures found as a browser finds them: in its folder or in the page,
    a `data:` address. One on the web or outside its folder keeps its address."""
    folder = page.parent.resolve()

    def find(src: str, alt: str) -> Span | None:
        if data := _DATA.match(src):
            try:
                found = base64.b64decode(data[2], validate=False)
            except (binascii.Error, ValueError):
                return None
            return pictures.add(found, f".{data[1].lower()}", alt, src[:200] + str(len(src)))
        if re.match(r"^[a-z][a-z0-9+.-]*:|^//", src, re.I):
            return None
        target = (folder / unquote(src.split("#")[0].split("?")[0])).resolve()
        if not target.is_relative_to(folder) or not target.is_file():
            return None
        if target.stat().st_size > _MOST:
            return None
        return pictures.add(target.read_bytes(), target.name, alt, target)

    return find


def _epub(path: Path, pictures: Pictures) -> tuple[str, list[Block]]:
    """An EPUB's title and its chapters' blocks, in its spine's order."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            book = epub.read_epub(str(path), {"ignore_ncx": True})
    except (zipfile.BadZipFile, KeyError, epub.EpubException, etree.LxmlError, OSError) as e:
        raise DocumentError("{name} isn't an EPUB JIG can read", name=path.name) from e
    titles = book.get_metadata("DC", "title")
    blocks: list[Block] = []
    for idref, *linear in book.spine:
        item = book.get_item_with_id(idref)
        if item is None or item.get_type() != ITEM_DOCUMENT or linear[:1] == ["no"]:
            continue
        folder = posixpath.dirname(item.get_name())

        def find(src: str, alt: str, folder: str = folder) -> Span | None:
            if re.match(r"^[a-z][a-z0-9+.-]*:|^//", src, re.I):
                return None
            href = posixpath.normpath(posixpath.join(folder, unquote(src.split("#")[0])))
            found = book.get_item_with_href(href)
            return pictures.add(found.get_content(), href, alt, href) if found else None

        blocks += read_html(item.get_content(), find)[1]
    return (" ".join(str(titles[0][0]).split()) if titles else ""), blocks
