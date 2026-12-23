"""Documents written from Markdown and converted
(docs/nodes/documents/word-documents.md#writing-documents): DOCX, ODT and HTML by `documents.write`,
a document read as Read Document reads it and written again, and to Markdown, its pictures saved in
a folder beside it; and PDFs made through Typst (#making-pdfs), from Markdown, from Typst or from a
Fountain script (`fountain_pdf`), a Markdown's charts drawn by the renderer
(docs/graph/charts.md#in-a-pdf). Each file written is logged and announced as any file written
is."""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
import os
import re
import tempfile
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from .. import documents, files, images
from ..documents.fountain_pages import PAPERS as SCRIPT_PAPERS
from ..documents.fountain_pdf import screenplay_pdf
from ..documents.markdown import Pictures
from ..documents.to_typst import Page, chart_size, compile_pdf
from ..messages import Said, reason
from .base import Cause, Invalid, NotFound, OperationsBase

# What Convert Document writes, and each one's extension.
CONVERTS = {"docx": ".docx", "odt": ".odt", "html": ".html", "pdf": ".pdf", "markdown": ".md"}
_WRITES = {".docx": "docx", ".odt": "odt", ".html": "html", ".htm": "html"}
_MOST = 100 * 1024 * 1024  # a picture bigger than this isn't read
_DATA = re.compile(r"^data:image/([\w+.-]+)(?:;[^,]*)?;base64,(.*)$", re.S | re.I)
_SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:|^//", re.I)
_PLAIN = re.compile(r"\w(?:[\w .()/-]*[\w)])?")
_PICTURE = re.compile(r"!\[((?:[^\]\\]|\\.)*)\]\((picture-\d+\.\w+)\)")


