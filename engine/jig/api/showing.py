"""Endpoints: Show (docs/architecture/operations/window.md#show), something shown in the window of
the tab that asks. A thin adapter over `Operations` (docs/architecture/operations/README.md)."""

from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

from .common import Engine, aop


class Shown(BaseModel):
    # A key as Find Anything gives it, or a file's or folder's path; or an editor type.
    what: str = ""
    editor: str = ""


def add(app: FastAPI, engine: Engine) -> None:
    ops = engine.ops

    @app.post("/api/show")
    async def show(body: Shown) -> dict:
        return await aop(ops.show, body.what, body.editor)
