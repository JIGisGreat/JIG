"""PDFs changed (docs/nodes/documents/pdfs.md#changing-pdfs): merged, split, pages taken out or
turned, metadata set, a form filled and encrypted, each into a new file (`pdf_edits`, `pdf_forms`,
by pypdf), which is logged and announced as any file written is. A form is read here too, by the
same library that fills it."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

from .. import files, pdf_edits, pdf_forms
from .base import Cause, Invalid, OperationsBase

_PDF = ".pdf"


def _named(name: str) -> str:
    """A PDF's file name, `.pdf` added when it hasn't one."""
    name = name.strip()
    return name if not name or name.lower().endswith(_PDF) else name + _PDF


class PdfEditOps(OperationsBase):
    async def _pdf_write(
        self,
        source: Path,
        data: bytes,
        folder: str | Path | None,
        name: str,
        cause: Cause | None,
        message: str,
        if_exists: str = "error",
        padding: int = 3,
        delimiter: str = ".",
    ) -> Path:
        """A changed PDF written into `folder` (default: beside `source`) as `name`, If Exists
        deciding what happens when it's there, logged as `message` with its path."""
        with self._fs():
            dest = files.destination(source, self._folder(folder), _named(name))
            dest, overwrite = self._replacing(dest, False, if_exists, padding, delimiter)
            self._keep_out(cause, dest)
            made = self._made(dest)
            await asyncio.to_thread(files.write_bytes, dest, data, overwrite)
        self._files_changed(message.replace("{path}", str(dest)), cause, dest, made=made)
        return dest

    def _sources(self, cause: Cause | None, *paths: str | Path) -> list[Path]:
        return [self._pdf(p, cause) for p in paths]

    async def merge_pdfs(
        self,
        paths: list[str | Path],
        folder: str | Path | None = None,
        name: str = "",
        password: str = "",
        cause: Cause | None = None,
        **replacing: Any,
    ) -> Path:
        """PDFs' pages one after another into one PDF, in `folder` (default: the first's) as
        `name` (default: the first's name with "merged")."""
        if isinstance(paths, (str, Path)):
            paths = [paths]
        if not isinstance(paths, list) or not paths:
            raise Invalid("Paths is a list of the PDFs to merge, in order")
        found = self._sources(cause, *paths)
        data = await self._pdf_read(pdf_edits.merge, found, password)
        name = name or f"{found[0].stem} merged"
        message = f"Merged {len(found)} PDFs into {{path}}"
        return await self._pdf_write(found[0], data, folder, name, cause, message, **replacing)

    async def split_pdf(
        self,
        path: str | Path,
        every: int = 1,
        folder: str | Path | None = None,
        password: str = "",
        cause: Cause | None = None,
        if_exists: str = "error",
        padding: int = 3,
        delimiter: str = ".",
    ) -> list[Path]:
        """A PDF cut into PDFs of `every` pages, into `folder` (default: a folder beside it named
        for it), each named for it and its pages (report 01.pdf, report 04-06.pdf), the
        numbers as wide as its count so they sort. If Exists is checked for every one before
        any is written."""
        (found,) = self._sources(cause, path)
        parts = await self._pdf_read(pdf_edits.split, found, every, password)
        into = self._folder(folder) or found.parent / found.stem
        width = len(str(parts[-1][1])) if parts else 1
        targets = []
        with self._fs():
            for first, last, _ in parts:
                pages = f"{first:0{width}d}" + (f"-{last:0{width}d}" if last != first else "")
                dest = into / f"{found.stem} {pages}{_PDF}"
                targets.append(self._replacing(dest, False, if_exists, padding, delimiter))
            self._keep_out(cause, into, holding=True)
            made = self._made(into)
            for (dest, overwrite), (_, _, data) in zip(targets, parts, strict=True):
                await asyncio.to_thread(files.write_bytes, dest, data, overwrite)
        written = [dest for dest, _ in targets]
        self._files_changed(
            f"Split {found} into {len(written)} PDFs in {into}", cause, *written, made=made
        )
        return written

    async def extract_pdf_pages(
        self,
        path: str | Path,
        pages: str = "",
        folder: str | Path | None = None,
        name: str = "",
        password: str = "",
        cause: Cause | None = None,
        **replacing: Any,
    ) -> Path:
        """Some of a PDF's pages, in the order given, into a new PDF in `folder` (default: beside
        it) as `name` (default: its name with "pages" and the pages)."""
        (found,) = self._sources(cause, path)
        data = await self._pdf_read(pdf_edits.extract, found, pages, password)
        spec = re.sub(r"\s+", "", pages).replace(";", ",")
        name = name or f"{found.stem} pages{' ' + spec if spec else ''}"
        message = f"Took pages {spec or 'all'} of {found} into {{path}}"
        return await self._pdf_write(found, data, folder, name, cause, message, **replacing)

    async def rotate_pdf_pages(
        self,
        path: str | Path,
        angle: int = 90,
        pages: str = "",
        folder: str | Path | None = None,
        name: str = "",
        password: str = "",
        cause: Cause | None = None,
        **replacing: Any,
    ) -> Path:
        """A PDF with pages turned clockwise by `angle`, into `folder` (default: beside it) as
        `name` (default: its name with "rotated")."""
        (found,) = self._sources(cause, path)
        data = await self._pdf_read(pdf_edits.rotate, found, int(angle), pages, password)
        name = name or f"{found.stem} rotated"
        message = f"Turned pages of {found} by {angle}° into {{path}}"
        return await self._pdf_write(found, data, folder, name, cause, message, **replacing)

    async def set_pdf_metadata(
        self,
        path: str | Path,
        changes: dict[str, Any],
        folder: str | Path | None = None,
        name: str = "",
        password: str = "",
        cause: Cause | None = None,
        **replacing: Any,
    ) -> Path:
        """A PDF with metadata set (`pdf_edits.set_metadata`), into `folder` (default: beside it)
        as `name` (default: its name with "edited")."""
        if not isinstance(changes, dict):
            raise Invalid("Changes must be an object of fields")
        (found,) = self._sources(cause, path)
        data = await self._pdf_read(pdf_edits.set_metadata, found, changes, password)
        name = name or f"{found.stem} edited"
        message = f"Set the metadata of {found} into {{path}}"
        return await self._pdf_write(found, data, folder, name, cause, message, **replacing)

    async def pdf_form(
        self, path: str | Path, password: str = "", cause: Cause | None = None
    ) -> list[dict[str, Any]]:
        """A PDF's form's fields (`pdf_forms.read`): name, type, value and options each."""
        (found,) = self._sources(cause, path)
        return await self._pdf_read(pdf_forms.read, found, password)

    async def fill_pdf_form(
        self,
        path: str | Path,
        values: dict[str, Any],
        flatten: bool = False,
        folder: str | Path | None = None,
        name: str = "",
        password: str = "",
        cause: Cause | None = None,
        **replacing: Any,
    ) -> Path:
        """A PDF with its form filled (`pdf_forms.fill`), into `folder` (default: beside it) as
        `name` (default: its name with "filled")."""
        if not isinstance(values, dict):
            raise Invalid("Values must be an object of fields' names and their values")
        (found,) = self._sources(cause, path)
        data = await self._pdf_read(pdf_forms.fill, found, values, bool(flatten), password)
        name = name or f"{found.stem} filled"
        message = f"Filled the form of {found} into {{path}}"
        return await self._pdf_write(found, data, folder, name, cause, message, **replacing)

    async def encrypt_pdf(
        self,
        path: str | Path,
        new_password: str = "",
        owner_password: str = "",
        allow: tuple[str, ...] = ("printing", "copying", "changes"),
        folder: str | Path | None = None,
        name: str = "",
        password: str = "",
        cause: Cause | None = None,
        **replacing: Any,
    ) -> Path:
        """A PDF encrypted (`pdf_edits.encrypt`), or with neither password its password taken
        off, into `folder` (default: beside it) as `name` (default: its name with "encrypted",
        or "decrypted"). The passwords are never logged."""
        (found,) = self._sources(cause, path)
        job = pdf_edits.encrypt
        data = await self._pdf_read(job, found, new_password, owner_password, allow, password)
        word = "encrypted" if new_password or owner_password or len(allow) < 3 else "decrypted"
        name = name or f"{found.stem} {word}"
        message = f"Wrote {found} {word} into {{path}}"
        return await self._pdf_write(found, data, folder, name, cause, message, **replacing)
