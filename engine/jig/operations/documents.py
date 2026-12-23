"""Documents read as Markdown (docs/nodes/documents/word-documents.md#reading-documents): DOCX, ODT,
RTF, HTML and EPUB by `documents`, a PDF's text by PDFium, and Markdown and text files as they are.
Reading changes nothing, so nothing is logged or announced; pictures are kept in the cache only when
they're wanted, as image references, as Load Image's are. A Word or LibreOffice document is
shown in a Document Viewer as the HTML Convert Document writes from it (`document_html`), and
what Markdown leaves out of a DOCX or ODT read from it (`document_left_out`), said before it's
edited as Markdown."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

from .. import documents
from ..documents.left_out import LeftOutError, left_out
from ..documents.markdown import Pictures
from ..messages import Said, reason
from .base import Cause, Invalid, NotFound, OperationsBase

# What a Document Viewer shows as HTML; a PDF it draws itself.
SHOWN = ("docx", "odt", "rtf", "epub")
# What's read for what Markdown leaves out, and so edited as Markdown and written back.
EDITED = ("docx", "odt")
_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$", re.M)


class DocumentOps(OperationsBase):
    async def read_document(
        self,
        path: str | Path,
        password: str = "",
        pictures: bool = False,
        cause: Cause | None = None,
        leaving: bool = False,
    ) -> dict[str, Any]:
        """A document's text as Markdown: `markdown`, `title` (its metadata's, else its first
        heading's), `format` (`docx`, `odt`, `rtf`, `html`, `epub`, `pdf`, `markdown`,
        `fountain` or `text`), `names`, its pictures' names as the Markdown has them, and with
        `pictures`, `pictures`, their image references, one a name. `password` opens a PDF.
        `left_out` is, with `leaving`, what Markdown leaves out of a DOCX or ODT
        (`document_left_out`), and otherwise empty."""
        if not str(path or "").strip():
            raise Invalid("No document was given")
        target = self._reading(path, cause)
        if not target.is_file():
            raise NotFound("There's no file at {value}", value=str(path))
        found = documents.kind(target)
        if found == "pdf":
            info = await self.pdf_info(target, password)
            text = await self.pdf_text(target, password)
            return self._read(text, info["title"], found, [], [])
        if found in ("markdown", "text", "fountain"):
            text, _ = self.read_text_file(target, "auto", cause)
            return self._read(text, "", found, [], [])
        if not found:
            raise Invalid(
                "{name} isn't a document Read Document reads: DOCX, ODT, RTF, HTML, EPUB, PDF, "
                "Markdown, Fountain or text",
                name=target.name,
            )
        kept = Pictures(keep=pictures)
        try:
            title, markdown = await asyncio.to_thread(documents.read, target, kept)
        except Said as e:
            raise Invalid(reason(e)) from e
        except OSError as e:
            raise Invalid("{name} can't be read: {error}", name=target.name, error=e) from e
        names, refs = [], []
        for picture in kept.found:
            if pictures:
                try:
                    refs.append(self.keep_image(picture.data, picture.name, shown=True))
                except Invalid:
                    continue  # a picture browsers can't show and Pillow can't read (EMF)
            names.append(picture.name)
        out = self._read(markdown, title, found, names, refs)
        if leaving and found in EDITED:
            out["left_out"] = await self._left_out(target)
        return out

    async def document_left_out(
        self, path: str | Path, cause: Cause | None = None
    ) -> list[dict[str, Any]]:
        """What Markdown leaves out of a DOCX or ODT, read from it (`documents.left_out`): each
        `{"what", "count"}` there's any of, `formatting` (paragraphs with formatting set by
        hand), `comments`, `changes` (tracked), `notes` and `boxes` (text boxes)."""
        if not str(path or "").strip():
            raise Invalid("No document was given")
        target = self._reading(path, cause)
        if not target.is_file():
            raise NotFound("There's no file at {value}", value=str(path))
        if documents.kind(target) not in EDITED:
            raise Invalid("{name} isn't a DOCX or an ODT", name=target.name)
        return await self._left_out(target)

    async def _left_out(self, target: Path) -> list[dict[str, Any]]:
        try:
            return await asyncio.to_thread(left_out, target)
        except LeftOutError as e:
            raise Invalid(reason(e)) from e

    async def document_html(self, path: str | Path, cause: Cause | None = None) -> dict[str, Any]:
        """A DOCX, ODT, RTF or EPUB as Convert Document writes it as HTML, for a Document Viewer
        (docs/editors/document-viewer.md#word-and-libreoffice-documents): `html`, the page, its
        pictures in it; `title`; and `format`. Nothing is written or kept."""
        if not str(path or "").strip():
            raise Invalid("No document was given")
        target = self._reading(path, cause)
        if not target.is_file():
            raise NotFound("There's no file at {value}", value=str(path))
        found = documents.kind(target)
        if found not in SHOWN:
            raise Invalid(
                "{name} isn't a document the Document Viewer shows: DOCX, ODT, RTF or EPUB",
                name=target.name,
            )
        kept = Pictures(keep=True)
        try:
            title, markdown = await asyncio.to_thread(documents.read, target, kept)
            by_name = {p.name: p for p in kept.found}
            find = lambda src: (by_name[src].data, src) if src in by_name else None  # noqa: E731
            page = await asyncio.to_thread(documents.write, markdown, "html", find, None, title)
        except Said as e:
            raise Invalid(reason(e)) from e
        except OSError as e:
            raise Invalid("{name} can't be read: {error}", name=target.name, error=e) from e
        return {"html": page.decode("utf-8"), "title": title, "format": found}

    def _read(
        self, text: str, title: str, found: str, names: list[str], refs: list[str]
    ) -> dict[str, Any]:
        if not title and (heading := _HEADING.search(text)):
            title = heading[1]
        return {
            "markdown": text,
            "title": " ".join((title or "").split()),
            "format": found,
            "names": names,
            "pictures": refs,
            "left_out": [],
        }
