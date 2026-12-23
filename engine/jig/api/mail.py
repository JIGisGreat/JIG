"""Endpoints: accounts' mail folders and messages
(docs/communication/mail/changing-and-sending.md#operations-and-nodes). Thin adapters over
`Operations`."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Query
from fastapi.responses import Response
from pydantic import BaseModel

from ..mail.page import page_headers, served
from .common import Engine, aop


class MailSync(BaseModel):
    account: str = ""
    folder: str = ""


class FolderMade(BaseModel):
    account: str
    name: str
    parent: str = ""


class FolderRenamed(BaseModel):
    account: str
    folder: str
    name: str


class FolderDeleted(BaseModel):
    account: str
    folder: str


class MessagesChanged(BaseModel):
    messages: list[str] = []
    read: bool | None = None
    flagged: bool | None = None
    folder: str = ""
    previous: list[dict[str, Any]] | None = None


class MessagesDeleted(BaseModel):
    messages: list[str]


class AttachmentsSaved(BaseModel):
    folder: str = ""
    names: list[str] = []
    if_exists: str = "overwrite"
    padding: int = 3
    delimiter: str = "."


class Outgoing(BaseModel):
    account: str = ""
    to: list[Any] | str = []
    cc: list[Any] | str = []
    bcc: list[Any] | str = []
    subject: str = ""
    text: str = ""
    html: str = ""
    attachments: list[str] = []
    reply_to: str = ""
    reply_all: bool = False
    quote: bool = True
    forward: str = ""
    forward_as: str = "attachment"
    draft: str = ""
    drop_attachments: list[str] = []


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    @app.get("/api/mail-folders")
    async def list_mail_folders(account: str = "") -> dict:
        return {"folders": await aop(ops.list_folders, account)}

    @app.post("/api/mail-folders")
    async def create_mail_folder(body: FolderMade) -> dict:
        return await aop(ops.create_folder, body.account, body.name, body.parent)

    @app.post("/api/mail-folders/rename")
    async def rename_mail_folder(body: FolderRenamed) -> dict:
        return await aop(ops.rename_folder, body.account, body.folder, body.name)

    @app.post("/api/mail-folders/delete")
    async def delete_mail_folder(body: FolderDeleted) -> dict:
        return await aop(ops.delete_folder, body.account, body.folder)

    @app.post("/api/mail-folders/sync")
    async def sync_mail(body: MailSync) -> dict:
        return await aop(ops.sync_mail, body.account, body.folder)

    @app.get("/api/mail")
    async def find_messages(
        accounts: str = "",
        folder: str = "",
        sender: str = Query("", alias="from"),
        to: str = "",
        subject: str = "",
        text: str = "",
        unread: bool = False,
        flagged: bool = False,
        attachments: bool = False,
        since: str = "",
        before: str = "",
        limit: int = 50,
        thread: str = "",
        address: str = "",
    ) -> dict:
        found = await aop(
            ops.find_messages,
            accounts,
            folder,
            sender,
            to,
            subject,
            text,
            unread,
            flagged,
            attachments,
            since,
            before,
            limit,
            thread,
            address,
        )
        return {"messages": found}

    @app.get("/api/mail/{message_id}")
    async def get_message(message_id: str, html: bool = False) -> dict:
        return await aop(ops.get_message, message_id, html)

    # A message's HTML as a page for the Mail editor's frame, where nothing in it can run and
    # pictures from the web load only with `pictures`
    # (docs/architecture/deployment/access.md#access).
    @app.get("/api/mail/{message_id}/page")
    async def message_page(message_id: str, pictures: bool = False) -> Response:
        markup = await aop(ops.message_page, message_id)
        return Response(
            served(markup, pictures),
            media_type="text/html; charset=utf-8",
            headers=page_headers(pictures),
        )

    @app.post("/api/mail/update")
    async def update_messages(body: MessagesChanged) -> dict:
        return await aop(
            ops.update_messages, body.messages, body.read, body.flagged, body.folder, body.previous
        )

    @app.post("/api/mail/delete")
    async def delete_messages(body: MessagesDeleted) -> dict:
        return await aop(ops.delete_messages, body.messages)

    @app.post("/api/mail/{message_id}/attachments")
    async def save_attachments(message_id: str, body: AttachmentsSaved) -> dict:
        written = await aop(
            ops.save_attachments,
            message_id,
            body.folder,
            body.names,
            body.if_exists,
            body.padding,
            body.delimiter,
        )
        return {"paths": written}

    @app.post("/api/mail/send")
    async def send_mail(body: Outgoing) -> dict:
        return await aop(ops.send_mail, **body.model_dump())

    @app.post("/api/mail/draft")
    async def save_draft(body: Outgoing) -> dict:
        return await aop(ops.save_draft, **body.model_dump())
