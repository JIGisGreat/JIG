"""Endpoints: asset libraries (docs/library/assets.md#asset-libraries). Thin adapters over
`Operations`."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import Response
from pydantic import BaseModel

from .common import Engine, aop, op, the_users_only

# Allowing a library no trusted signer signed is the user's, signed in, never a token's
# (docs/architecture/operations/how-it-works.md#the-exceptions).
UNTRUSTED = "allow an asset library that no trusted signer signed"


class NewLibrary(BaseModel):
    name: str = ""
    path: str
    # Its packages may be unsigned or by an untrusted key: sent once the user says so.
    allow_untrusted: bool = False


class LibraryPatch(BaseModel):
    name: str | None = None
    path: str | None = None
    allow_untrusted: bool = False


class AppendRequest(BaseModel):
    key: str


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    @app.get("/api/asset-libraries")
    def asset_libraries() -> dict:
        """Each library and the assets in it."""
        return {"libraries": ops.list_asset_libraries(), "assets": ops.library_assets()}

    @app.post("/api/asset-libraries")
    def add_asset_library(body: NewLibrary, request: Request) -> dict:
        if body.allow_untrusted:
            the_users_only(request, UNTRUSTED)
        return op(ops.add_asset_library, body.name, body.path, allow_untrusted=body.allow_untrusted)

    @app.post("/api/asset-libraries/append")
    async def append_asset(body: AppendRequest) -> dict:
        return await aop(ops.append_asset, body.key)

    @app.patch("/api/asset-libraries/{library_id}")
    def change_asset_library(library_id: str, body: LibraryPatch, request: Request) -> dict:
        if body.allow_untrusted:
            the_users_only(request, UNTRUSTED)
        return op(
            ops.change_asset_library,
            library_id,
            body.name,
            body.path,
            allow_untrusted=body.allow_untrusted,
        )

    @app.delete("/api/asset-libraries/{library_id}")
    def remove_asset_library(library_id: str) -> dict:
        return op(ops.remove_asset_library, library_id)

    @app.get("/api/asset-libraries/{library_id}/previews/{name}")
    def library_preview(library_id: str, name: str) -> Response:
        return Response(
            op(ops.library_preview, library_id, name),
            media_type="image/webp",
            headers={"cache-control": "private, max-age=3600"},
        )
