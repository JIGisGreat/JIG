"""Endpoints: the window's layout (docs/editors/window/workspaces.md), read and written whole, with
the revision a write expects (docs/architecture/operations/how-it-works.md#whole-document-writes).
Thin adapters over `Operations` (docs/architecture/operations/README.md)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi import HTTPException as APIError
from fastapi.responses import Response

from .. import layout_file, old_names, revisions
from ..operations import CLIENT
from .common import Engine, op

MAX_LAYOUT_BYTES = 1_000_000


def add(app: FastAPI, e: Engine) -> None:
    paths = e.paths
    own = revisions.OwnWrites()

    @app.get("/api/layout")
    def get_layout(response: Response) -> dict:
        # Its revision, for the save that must not replace what another tab or an agent wrote
        # since (docs/architecture/operations/how-it-works.md#whole-document-writes); taken
        # before the read, so a write between the two only makes the next save ask.
        response.headers["x-revision"] = revisions.of_file(paths.layout)
        # A file that can't be read is set aside, never left to be saved over.
        return old_names.upgraded(layout_file.read(paths.layout))  # names from before a rename

    @app.put("/api/layout")
    def put_layout(layout: dict[str, Any], expect: str | None = None) -> dict:
        if layout_file.nesting(layout) > layout_file.MAX_NESTING:
            raise APIError(422, "the layout is nested too deeply to be served again")
        if len(str(layout)) > MAX_LAYOUT_BYTES:
            raise APIError(413, "layout too large")
        client = CLIENT.get()
        with revisions.held:
            now = revisions.of_file(paths.layout)
            # Only this tab's own writes since what it expects (a save in flight as the page
            # closes) don't refuse it.
            if expect is not None and not own.follows(now, expect.lower(), client):
                op(revisions.check, expect, paths.layout, "the window's layout")
            revision = layout_file.write(paths.layout, layout)
            own.wrote(client, now, revision)
        e.ops.window_layout_saved(revision)
        return {"ok": True, "revision": revision}

    @app.get("/api/layout/startup")
    def get_startup_layout() -> dict:
        """The layout a new install starts with, which the window falls back to when the saved
        one can't be used. `{}` if nothing ships."""
        return e.ops.startup_layout() or {}

    @app.post("/api/layout/set-aside")
    def set_layout_aside() -> dict:
        """Keep a copy of the saved layout (`layout.json.bad`) before the window writes another
        over it. The copy's name, null if there's no layout file."""
        return {"kept": layout_file.set_aside(paths.layout)}
