"""Endpoints: chats (docs/editors/chat/README.md). Thin adapters over `Operations`
(docs/architecture/operations/README.md)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..storage import PICTURE_TYPES
from .common import Engine, aop, op


class NewChat(BaseModel):
    agent: str = ""
    title: str = ""
    temporary: bool = False


class ChatPatch(BaseModel):
    title: str | None = None
    pinned: bool | None = None
    # False keeps a temporary chat.
    temporary: bool | None = None
    agent: str | None = None
    # A folder's id; null or empty for none.
    folder: str | None = None
    # A picture in the chat's folder; null or empty for its agent's.
    background: str | None = None
    # How it's shown: 0–100 %, and 0–40 px.
    background_dim: int | None = None
    background_blur: int | None = None
    # A branch to show (docs/ai/context.md#branches).
    branch: str | None = None
    # The key of the project its turns run in; null or empty for none
    # (docs/library/projects.md#runs-carry-their-project).
    project: str | None = None


class ChatWidget(BaseModel):
    # A saved widget's key, or a layout document of its own (docs/editors/chat/widgets.md).
    widget: str = ""
    layout: dict | None = None
    params: dict | None = None


class WidgetRun(BaseModel):
    # What the data source's bindings give, by Group Input socket id.
    inputs: dict[str, Any] = Field(default_factory=dict)
    # By hand (an interactive run), or by its update mode (a background one).
    manual: bool = True
    # Its inputs given a password's value, kept out of the run's records and the log.
    secret: list[str] = Field(default_factory=list)
    # For a widget shown inside it: the Widget components down to it.
    path: list[str] = Field(default_factory=list)
    # The user's Run of what it waited for, named (docs/editors/chat/widgets.md#what-a-widget-runs).
    asked: bool = False


class WidgetAnswer(BaseModel):
    # The widget's event that sends it, by id.
    event: str
    # Its outputs' values, by id.
    values: dict[str, Any] = Field(default_factory=dict)
    # Its controls' values, by scope ("" its own), so it shows what was sent.
    controls: dict[str, Any] = Field(default_factory=dict)
    # An earlier answer this is a new version of.
    edit: str | None = None


class ChatPicture(BaseModel):
    # A picture file to copy into the chat's folder; null removes it.
    path: str | None = None


class ChatFolderNew(BaseModel):
    name: str = ""
    parent: str = ""
    # Bring a deleted folder back with its id (undo).
    id: str | None = None


class ChatFolderPatch(BaseModel):
    name: str | None = None
    # A folder's id; null or empty for the top.
    parent: str | None = None


class ChatMessage(BaseModel):
    """A message the user sends (its agent answers), or one added as it is (`role`)."""

    text: str = ""
    # Replace this message and what followed it.
    edit: str | None = None
    # Its pictures, image references (POST /api/images gives one for a picture from here).
    images: list[str] = []
    # The files attached to it, paths (PUT /api/files/raw writes one from here).
    files: list[str] = []


class ChatNote(BaseModel):
    role: str = "assistant"
    content: str = ""


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    # Async: chats live in the database, and a message starts a run on the event loop.

    @app.get("/api/chats")
    async def list_chats(
        search: str = "",
        pinned: bool = False,
        agent: str = "",
        temporary: bool = False,
        limit: int = 100,
        start: int = 0,
    ) -> dict:
        return await aop(ops.list_chats, search, pinned, agent, temporary, limit, start)

    @app.get("/api/chats/search")
    async def search_chat_history(
        query: str,
        by: str = "words",
        chat: str = "",
        agent: str = "",
        limit: int = 5,
        around: int = 1,
        within: float = 0.0,
        download: bool = True,
    ) -> dict:
        return await aop(
            ops.search_chat_history, query, by, chat, agent, limit, around, within, download
        )

    @app.get("/api/chats/{chat_id}")
    async def get_chat(chat_id: str, limit: int = 200, before: int | None = None) -> dict:
        return await aop(ops.get_chat, chat_id, True, limit, before)

    @app.get("/api/chats/{chat_id}/markdown")
    async def chat_markdown(chat_id: str) -> dict:
        return {"text": await aop(ops.chat_markdown, chat_id)}

    @app.post("/api/chats")
    async def new_chat(body: NewChat) -> dict:
        return await aop(ops.new_chat, body.agent, body.title, body.temporary)

    @app.patch("/api/chats/{chat_id}")
    async def update_chat(chat_id: str, body: ChatPatch) -> dict:
        return await aop(ops.update_chat, chat_id, body.model_dump(exclude_unset=True))

    @app.delete("/api/chats/{chat_id}")
    async def delete_chat(chat_id: str) -> dict:
        return await aop(ops.delete_chat, chat_id)

    @app.put("/api/chats/{chat_id}/picture")
    async def set_chat_picture(chat_id: str, body: ChatPicture) -> dict:
        return await aop(ops.set_chat_picture, chat_id, body.path)

    @app.get("/api/chats/{chat_id}/pictures/{name}")
    def chat_picture(chat_id: str, name: str) -> Response:
        path = op(ops.chat_picture, chat_id, name)
        return Response(
            path.read_bytes(),
            media_type=PICTURE_TYPES.get(path.suffix.lower(), "application/octet-stream"),
            headers={"cache-control": "private, max-age=31536000, immutable"},
        )

    @app.get("/api/chat-folders")
    async def list_chat_folders() -> dict:
        return await aop(ops.list_chat_folders)

    @app.post("/api/chat-folders")
    async def create_chat_folder(body: ChatFolderNew) -> dict:
        return await aop(ops.create_chat_folder, body.name, body.parent, None, body.id)

    @app.patch("/api/chat-folders/{folder_id}")
    async def update_chat_folder(folder_id: str, body: ChatFolderPatch) -> dict:
        return await aop(ops.update_chat_folder, folder_id, body.model_dump(exclude_unset=True))

    @app.delete("/api/chat-folders/{folder_id}")
    async def delete_chat_folder(folder_id: str) -> dict:
        return await aop(ops.delete_chat_folder, folder_id)

    @app.post("/api/chats/{chat_id}/send")
    async def send_message(chat_id: str, body: ChatMessage) -> dict:
        return await aop(
            ops.send_message, chat_id, body.text, body.edit, images=body.images, files=body.files
        )

    @app.post("/api/chats/{chat_id}/messages")
    async def append_to_chat(chat_id: str, body: ChatNote) -> dict:
        return await aop(ops.append_to_chat, chat_id, body.role, body.content)

    @app.post("/api/chats/{chat_id}/widgets")
    async def show_widget_in_chat(chat_id: str, body: ChatWidget) -> dict:
        return await aop(ops.show_widget_in_chat, chat_id, body.widget, body.layout, body.params)

    @app.post("/api/chats/{chat_id}/messages/{message_id}/widgets/{widget_id}/sources/{source}/run")
    async def run_chat_widget_source(
        chat_id: str, message_id: str, widget_id: str, source: str, body: WidgetRun
    ) -> dict:
        """A data source of a widget in a message (docs/editors/chat/widgets.md): its run, or
        none and what it waits for the user to run."""
        return await aop(
            ops.run_chat_widget_source,
            chat_id,
            message_id,
            widget_id,
            source,
            body.inputs,
            body.manual,
            body.secret,
            body.path,
            body.asked,
        )

    @app.post("/api/chats/{chat_id}/messages/{message_id}/widgets/{widget_id}/answer")
    async def answer_chat_widget(
        chat_id: str, message_id: str, widget_id: str, body: WidgetAnswer
    ) -> dict:
        """The user's answer to a widget in a message (docs/editors/chat/widgets.md#answering), sent
        as their next message: what Send does."""
        return await aop(
            ops.answer_chat_widget,
            chat_id,
            message_id,
            widget_id,
            body.event,
            body.values,
            body.controls,
            body.edit,
        )

    @app.post("/api/chats/{chat_id}/messages/{message_id}/widgets/{widget_id}/keep")
    async def keep_chat_widget(chat_id: str, message_id: str, widget_id: str) -> dict:
        """Keep as Widget (docs/editors/chat/widgets.md#keeping-one): a widget an agent made for the
        chat, made a layout of the user's."""
        return await aop(ops.keep_chat_widget, chat_id, message_id, widget_id)

    @app.post("/api/chats/{chat_id}/regenerate")
    async def regenerate_reply(chat_id: str) -> dict:
        return await aop(ops.regenerate_reply, chat_id)

    @app.post("/api/chats/{chat_id}/stop")
    def stop_chat(chat_id: str) -> dict:
        return {"ok": ops.stop_chat(chat_id)}
