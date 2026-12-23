"""Endpoints: fonts (docs/library/fonts.md). Thin adapters over `Operations`
(docs/architecture/operations/README.md)."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .common import Engine, op


class FontAdd(BaseModel):
    path: str
    font: str = ""
    catalogue: str | None = None
    id: str = ""


def add(app: FastAPI, engine: Engine) -> None:
    ops = engine.ops

    @app.get("/api/fonts")
    def list_fonts() -> dict:
        return {"fonts": ops.list_fonts()}

    @app.get("/api/fonts/{font_id}")
    def get_font(font_id: str) -> dict:
        return op(ops.get_font, font_id)

    @app.post("/api/fonts")
    async def add_font(body: FontAdd) -> dict:
        """A font file on disk, added to its family's font."""
        return await asyncio.to_thread(
            op, ops.add_font, body.path, body.font, None, catalogue=body.catalogue, id=body.id
        )

    @app.post("/api/fonts/upload")
    async def upload_font(
        request: Request,
        name: str,
        font: str = "",
        catalogue: str | None = None,
        id: str = "",
    ) -> dict:
        """A font file from this computer: the body is its bytes, `name` its file's name."""
        data = await request.body()
        return await asyncio.to_thread(
            op, ops.add_font_bytes, data, name, font, None, catalogue=catalogue, id=id
        )

    @app.patch("/api/fonts/{font_id}")
    def update_font(font_id: str, body: dict[str, Any]) -> dict:
        return op(ops.update_font, font_id, body)

    @app.get("/api/fonts/{font_id}/files/{name}")
    def font_file(font_id: str, name: str) -> FileResponse:
        path = op(ops.font_file, font_id, name)
        # Asked again each time: a file of a weight is replaced under the same name.
        return FileResponse(
            path,
            media_type=f"font/{path.suffix.lower().lstrip('.')}",
            headers={"cache-control": "private, no-cache"},
        )

    @app.delete("/api/fonts/{font_id}/files/{name}")
    def remove_font_file(font_id: str, name: str) -> dict:
        return op(ops.remove_font_file, font_id, name)

    @app.delete("/api/fonts/{font_id}")
    def delete_font(font_id: str) -> dict:
        return {"key": op(ops.delete_font, font_id)}
