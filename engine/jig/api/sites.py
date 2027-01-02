"""Endpoints: sites, publishing their pages and their posts (docs/library/sites/README.md). Thin
adapters over `Operations` (docs/architecture/operations/README.md)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..sites import field_pictures
from .common import Engine, aop, op
from .files import raw_headers


class Publish(BaseModel):
    layout: str
    address: str
    values: Any = None


class NewPage(BaseModel):
    name: str = ""
    address: str = ""
    parent: str = ""


class PageParent(BaseModel):
    layout: str
    parent: str = ""
    address: str = ""


class PageOrder(BaseModel):
    order: dict[str, Any]


class RenameTag(BaseModel):
    tag: str
    to: str


class DeleteTag(BaseModel):
    tag: str


class PageSite(BaseModel):
    layout: str
    site: str = ""
    address: str = ""


class NewTranslation(BaseModel):
    of: str
    language: str = ""


class SetTranslation(BaseModel):
    target: str
    language: str = ""
    of: str = ""


class Unpublish(BaseModel):
    address: str


class Move(BaseModel):
    address: str
    to: str


class Visibility(BaseModel):
    address: str
    visibility: str


class Again(BaseModel):
    addresses: list[str] | None = None


class Post(BaseModel):
    post: str


class Schedule(BaseModel):
    post: str
    at: str


class MovePost(BaseModel):
    post: str
    to: str


def add(app: FastAPI, engine: Engine) -> None:
    ops = engine.ops

    @app.get("/api/sites")
    def list_sites() -> dict:
        return {"sites": ops.list_sites(), "public": ops.public_status()}

    @app.get("/api/sites/{site_id}")
    def get_site(site_id: str) -> dict:
        return op(ops.get_site, site_id)

    @app.post("/api/sites")
    async def create_site(body: dict[str, Any]) -> dict:
        return await aop(ops.create_site, body)

    @app.patch("/api/sites/{site_id}")
    async def update_site(site_id: str, body: dict[str, Any]) -> dict:
        return await aop(ops.update_site, site_id, body)

    @app.delete("/api/sites/{site_id}")
    async def delete_site(site_id: str) -> dict:
        return {"key": await aop(ops.delete_site, site_id)}

    @app.post("/api/sites/{site_id}/pages")
    async def publish_page(site_id: str, body: Publish) -> dict:
        return await aop(ops.publish_page, site_id, body.layout, body.address, body.values)

    @app.post("/api/sites/{site_id}/pages/new")
    async def new_page(site_id: str, body: NewPage) -> dict:
        return await aop(ops.new_page, site_id, body.name, body.address, body.parent)

    @app.post("/api/sites/{site_id}/pages/parent")
    async def set_page_parent(site_id: str, body: PageParent) -> dict:
        return await aop(ops.set_page_parent, site_id, body.layout, body.parent, body.address)

    @app.post("/api/sites/{site_id}/pages/order")
    async def set_page_order(site_id: str, body: PageOrder) -> dict:
        return await aop(ops.set_page_order, site_id, body.order)

    @app.post("/api/sites/{site_id}/translations/new")
    async def new_translation(site_id: str, body: NewTranslation) -> dict:
        return await aop(ops.new_translation, site_id, body.of, body.language)

    @app.post("/api/sites/{site_id}/translations/set")
    async def set_translation(site_id: str, body: SetTranslation) -> dict:
        return await aop(ops.set_translation, site_id, body.target, body.language, body.of)

    @app.post("/api/sites/{site_id}/tags/rename")
    async def rename_tag(site_id: str, body: RenameTag) -> dict:
        return await aop(ops.rename_tag, site_id, body.tag, body.to)

    @app.post("/api/sites/{site_id}/tags/delete")
    async def delete_tag(site_id: str, body: DeleteTag) -> dict:
        return await aop(ops.delete_tag, site_id, body.tag)

    @app.post("/api/sites/page-site")
    async def set_page_site(body: PageSite) -> dict:
        return await aop(ops.set_page_site, body.layout, body.site, body.address)

    @app.post("/api/sites/{site_id}/pages/unpublish")
    async def unpublish_page(site_id: str, body: Unpublish) -> dict:
        return await aop(ops.unpublish_page, site_id, body.address)

    @app.post("/api/sites/{site_id}/pages/move")
    async def move_page(site_id: str, body: Move) -> dict:
        return await aop(ops.move_page, site_id, body.address, body.to)

    @app.post("/api/sites/{site_id}/pages/visibility")
    async def set_visibility(site_id: str, body: Visibility) -> dict:
        return await aop(ops.set_visibility, site_id, body.address, body.visibility)

    @app.post("/api/sites/{site_id}/pages/again")
    async def publish_again(site_id: str, body: Again) -> dict:
        return await aop(ops.publish_again, site_id, body.addresses)

    # ── Posts (docs/library/sites/posts.md) ──────────────────────────────────

    @app.get("/api/sites/{site_id}/posts")
    async def list_posts(
        site_id: str, start: int = 0, type: str = "", body: bool = False, fields: bool = False
    ) -> dict:
        return await aop(ops.list_posts, site_id, start, type, body, fields)

    @app.get("/api/sites/{site_id}/posts/fields")
    async def post_fields(site_id: str, post: str) -> dict:
        return await aop(ops.post_fields, site_id, post)

    @app.get("/api/sites/{site_id}/posts/listed")
    async def published_posts(
        site_id: str,
        type: str = "",
        tag: str = "",
        count: int = 5,
        order: str = "newest",
        status: str = "published",
        language: str = "",
    ) -> dict:
        return await aop(ops.published_posts, site_id, type, tag, count, order, status, language)

    @app.get("/api/site-assets/{name}")
    def site_asset(name: str) -> FileResponse:
        """A published picture, by its name in `assets/`: what a list's picture is shown from
        while a page is drawn, and on the Layout Editor's canvas."""
        path = op(ops.site_asset, name)
        mime = field_pictures.PICTURE_TYPES[path.suffix]
        return FileResponse(path, media_type=mime, headers=raw_headers(path.name, mime))

    @app.post("/api/sites/{site_id}/posts/publish")
    async def publish_post(site_id: str, body: Post) -> dict:
        return await aop(ops.publish_post, site_id, body.post)

    @app.post("/api/sites/{site_id}/posts/schedule")
    async def schedule_post(site_id: str, body: Schedule) -> dict:
        return await aop(ops.schedule_post, site_id, body.post, body.at)

    @app.post("/api/sites/{site_id}/posts/unpublish")
    async def unpublish_post(site_id: str, body: Post) -> dict:
        return await aop(ops.unpublish_post, site_id, body.post)

    @app.post("/api/sites/{site_id}/posts/move")
    async def move_post(site_id: str, body: MovePost) -> dict:
        return await aop(ops.move_post, site_id, body.post, body.to)
