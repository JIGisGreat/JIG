"""Endpoints: documents laid out for the editor to show. A screenplay's pages, for the Text
Editor's Reading (docs/editors/text-editor/fountain.md#pages), and a Word or LibreOffice document as
HTML, for the Document Viewer (docs/editors/document-viewer.md#word-and-libreoffice-documents);
and its Edit as Markdown (#edit-as-markdown): what Markdown leaves out of one, and Convert
Document, which the Text Editor's Save as Document writes one back with (#save-as-document)."""

from __future__ import annotations

import asyncio

from fastapi import FastAPI
from pydantic import BaseModel

from ..documents.fountain_pages import screenplay
from .common import Engine, aop


class Screenplay(BaseModel):
    text: str
    numbered: bool = False  # each scene numbered, as View's Number Scenes asks


class Converting(BaseModel):
    path: str
    to: str = "markdown"
    folder: str = ""
    name: str = ""
    # Save as Document: the document written back in its own styles, and over it.
    template: str = ""
    replace: bool = False


def add(app: FastAPI, engine: Engine) -> None:
    @app.post("/api/documents/screenplay")
    async def pages(body: Screenplay) -> dict:
        """A Fountain text's title page and pages as printed, and how many."""
        return await asyncio.to_thread(
            lambda: screenplay(body.text, numbered=body.numbered).to_dict()
        )

    @app.get("/api/documents/html")
    async def html(path: str) -> dict:
        """A DOCX, ODT, RTF or EPUB as Convert Document writes it as HTML."""
        return await aop(engine.ops.document_html, path)

    @app.get("/api/documents/left-out")
    async def left_out(path: str) -> dict:
        """What Markdown leaves out of a DOCX or ODT, each kind with how many."""
        return {"left_out": await aop(engine.ops.document_left_out, path)}

    @app.post("/api/documents/convert")
    async def convert(body: Converting) -> dict:
        """A document converted as Convert Document converts it, in a template's styles, a file
        already there replaced only when asked."""
        found = await aop(
            engine.ops.convert_document,
            body.path,
            body.to,
            body.folder,
            body.name,
            body.template,
            if_exists="overwrite" if body.replace else "error",
        )
        return {"path": str(found)}
