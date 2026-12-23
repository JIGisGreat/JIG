"""Endpoints: the sign-in screen's background
(docs/architecture/sign-in/signing-in.md#what-shows-before-signing-in), the one thing of the user's
served without a session, read-only (`account/gate.py`'s `OPEN`). Its settings are view state, saved
with the layout, so they have no nodes."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi import HTTPException as APIError
from fastapi.responses import FileResponse, Response

from .. import sign_in_screen
from ..storage import PICTURE_TYPES
from .common import Engine


def add(app: FastAPI, e: Engine) -> None:
    paths = e.paths

    @app.get("/api/sign-in/background")
    def sign_in_background() -> dict:
        return sign_in_screen.chosen(paths.layout, paths.backgrounds)

    @app.get("/api/sign-in/background/picture")
    def sign_in_picture(request: Request) -> Response:
        path = sign_in_screen.picture(paths.layout, paths.backgrounds)
        if path is None:
            raise APIError(404, "The sign-in screen has no picture")
        # Streamed from the file, never read whole, and not sent again to a browser that has it,
        # as anyone can ask for it
        # (docs/architecture/sign-in/signing-in.md#what-shows-before-signing-in).
        stat = path.stat()
        tag = f'"{stat.st_mtime_ns:x}-{stat.st_size:x}"'
        # Asked for by its name (`?v=`), so a new one is fetched as it's picked.
        headers = {"cache-control": "no-cache", "etag": tag}
        if tag in request.headers.get("if-none-match", ""):
            return Response(status_code=304, headers=headers)
        kind = PICTURE_TYPES.get(path.suffix.lower(), "application/octet-stream")
        return FileResponse(path, media_type=kind, headers=headers, stat_result=stat)
