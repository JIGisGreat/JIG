"""Endpoints: address books and their contacts (docs/communication/contacts.md). Thin adapters
over `Operations`."""

from __future__ import annotations

import base64
import binascii
import re
from typing import Annotated, Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel, Field

from ..operations.contacts import MOST_BY_ID
from .calendars import CalendarExport, CalendarImport
from .common import Engine, aop
from .files import SAFE_IMAGES


class ContactsImport(CalendarImport):
    """A file's path, or the vCard text itself (an upload read by the editor)."""


class ContactsExport(CalendarExport):
    pass


class ChosenExport(CalendarExport):
    """Some contacts, by their ids, wherever they are."""

    contacts: list[str]


class Chosen(BaseModel):
    """Contacts to delete together, by their ids."""

    contacts: list[str] = Field(max_length=MOST_BY_ID)


class Moving(Chosen):
    address_book: str


class Restoring(BaseModel):
    previous: list[dict[str, str]] = Field(max_length=MOST_BY_ID)


class Grouping(BaseModel):
    contacts: list[str] = []
    add: str = ""
    remove: str = ""
    previous: list[dict[str, Any]] | None = None


class GroupRename(BaseModel):
    group: str
    name: str = ""
    address_books: list[str] = []


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    @app.get("/api/address-books")
    async def list_address_books() -> dict:
        return {"address_books": await aop(ops.list_address_books)}

    @app.post("/api/address-books")
    async def create_address_book(body: dict[str, Any]) -> dict:
        return await aop(ops.create_address_book, body)

    @app.patch("/api/address-books/{book_id}")
    async def update_address_book(book_id: str, changes: dict[str, Any]) -> dict:
        return await aop(ops.update_address_book, book_id, changes)

    @app.delete("/api/address-books/{book_id}")
    async def delete_address_book(book_id: str, discard: bool = False) -> dict:
        return await aop(ops.delete_address_book, book_id, discard=discard)

    @app.post("/api/address-books/{book_id}/sync")
    async def sync_address_book(book_id: str) -> dict:
        return await aop(ops.sync_address_book, book_id)

    @app.post("/api/address-books/{book_id}/import")
    async def import_contacts(book_id: str, body: ContactsImport) -> dict:
        return await aop(ops.import_contacts, book_id, body.path, body.text)

    @app.post("/api/address-books/{book_id}/export")
    async def export_contacts(book_id: str, body: ContactsExport) -> dict:
        path = await aop(
            ops.export_contacts,
            book_id,
            body.path,
            None,
            body.if_exists,
            body.padding,
            body.delimiter,
        )
        return {"path": path}

    @app.get("/api/address-books/{book_id}/vcf")
    async def address_book_vcf(book_id: str) -> Response:
        """The address book as a `.vcf` download."""
        book = await aop(ops.get_address_book, book_id)
        text = await aop(ops.contacts_text, book_id)
        name = "".join(ch if ch.isalnum() or ch in " -_" else " " for ch in book["name"]).strip()
        return Response(
            text,
            media_type="text/vcard",
            headers={"content-disposition": f'attachment; filename="{name or "contacts"}.vcf"'},
        )

    @app.post("/api/contacts/export")
    async def export_chosen_contacts(body: ChosenExport) -> dict:
        path = await aop(
            ops.export_contacts,
            "",
            body.path,
            None,
            body.if_exists,
            body.padding,
            body.delimiter,
            body.contacts,
        )
        return {"path": path}

    # Many contacts in one request: a browser refuses thousands of them made at once.
    @app.post("/api/contacts/delete")
    async def delete_contacts(body: Chosen) -> dict:
        return await aop(ops.delete_contacts, body.contacts)

    @app.post("/api/contacts/move")
    async def move_contacts(body: Moving) -> dict:
        return await aop(ops.move_contacts, body.contacts, body.address_book)

    @app.post("/api/contacts/restore")
    async def restore_contacts(body: Restoring) -> dict:
        return await aop(ops.restore_contacts, body.previous)

    @app.post("/api/contact-groups")
    async def group_contacts(body: Grouping) -> dict:
        return await aop(ops.group_contacts, body.contacts, body.add, body.remove, body.previous)

    @app.post("/api/contact-groups/rename")
    async def rename_group(body: GroupRename) -> dict:
        return await aop(ops.rename_group, body.group, body.name, body.address_books)

    @app.post("/api/contact-groups/delete")
    async def delete_group(body: GroupRename) -> dict:
        return await aop(ops.delete_group, body.group, body.address_books)

    @app.get("/api/contacts")
    async def find_contacts(
        search: str = "", group: str = "", address_books: str = "", limit: int = 0, offset: int = 0
    ) -> dict:
        found = await aop(ops.find_contacts, search, group, address_books, limit, offset)
        return {"contacts": found}

    # What the Contacts editor lists, in order, and the contacts it shows asked for by id
    # (docs/editors/contacts.md#at-scale).
    @app.get("/api/contact-order")
    async def contact_order(search: str = "", group: str = "", address_books: str = "") -> dict:
        return {"order": await aop(ops.contact_order, search, group, address_books)}

    @app.get("/api/contacts-by-id")
    async def contacts_by_id(ids: Annotated[list[str], Query()]) -> dict:
        return {"contacts": await aop(ops.contacts_by_id, ids)}

    @app.get("/api/contact-addresses")
    async def contact_addresses() -> dict:
        return {"addresses": await aop(ops.contact_addresses)}

    @app.post("/api/contacts")
    async def create_contact(body: dict[str, Any]) -> dict:
        return await aop(ops.create_contact, body)

    # A contact's photo, apart from its record: a picture the editor shows by its address. Only
    # a picture nothing in can run (not SVG, whose script would run with the session if the
    # address were opened), and sent as a file's bytes are (`files.raw_headers`).
    @app.get("/api/contact-photos/{contact_id:path}")
    async def contact_photo(contact_id: str) -> Response:
        photo = await aop(ops.contact_photo, contact_id)
        m = re.match(r"^data:(image/[\w.+-]+);base64,(.*)$", photo, re.DOTALL)
        if m:
            kind = m.group(1).lower()
            if kind not in SAFE_IMAGES:
                raise HTTPException(415, f"the contact's photo is {kind}, which isn't shown")
            try:
                data = base64.b64decode(m.group(2))
            except (binascii.Error, ValueError) as err:
                raise HTTPException(422, "the contact's photo can't be read") from err
            safe = {"x-content-type-options": "nosniff", "content-security-policy": "sandbox"}
            return Response(data, media_type=kind, headers=safe)
        if photo.startswith(("https://", "http://")):
            return RedirectResponse(photo)
        raise HTTPException(404, "the contact has no photo")

    # A contact's id is its UID where that will do, which may hold slashes.
    @app.get("/api/contacts/{contact_id:path}")
    async def get_contact(contact_id: str) -> dict:
        return await aop(ops.get_contact, contact_id)

    @app.patch("/api/contacts/{contact_id:path}")
    async def update_contact(contact_id: str, changes: dict[str, Any]) -> dict:
        return await aop(ops.update_contact, contact_id, changes)

    @app.delete("/api/contacts/{contact_id:path}")
    async def delete_contact(contact_id: str) -> dict:
        return await aop(ops.delete_contact, contact_id)
