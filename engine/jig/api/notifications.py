"""Endpoints: the tray's notifications (docs/editors/window/tray.md), a workflow's own
(docs/architecture/operations/window.md#notify), its sounds (#play-sound) and Media's (#play-media).
Thin adapters over `Operations`."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel

from .common import Engine, aop, op


class Dismissal(BaseModel):
    # None for every one listed.
    ids: list[str] | None = None


class Notice(BaseModel):
    title: str
    text: str = ""
    icon: str = ""
    # What clicking it shows, as Show takes it: a key or a path, or an editor type.
    show: str = ""
    editor: str = ""
    toast_only: bool = False
    # Its sound: empty for a notification's, "none", or one of the window's.
    sound: str = ""


class Played(BaseModel):
    sound: str


class MediaPlayed(BaseModel):
    # A recipe or a path, as `/api/media/playback` takes it.
    media: Any


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    @app.get("/api/notifications")
    async def notifications() -> list:
        return await aop(ops.list_notifications)

    @app.post("/api/notifications")
    async def notify(body: Notice) -> dict:
        return await aop(
            ops.notify,
            body.title,
            body.text,
            body.icon,
            body.show,
            body.editor,
            body.toast_only,
            sound=body.sound,
        )

    @app.post("/api/sounds/play")
    async def play_sound(body: Played) -> dict:
        return op(ops.play_sound, body.sound)

    @app.post("/api/media/play")
    async def play_media(body: MediaPlayed) -> dict:
        return await aop(ops.play_media, body.media)

    @app.post("/api/notifications/dismiss")
    async def dismiss_notifications(body: Dismissal) -> dict:
        return await aop(ops.dismiss_notifications, body.ids)
