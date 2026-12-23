"""Endpoints: geometry for the 3D Viewer (docs/editors/3d-viewer.md#what-it-shows), as binary
glTF to draw and as Geometry Info describes it, and 3D files' thumbnails the editor draws
(docs/editors/file-browser/previews.md#3d-files). Thin adapters over `Operations`
(docs/architecture/operations/README.md)."""

from __future__ import annotations

import asyncio

from fastapi import FastAPI, Request
from fastapi.responses import Response

from .. import geometry
from .common import Engine, aop, op


def add(app: FastAPI, engine: Engine) -> None:
    ops = engine.ops

    @app.get("/api/geometry")
    async def geometry_glb(value: str, materialx: bool = False) -> Response:
        """A geometry as binary glTF, Y up as glTF has it: a reference's, kept by the browser
        for good as it's named by its content, or a 3D file's, read again each time; with
        `materialx`, its materials' MaterialX documents too, for Material Preview."""
        data = await aop(ops.geometry_glb, value, materialx=materialx)
        named = geometry.reference_of(value) is not None
        cache = "private, max-age=31536000, immutable" if named else "no-store"
        return Response(data, media_type="model/gltf-binary", headers={"cache-control": cache})

    @app.get("/api/geometry/info")
    async def geometry_info(value: str) -> dict:
        """What a geometry is, as Geometry Info says: the 3D Viewer's sidebar."""
        return await aop(ops.geometry_info, value, viewed=True)

    @app.get("/api/geometry/thumbnail")
    async def geometry_thumbnail(path: str, size: int = 128) -> Response:
        """A 3D file's thumbnail as the editor drew it, a PNG kept for good by the browser (the
        editor adds the file's time and size to the address); 204 when it isn't drawn yet."""
        data = await asyncio.to_thread(op, ops.geometry_thumbnail, path, size)
        if data is None:
            return Response(status_code=204, headers={"cache-control": "no-store"})
        headers = {"cache-control": "private, max-age=31536000, immutable"}
        return Response(data, media_type="image/png", headers=headers)

    @app.put("/api/geometry/thumbnail")
    async def keep_geometry_thumbnail(request: Request, path: str, size: int = 128) -> dict:
        """Keep a 3D file's thumbnail the editor drew: the body, a PNG."""
        data = await request.body()
        await asyncio.to_thread(op, ops.keep_geometry_thumbnail, path, size, data)
        return {"kept": True}
