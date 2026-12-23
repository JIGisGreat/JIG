"""Endpoints: images (docs/graph/images/image-values.md#references), and images kept as resources
(docs/graph/images/image-values.md#images-as-resources). Thin adapters over `Operations`
(docs/architecture/operations/README.md)."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from .. import images
from .common import Engine, aop, op


class ImageLoad(BaseModel):
    """A picture file, relative to the files folder; `shown` keeps one browsers don't show as a
    PNG of it, as a chat's composer asks (`Operations.keep_image`)."""

    path: str
    shown: bool = False
    layer: str = ""


class ImageSave(BaseModel):
    """Save As from a Preview: the whole path picked in the file dialog, its extension Format's."""

    path: str
    format: str = "png"
    quality: int = 90
    depth: str = "half"
    compression: str = "zip"


class ImageImport(BaseModel):
    """An image to keep as a resource: a reference, or a file relative to the files folder."""

    value: str
    name: str = ""
    catalogue: str | None = None
    description: str = ""


class Annotations(BaseModel):
    """An image's annotation layers, all of them: a file's path or a reference, and the layers
    as Read Annotations gives them."""

    image: str
    layers: list[Any]


class ImageChange(BaseModel):
    name: str | None = None
    description: str | None = None
    catalogue: str | None = None


def add(app: FastAPI, engine: Engine) -> None:
    ops = engine.ops

    @app.get("/api/images/{image_id}", response_model=None)
    async def image(
        image_id: str, chat: str | None = None, size: int | None = None
    ) -> FileResponse | Response:
        """With `chat`, the chat's copy too, for a picture in its messages. One browsers don't
        show (TIFF, EXR) is sent as a PNG of it. With `size`, a thumbnail that big, for a grid."""
        # Named by its content, so an id always means the same picture.
        headers = {"cache-control": "private, max-age=31536000, immutable"}
        if size is not None:
            data = await asyncio.to_thread(op, ops.served_thumbnail, image_id, size, chat)
            return Response(data, media_type="image/webp", headers=headers)
        path = await asyncio.to_thread(op, ops.served_image, image_id, chat)
        if path.suffix not in images.SHOWN_EXTENSIONS:
            data = await asyncio.to_thread(op, ops.for_browser, path)
            return Response(data, media_type="image/png", headers=headers)
        return FileResponse(path, media_type=images.TYPES[path.suffix], headers=headers)

    @app.get("/api/images/{image_id}/pixels")
    async def image_pixels(image_id: str) -> Response:
        """An EXR's values as half floats, RGBA row by row from the top, for the Image Viewer's
        Sample; its size in `x-width` and `x-height`."""
        width, height, data = await asyncio.to_thread(op, ops.served_pixels, image_id)
        headers = {
            "cache-control": "private, max-age=31536000, immutable",
            "x-width": str(width),
            "x-height": str(height),
        }
        return Response(data, media_type="application/octet-stream", headers=headers)

    @app.get("/api/images/{image_id}/info")
    async def image_info(image_id: str) -> dict:
        """What an image is, as Image Info gives it: the Image Viewer's sidebar."""
        return await aop(ops.image_info, images.PREFIX + image_id)

    @app.post("/api/images")
    async def upload_image(
        request: Request, name: str = "The picture", shown: bool = False
    ) -> dict:
        """A picture from this computer, pasted, dropped or attached in a chat: the body is its
        bytes, kept in the cache (`shown` as `ImageLoad`'s). Its reference, and what it is."""
        data = await request.body()
        ref = await asyncio.to_thread(op, ops.keep_image, data, name, shown=shown)
        return {"ref": ref, **await aop(ops.image_info, ref)}

    @app.post("/api/images/load")
    async def load_image(body: ImageLoad) -> dict:
        """A picture file read into the cache, as Load Image reads one: its reference, and what
        it is."""
        ref, info = await aop(ops.load_image, body.path, shown=body.shown, layer=body.layer)
        return {"ref": ref, **info}

    @app.post("/api/images/{image_id}/save")
    async def save_image(image_id: str, body: ImageSave) -> dict:
        target = await aop(
            ops.save_image,
            images.PREFIX + image_id,
            name=body.path,
            format=body.format,
            quality=body.quality,
            depth=body.depth,
            compression=body.compression,
        )
        return {"path": str(target)}

    # ── Annotation layers (docs/editors/annotations.md#on-an-image) ──────────

    @app.get("/api/annotations")
    def read_annotations(image: str) -> dict:
        return {"layers": op(ops.read_annotations, image)}

    @app.put("/api/annotations")
    def write_annotations(body: Annotations) -> dict:
        op(ops.write_annotations, body.image, body.layers)
        return {"layers": op(ops.read_annotations, body.image)}

    # ── Images as resources ───────────────────────────────────────────────────

    @app.get("/api/resources/images")
    def image_resources() -> dict:
        return {"images": ops.image_resource_list()}

    @app.post("/api/resources/images")
    async def import_image(body: ImageImport) -> dict:
        return await aop(ops.import_image, body.value, body.name, body.catalogue, body.description)

    @app.post("/api/resources/images/upload")
    async def upload_image_resource(
        request: Request, name: str = "", catalogue: str | None = None
    ) -> dict:
        """A picture dropped from this computer: the body is its bytes."""
        data = await request.body()
        return await aop(ops.import_image_bytes, data, name, catalogue)

    @app.patch("/api/resources/images/{image_id}")
    def change_image(image_id: str, body: ImageChange) -> dict:
        change = body.model_dump(exclude_unset=True)
        return op(ops.update_image, images.PREFIX + image_id, change)

    @app.delete("/api/resources/images/{image_id}")
    def delete_image(image_id: str) -> dict:
        return {"key": op(ops.delete_image, images.PREFIX + image_id)}

    @app.get("/api/resources/images/{image_id}/thumbnail")
    def image_thumbnail(image_id: str) -> FileResponse:
        path = op(ops.image_thumbnail, image_id)
        return FileResponse(
            path,
            media_type="image/webp",
            headers={"cache-control": "private, max-age=31536000, immutable"},
        )
