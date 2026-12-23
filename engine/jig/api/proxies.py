"""Endpoints: Media played in the browser (docs/nodes/media/recipes.md#playing-media), the source as
it is or a proxy in the cache, what a file holds, a video's thumbnail, a strip's frames and a
sound's peaks. Thin adapters over `Operations` (docs/architecture/operations/README.md)."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import FastAPI
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from ..media.peaks import PER_SECOND
from .common import Engine, aop, op


class Playback(BaseModel):
    """Media to play: a recipe or a path; `size` a proxy's, in percent (0 for one that fits)."""

    media: Any
    size: int = 0


def add(app: FastAPI, engine: Engine) -> None:
    ops = engine.ops

    @app.post("/api/media/playback")
    async def media_playback(body: Playback) -> dict:
        """How the browser plays Media: its file, or a proxy's id, made now if it isn't yet,
        its progress announced as `proxies` changes."""
        return await aop(ops.media_playback, body.media, body.size)

    @app.get("/api/media/info")
    async def media_info(path: str) -> dict:
        """What a media file holds, as Media Info says: the Media Player's Footage tab."""
        return await aop(ops.media_info, path)

    @app.get("/api/media/thumbnail")
    async def media_thumbnail(path: str, size: int = 256) -> Response:
        """A video's frame as a small JPEG, for thumbnails. The editor adds the file's time and
        size to the address, so a copy kept for good is never stale."""
        data = await aop(ops.media_thumbnail, path, size)
        headers = {"cache-control": "private, max-age=31536000, immutable"}
        return Response(data, media_type="image/jpeg", headers=headers)

    @app.get("/api/media/frame")
    async def media_frame(path: str, at: float = 0.0, size: int = 128) -> Response:
        """A video's frame `at` seconds in, or a picture, as a small JPEG kept in the cache: a
        strip's thumbnails. The editor adds a count to the address when the file changes."""
        data = await aop(ops.media_frame, path, at, size)
        headers = {"cache-control": "private, max-age=3600"}
        return Response(data, media_type="image/jpeg", headers=headers)

    @app.get("/api/media/peaks")
    async def media_peaks(path: str) -> Response:
        """A file's sound as peaks, for its waveform: each hundredth of a second's lowest,
        highest and RMS, a signed byte each, `x-per-second` of them a second."""
        data = await aop(ops.media_peaks, path)
        headers = {"x-per-second": str(PER_SECOND), "cache-control": "no-store"}
        return Response(data, media_type="application/octet-stream", headers=headers)

    @app.get("/api/media/proxies/{proxy_id}")
    async def media_proxy(proxy_id: str) -> FileResponse:
        """A proxy's bytes, in the byte ranges asked for, so it plays as it loads and seeks."""
        path = await asyncio.to_thread(op, ops.media_proxy, proxy_id)
        kind = "video/mp4" if path.suffix == ".mp4" else "audio/mp4"
        return FileResponse(
            path, media_type=kind, headers={"cache-control": "private, max-age=3600"}
        )