class DocumentWriteOps(OperationsBase):
    async def write_document(
        self,
        markdown: str,
        path: str | Path,
        template: str | Path = "",
        pictures: str | Path = "",
        title: str = "",
        cause: Cause | None = None,
        **replacing: Any,
    ) -> Path:
        """Markdown written to `path` as a DOCX, ODT or HTML file, by its extension, in
        `template`'s styles. A picture's relative address is found in `pictures` (default: the
        folder it's written to); an image reference (image:<id>) is found too."""
        if not str(path or "").strip():
            raise Invalid("No file to write was given")
        dest = self.path(path)
        written = _WRITES.get(dest.suffix.lower())
        if not written:
            raise Invalid(
                "{name} isn't a document Write Document writes: give it .docx, .odt or .html",
                name=dest.name,
            )
        base = self._folder(pictures) or dest.parent
        find = self._finder(base, cause)
        model = self._template(template, cause)
        data = await self._document_bytes(markdown, written, find, model, title, False)
        message = "Wrote {path} from Markdown"
        return await self._document_write(dest, data, cause, message, **replacing)

    async def make_pdf(
        self,
        text: str,
        path: str | Path,
        source: str = "markdown",
        files_from: str | Path = "",
        title: str = "",
        page: Page | None = None,
        cause: Cause | None = None,
        numbered: bool = False,
        **replacing: Any,
    ) -> Path:
        """A PDF made at `path` from Markdown on `page`, from Typst, or from a Fountain script on
        `page`'s paper, Letter or A4 (`source`), its scenes `numbered` if asked. A picture's
        relative path, and any file Typst reads, is found in `files_from` (default: the folder
        it's written to), Typst reading nothing outside it. From Markdown, a `.typ` path is
        written the Typst source instead, its pictures in a folder beside it named for it."""
        if source not in ("markdown", "typst", "fountain"):
            raise Invalid("From is markdown, typst or fountain, not {value}", value=repr(source))
        if not str(path or "").strip():
            raise Invalid("No file to write was given")
        dest = self.path(path)
        ext = dest.suffix.lower()
        if ext != ".pdf" and not (ext == ".typ" and source == "markdown"):
            raise Invalid(
                "{name} isn't a file Make PDF writes: give it .pdf"
                + (", or .typ for the Typst source" if source == "markdown" else ""),
                name=dest.name,
            )
        if source == "fountain":
            paper = (page or Page("letter")).paper
            data = await self._script_pdf(text, paper, title, numbered)
            return await self._document_write(
                dest, data, cause, "Made {path} from Fountain", **replacing
            )
        given = self._folder(files_from)
        base = given or dest.parent
        if source == "typst":
            self._keep_out(cause, base, holding=True)
            if given and not given.is_dir():
                raise NotFound("There's no folder at {value}", value=str(given))
            data = await self._typst_pdf(text, base)
        elif ext == ".typ":
            find = self._finder(base, cause)
            return await self._typst_write(
                dest, text, find, title, page or Page(), cause, **replacing
            )
        else:
            find = self._finder(base, cause)
            data = await self._document_bytes(text, "pdf", find, None, title, False, page)
        message = "Made {path} from " + ("Typst" if source == "typst" else "Markdown")
        return await self._document_write(dest, data, cause, message, **replacing)

    async def convert_document(
        self,
        path: str | Path,
        to: str = "docx",
        folder: str | Path = "",
        name: str = "",
        template: str | Path = "",
        password: str = "",
        cause: Cause | None = None,
        **replacing: Any,
    ) -> Path:
        """A document read as Read Document reads it and written as `to` (`docx`, `odt`,
        `html`, `pdf` or `markdown`), in `folder` (default: its own) as `name` (default: its name
        with the new extension). Markdown's pictures go in a folder beside it named for it."""
        if to not in CONVERTS:
            raise Invalid("To is one of {list}, not {to}", list=", ".join(CONVERTS), to=repr(to))
        source = self._reading(path, cause) if str(path or "").strip() else None
        if source is None:
            raise Invalid("No document was given")
        if not source.is_file():
            raise NotFound("There's no file at {value}", value=str(path))
        found = documents.kind(source)
        ext = CONVERTS[to]
        named = name.strip() or source.stem + ext
        if not named.lower().endswith(ext if to != "html" else (".html", ".htm")):
            named += ext
        dest = files.destination(source, self._folder(folder), named)
        if dest.resolve() == source.resolve():
            raise Invalid(
                "Converting {name} would write over it: give another Name or To Folder",
                name=source.name,
            )
        model = self._template(template, cause) if to not in ("markdown", "pdf") else None
        kept = Pictures(keep=True)
        find = self._finder(source.parent, cause)
        title, text, plain = "", "", found in ("text", "fountain")
        if found == "fountain" and to == "pdf":
            text, _ = self.read_text_file(source, "auto", cause)
            data = await self._script_pdf(text, "letter", "")
            message = f"Converted {source.name} to {{path}}"
            return await self._document_write(dest, data, cause, message, **replacing)
        if found == "pdf":
            title = (await self.pdf_info(source, password))["title"]
            text = await self.pdf_text(source, password)
            plain = True
        elif found in ("markdown", "text", "fountain"):
            text, _ = self.read_text_file(source, "auto", cause)
        elif found:
            title, text = await self._read_kept(source, kept)
            by_name = {p.name: p for p in kept.found}
            find = lambda src: (by_name[src].data, src) if src in by_name else None  # noqa: E731
        else:
            raise Invalid(
                "{name} isn't a document Convert Document reads: DOCX, ODT, RTF, HTML, EPUB, "
                "PDF, Markdown, Fountain or text",
                name=source.name,
            )
        if to == "markdown":
            if found in ("docx", "odt"):
                text = _naming(source, dest) + text
            return await self._markdown_write(dest, text, kept, cause, source, **replacing)
        data = await self._document_bytes(text, to, find, model, title, plain)
        message = f"Converted {source.name} to {{path}}"
        return await self._document_write(dest, data, cause, message, **replacing)

    async def _read_kept(self, source: Path, kept: Pictures) -> tuple[str, str]:
        try:
            return await asyncio.to_thread(documents.read, source, kept)
        except Said as e:
            raise Invalid(reason(e)) from e
        except OSError as e:
            raise Invalid("{name} can't be read: {error}", name=source.name, error=e) from e

    async def _document_bytes(
        self,
        text: str,
        written: str,
        find: documents.Find,
        template: Path | None,
        title: str,
        plain: bool,
        page: Page | None = None,
    ) -> bytes:
        charts = await self._charts(text, page or Page()) if written == "pdf" and not plain else {}
        args = (text, written, find, template, title, plain, page, charts)
        return await self._said(documents.write, *args)

    async def _charts(self, text: str, page: Page) -> dict[str, bytes]:
        """Each chart fence's SVG by its text, drawn by the renderer as wide as the page's text;
        one that isn't an object, or that couldn't be drawn, isn't there, to be written as code."""
        options: dict[str, Any] = {}
        for fence in await asyncio.to_thread(documents.charts, text):
            try:
                option = json.loads(fence)
            except ValueError:
                continue
            if isinstance(option, dict):
                options[fence] = option
        if not options:
            return {}
        drawn = await self.draw_charts(list(options.values()), *chart_size(page))
        return {fence: svg for fence, svg in zip(options, drawn, strict=True) if svg}

    async def _script_pdf(self, text: str, paper: str, title: str, numbered: bool = False) -> bytes:
        """A Fountain script's PDF, its pages as Reading shows them."""
        if paper not in SCRIPT_PAPERS:
            raise Invalid("A script's page is Letter or A4, not {value}", value=repr(paper))
        return await self._said(screenplay_pdf, text, paper, title, numbered)

    async def _typst_pdf(self, text: str, base: Path) -> bytes:
        """Typst compiled with `base` as its root, or an empty folder when the folder it'll be
        written to isn't made yet."""
        packages = self.paths.cache / "typst"
        if base.is_dir():
            return await self._said(compile_pdf, text.encode("utf-8"), base, packages)
        with tempfile.TemporaryDirectory(prefix="jig-typst-") as empty:
            return await self._said(compile_pdf, text.encode("utf-8"), Path(empty), packages)

    async def _said[T](self, call: Callable[..., T], *args: Any) -> T:
        """`call` in a thread, what it says is wrong said as the operation's."""
        try:
            return await asyncio.to_thread(call, *args)
        except Said as e:
            raise Invalid(reason(e)) from e

    def _template(self, template: str | Path, cause: Cause | None) -> Path | None:
        if not str(template or "").strip():
            return None
        found = self._reading(template, cause)
        if not found.is_file():
            raise NotFound("There's no template at {value}", value=str(template))
        return found

    def _finder(self, base: Path, cause: Cause | None) -> documents.Find:
        """How a picture's address in Markdown is found: a `data:` address decoded, an image
        reference in the cache, and a path relative to `base`; one on the web isn't fetched."""

        def find(src: str) -> tuple[bytes, str] | None:
            src = src.strip()
            if data := _DATA.match(src):
                try:
                    return base64.b64decode(data[2]), f"picture.{data[1].split('+')[0].lower()}"
                except (binascii.Error, ValueError):
                    return None
            if images.image_id(src) is not None:
                try:
                    target = self.image_file(src)
                except (Invalid, NotFound):
                    return None
            elif _SCHEME.match(src):
                return None
            else:
                target = (base / unquote(src.split("#")[0].split("?")[0])).resolve()
            try:
                self._keep_out(cause, target, reading=True)
                if not target.is_file() or target.stat().st_size > _MOST:
                    return None
                return target.read_bytes(), target.name
            except (Invalid, OSError):
                return None

        return find

    async def _document_write(
        self,
        dest: Path,
        data: bytes,
        cause: Cause | None,
        message: str,
        if_exists: str = "error",
        padding: int = 3,
        delimiter: str = ".",
    ) -> Path:
        with self._fs():
            dest, overwrite = self._replacing(dest, False, if_exists, padding, delimiter)
            self._keep_out(cause, dest)
            made = self._made(dest)
            await asyncio.to_thread(files.write_bytes, dest, data, overwrite)
        self._files_changed(message.replace("{path}", str(dest)), cause, dest, made=made)
        return dest

    async def _markdown_write(
        self,
        dest: Path,
        text: str,
        kept: Pictures,
        cause: Cause | None,
        source: Path,
        if_exists: str = "error",
        padding: int = 3,
        delimiter: str = ".",
    ) -> Path:
        """Markdown converted into, its pictures in a folder beside it named for it, `report
        pictures`, and linked there."""
        with self._fs():
            dest, overwrite = self._replacing(dest, False, if_exists, padding, delimiter)
            folder = dest.parent / f"{dest.stem} pictures"
            self._keep_out(cause, dest, folder if kept.found else None)
            made = self._made(dest)
            if kept.found:
                _free(folder, (p.name for p in kept.found), overwrite)
                text = _PICTURE.sub(lambda m: _linked(m, folder.name), text)
                for p in kept.found:
                    await asyncio.to_thread(files.write_bytes, folder / p.name, p.data, overwrite)
            await asyncio.to_thread(files.write_text, dest, text, overwrite=overwrite)
        message = f"Converted {source.name} to {dest}"
        self._files_changed(message, cause, dest, folder if kept.found else None, made=made)
        return dest

    async def _typst_write(
        self,
        dest: Path,
        text: str,
        find: documents.Find,
        title: str,
        page: Page,
        cause: Cause | None,
        if_exists: str = "error",
        padding: int = 3,
        delimiter: str = ".",
    ) -> Path:
        """Markdown written as Typst's source, its pictures in a folder beside it named for it,
        `report pictures`, as Make PDF would make the PDF."""
        charts = await self._charts(text, page)
        with self._fs():
            dest, overwrite = self._replacing(dest, False, if_exists, padding, delimiter)
            folder = dest.parent / f"{dest.stem} pictures"
            args = (text, find, title, page, folder.name, False, charts)
            source, pictures = await self._said(documents.typst, *args)
            self._keep_out(cause, dest, folder if pictures else None)
            made = self._made(dest)
            _free(folder, pictures, overwrite)
            for name, data in pictures.items():
                await asyncio.to_thread(files.write_bytes, folder / name, data, overwrite)
            await asyncio.to_thread(files.write_text, dest, source, overwrite=overwrite)
        message = f"Made {dest} from Markdown"
        self._files_changed(message, cause, dest, folder if pictures else None, made=made)
        return dest


def _free(folder: Path, names: Iterable[str], overwrite: bool) -> None:
    """Unless If Exists is Overwrite, a picture already in `folder` refuses the write before
    anything is written, as the document itself does."""
    if overwrite:
        return
    for name in names:
        there = folder / name
        if there.exists() or there.is_symlink():
            raise FileExistsError(f"{there} is already there")


def _linked(match: re.Match[str], folder: str) -> str:
    address = f"{folder}/{match[2]}"
    return f"![{match[1]}](<{address}>)" if " " in address else f"![{match[1]}]({address})"


def _naming(source: Path, dest: Path) -> str:
    """Front matter naming the document a Markdown was converted from, from the Markdown's
    folder, so Save as Document writes it back there
    (docs/nodes/documents/word-documents.md#writing-documents)."""
    named = Path(os.path.relpath(source, dest.parent)).as_posix()
    return f"---\ndocument: {named if _PLAIN.fullmatch(named) else json.dumps(named)}\n---\n\n"
