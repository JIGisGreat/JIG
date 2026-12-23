"""PDFs read (docs/nodes/documents/pdfs.md#reading-pdfs): what one is, its pages' text, and a page
drawn as a picture kept in the cache, or a small one for the File Browser (`pdfs`, by PDFium).
Reading changes nothing, so nothing is logged or announced; a picture is an image reference, as Load
Image's is."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from .. import pdfs
from ..messages import reason
from .base import Cause, Invalid, NotFound, OperationsBase, WrongPassphrase


class PdfOps(OperationsBase):
    def _pdf(self, path: str | Path, cause: Cause | None = None) -> Path:
        """The PDF file a path names, relative to the files folder, read as any file is: not
        JIG's own by a run or an agent."""
        if not str(path or "").strip():
            raise Invalid("No PDF was given")
        found = self._reading(str(path), cause)
        if not found.is_file():
            raise NotFound("There's no file at {value}", value=str(path))
        return found

    async def _pdf_read(self, job: Any, *args: Any) -> Any:
        """A PDF read in a thread, its errors as operations' (a wrong password as
        WrongPassphrase), an unreadable file as Invalid."""
        try:
            return await asyncio.to_thread(job, *args)
        except pdfs.WrongPassword as e:
            raise WrongPassphrase(reason(e)) from e
        except pdfs.PdfError as e:
            raise Invalid(reason(e)) from e
        except OSError as e:
            name = getattr(args[0], "name", "A PDF")
            raise Invalid("{name} can't be read: {error}", name=name, error=e) from e

    async def pdf_info(
        self, path: str | Path, password: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """What a PDF is (`pdfs.info`): its pages, size, metadata, version, encryption and
        form."""
        return await self._pdf_read(pdfs.info, self._pdf(path, cause), password)

    async def read_pdf(
        self, path: str | Path, pages: str = "", password: str = "", cause: Cause | None = None
    ) -> dict:
        """The text of a PDF's pages (`pdfs.read`): `texts`, a string a page, `pages`, their
        numbers, and `count`, how many the PDF has."""
        return await self._pdf_read(pdfs.read, self._pdf(path, cause), pages, password)

    async def pdf_text(
        self, path: str | Path, password: str = "", cause: Cause | None = None
    ) -> str:
        """Every page's text, a blank line between pages, as Load File reads a PDF."""
        return await self._pdf_read(pdfs.text, self._pdf(path, cause), password)

    async def render_pdf_page(
        self,
        path: str | Path,
        page: int = 1,
        dpi: float = 150.0,
        password: str = "",
        cause: Cause | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """A PDF's page drawn as a PNG and kept in the cache: its reference and its width and
        height in pixels."""
        found = self._pdf(path, cause)
        data = await self._pdf_read(pdfs.render, found, page, dpi, password)
        ref = self.keep_image(data, f"{found.stem} page {page}.png")
        return ref, await self.image_info(ref)

    async def pdf_picture(
        self, path: str | Path, page: int = 1, size: int = 256, password: str = ""
    ) -> bytes:
        """A PDF's page drawn as a PNG `size` pixels on its longer side, not kept: the File
        Browser's thumbnails and its sidebar's preview."""
        size = max(16, min(int(size), 2048))
        return await self._pdf_read(pdfs.render, self._pdf(path), page, 0, password, size)
