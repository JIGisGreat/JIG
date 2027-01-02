"""Address books: local and accounts' ones (docs/communication/contacts.md). Their contacts'
operations are `contacts.py`'s, vCard files' are `contact_files.py`'s, and syncing an account's
address book is `carddav.py`'s."""

from __future__ import annotations

import contextlib
import time
from functools import cached_property
from typing import Any

from pydantic import ValidationError

from ..calendar.calendars import message
from ..contacts import KINDS, AddressBook, AddressBookStore, ContactStore
from .base import Cause, Invalid, NotFound, Unsent, describe, user
from .deleted_kept import DeletedKeptOps
from .errors import BOOK_GONE, BOOK_TAKEN, UNSENT, ForGood

# What an address book's settings may be changed to; its kind and address stay.
CHANGEABLE = ("name", "colour", "icon", "refresh")


class AddressBookOps(DeletedKeptOps):
    # ── The stores ───────────────────────────────────────────────────────────

    @cached_property
    def address_books(self) -> AddressBookStore:
        return AddressBookStore(self.paths.contacts)

    @cached_property
    def contacts(self) -> ContactStore:
        return ContactStore(self.database)

    # ── Address books (docs/communication/contacts.md#address-books) ─────────

    def _address_book(self, ref: str | None) -> AddressBook:
        """An address book by id, key or name."""
        found = self.address_books.find(str(ref or ""))
        if found is None:
            why = self.address_books.broken.get(str(ref or "").strip())
            raise NotFound(
                f"address book {ref!r} can't be read: {why}" if why else f"no address book {ref!r}"
            )
        return found

    def _default_address_book(self, cause: Cause | None) -> AddressBook:
        """Where a contact goes when no address book is named: the first local one, made if
        there's none."""
        found = next((b for b in self.address_books.ordered() if b.kind == "local"), None)
        if found is not None:
            return found
        made = AddressBook(name="Contacts", colour=self.address_books.next_colour())
        self.address_books.save(made)
        self._book_changed(made, f"Created the address book “{made.name}”", cause, "created")
        return made

    def _book_model(self, data: dict[str, Any]) -> AddressBook:
        try:
            return AddressBook.model_validate(data)
        except ValidationError as e:
            raise Invalid(message(e)) from e

    def book_info(
        self, b: AddressBook, counts: dict[str, int], groups: dict[str, dict[str, int]]
    ) -> dict[str, Any]:
        out = {**b.dump(), "key": b.key, "label": KINDS[b.kind], "read_only": b.read_only}
        out["contacts"] = counts.get(b.id, 0)
        out["groups"] = [
            {"name": g, "contacts": n} for g, n in sorted(groups.get(b.id, {}).items())
        ]
        if b.kind == "account":
            a = next((a for a in self.accounts.items if a.id == b.account), None)
            out["account_name"] = a.name if a else b.account
            out["unsent"] = len(b.deleted)
        out.pop("deleted", None)
        out.pop("sync_token", None)
        out.pop("too_big", None)
        return out

    async def _book_counts(self) -> tuple[dict[str, int], dict[str, dict[str, int]]]:
        with self._db():
            return await self.contacts.counted()

    async def list_address_books(self) -> list[dict[str, Any]]:
        """Every address book, local ones first, each by name, with how many contacts it has
        and its groups."""
        counts, groups = await self._book_counts()
        return [self.book_info(b, counts, groups) for b in self.address_books.ordered()]

    async def get_address_book(self, ref: str) -> dict[str, Any]:
        b = self._address_book(ref)
        counts, groups = await self._book_counts()
        return self.book_info(b, counts, groups)

    def _book_changed(
        self, b: AddressBook, text: str, cause: Cause | None, action: str, **fields: Any
    ) -> None:
        self._done(text, cause, address_book={"id": b.id, "name": b.name})
        self._changed("address_books", id=b.id, action=action, by=describe(cause or user()))

    def _contacts_changed(self, book: str, cause: Cause | None, action: str, **f: Any) -> None:
        if action != "synced":
            self._send_book_soon(book)
        self._changed(
            "contacts", address_book=book, action=action, by=describe(cause or user()), **f
        )

    async def create_address_book(
        self, data: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """A new address book: local, or one of an account's (`account` and its `url` on the
        server), synced first so one that can't be read isn't added. An `id` brings one back
        with it (undo); with `kept`, how many contacts its deletion said went, a local one is
        refused when the copy of them is gone."""
        data = {k: v for k, v in data.items() if v is not None}
        kept = data.pop("kept", 0)
        if data.get("id") and self.address_books.find(str(data["id"])) is not None:
            raise ForGood(BOOK_TAKEN, name=data.get("name") or data["id"])
        b = self._book_model({"colour": self.address_books.next_colour(), **data})
        if b.kind == "account":
            b = self._account_book(b)
            self.address_books.save(b)
            try:
                await self._sync_address_book(b.id, cause)
            except Invalid:
                self.address_books.delete(b.id)
                with self._db():
                    await self.contacts.delete_book(b.id)
                raise
            b = self.address_books.items[b.id]
        else:
            # Checked first, so no empty address book is left in its place.
            if kept and not await self._kept_rows(b.key):
                raise ForGood(BOOK_GONE, name=b.name)
            self.address_books.save(b)
            if await self._bring_back(b.key, self.contacts):
                self._contacts_changed(b.id, cause, "imported")
        self._book_changed(b, f"Created the address book “{b.name}”", cause, "created")
        self._join_made(cause, keys=[b.key])
        return await self.get_address_book(b.id)

    def _account_book(self, b: AddressBook) -> AddressBook:
        """An account's address book to add: its account's, at an address on its server, not
        there already; shown again if it was left out."""
        a = next((a for a in self.accounts.items if a.id == b.account), None)
        if a is None:
            raise Invalid(
                "no account {account}: an account's address book names its account",
                account=repr(b.account),
            )
        if not b.url:
            raise Invalid("an account's address book needs its address on the server (url)")
        if any(x.account == a.id and x.url == b.url for x in self.address_books.items.values()):
            raise Invalid(
                "“{name}”'s address book at {url} is in JIG already", name=a.name, url=b.url
            )
        if any(x.get("url") == b.url and x.get("what") == "contacts" for x in a.left_out):
            self.accounts.leave_out(a.id, b.url, b.name, out=False, what="contacts")
            self._changed("accounts", id=a.id)
        fresh = {"deleted": [], "too_big": {}, "sync_token": None, "fetched": None}
        return b.model_copy(update=fresh)

    async def update_address_book(
        self, ref: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Change an address book's name, colour, icon, or how often an account's is synced."""
        b = self._address_book(ref)
        unknown = set(changes) - set(CHANGEABLE)
        if unknown:
            raise Invalid(
                "an address book has no {list} to change", list=", ".join(sorted(unknown))
            )
        new = self._book_model({**b.dump(), **changes, "updated": time.time()})
        self.address_books.save(new)
        self._book_changed(new, f"Changed the address book “{new.name}”", cause, "updated")
        return await self.get_address_book(new.id)

    async def delete_address_book(
        self, ref: str, cause: Cause | None = None, discard: bool = False
    ) -> dict[str, Any]:
        """Delete an address book and its contacts. An account's is only left out of JIG, kept
        on its server, and isn't added again: its changes are sent first, and if they can't be,
        it's refused (`Unsent`) unless `discard`. Returns it, with how many contacts went."""
        b = self._address_book(ref)
        if b.kind == "account" and not discard and await self._book_unsent(b.id):
            try:
                await self._sync_address_book(b.id, cause)
            except Invalid as e:
                n = await self._book_unsent(b.id)
                raise Unsent(UNSENT, n, name=b.name, error=e) from e
        info = await self.get_address_book(b.id)
        if b.kind == "account" and b.account and b.url:
            with contextlib.suppress(LookupError):
                self.accounts.leave_out(b.account, b.url, b.name, what="contacts")
                self._changed("accounts", id=b.account)
        kept: list[dict[str, Any]] = []
        with self._db():
            n = await self.contacts.delete_book(b.id, kept)
        if b.kind == "local":  # an account's come back from its server
            self._keep_deleted(b.key, kept)
        self.address_books.delete(b.id)
        contacts = f"{n} contact{'s' if n != 1 else ''}"
        done = f"Deleted the address book “{b.name}” and its {contacts}"
        self._book_changed(b, done, cause, "deleted")
        self._contacts_changed(b.id, cause, "deleted")
        self._forget(b.key, cause=cause)
        return {**info, "contacts": n}

    async def _book_unsent(self, book: str) -> int:
        """How many of an account's address book's changes are still to send."""
        with self._db():
            return len(self._address_book(book).deleted) + len(await self.contacts.pending(book))

    async def sync_address_book(self, ref: str, cause: Cause | None = None) -> dict[str, Any]:
        """Sync an account's address book both ways. Returns how many contacts were sent, added,
        changed and removed, and how many conflicts kept the server's copy."""
        b = self._address_book(ref)
        if b.kind == "local":
            raise Invalid("“{name}” is kept only in JIG, so there's nothing to sync", name=b.name)
        return {"address_book": b.id, **await self._sync_address_book(b.id, cause)}
