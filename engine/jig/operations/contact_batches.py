"""Many contacts at once: deleted, moved to an address book, or put back as they were
(docs/communication/contacts.md#operations-and-nodes), written a batch at a time rather than one
call each."""

from __future__ import annotations

import time as clock
from typing import Any

from ..change_history import entry
from ..contacts import AddressBook, CardError
from ..contacts.records import content
from ..messages import Message, msg
from .base import Cause, Invalid
from .contacts import ContactOps


def _was(row: dict[str, Any]) -> dict[str, str]:
    """What Restore Contacts puts a contact back from."""
    return {"id": row["ref"], "address_book": row["book"], "vcf": row["vcf"]}


class ContactBatchOps(ContactOps):
    async def _chosen_contacts(self, contacts: Any) -> list[dict[str, Any]]:
        """These contacts' records; those not found left out."""
        ids = list(dict.fromkeys(str(c).strip() for c in contacts or [] if str(c).strip()))
        with self._db():
            return await self.contacts.of_refs(ids) if ids else []

    def _changed_books(self, books: Any, cause: Cause | None, action: str) -> None:
        for book in dict.fromkeys(books):
            self._contacts_changed(book, cause, action)

    async def delete_contacts(self, contacts: Any, cause: Cause | None = None) -> dict[str, Any]:
        """Delete contacts by their ids, those already gone passed over. Returns `previous`:
        each one's id, address book and vCard, which Restore Contacts takes."""
        rows = await self._chosen_contacts(contacts)
        for book in dict.fromkeys(r["book"] for r in rows):
            self._writable_book(self._address_book(book))
        with self._db():
            await self.contacts.delete_many([r["ref"] for r in rows])
        self._delete_contacts_on_server(rows)
        self._changed_books((r["book"] for r in rows), cause, "deleted")
        if rows:
            self._done(f"Deleted {len(rows)} contacts", cause)
        return {"previous": [_was(r) for r in rows]}

    async def move_contacts(
        self, contacts: Any, address_book: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Move contacts to an address book, those in it already passed over. Returns
        `previous`: each moved one's id, address book and vCard before."""
        dest = self._writable_book(self._address_book(address_book))
        rows = [r for r in await self._chosen_contacts(contacts) if r["book"] != dest.id]
        moved = []
        for row in rows:
            b = self._writable_book(self._address_book(row["book"]))
            moved.append(self._rewritten(row, b, dest, {}, cause))
        await self._write_moved(rows, moved, dest, cause)
        if rows:
            self._done(f"Moved {len(rows)} contacts to “{dest.name}”", cause)
        return {"previous": [_was(r) for r in rows]}

    async def _write_moved(
        self,
        was: list[dict[str, Any]],
        new: list[dict[str, Any]],
        dest: AddressBook,
        cause: Cause | None,
    ) -> None:
        """Write `new`, all in `dest`, over `was`, and delete from their servers those that left
        an account's address book."""
        left = [o for o, n in zip(was, new, strict=True) if o["book"] != n["book"]]
        self._delete_contacts_on_server(left)
        written = [
            self._contact_outgoing(dest, n, o if o["book"] == n["book"] else None)
            for o, n in zip(was, new, strict=True)
        ]
        with self._db():
            await self.contacts.put_many(written)
        self._changed_books((r["book"] for r in left), cause, "deleted")
        if written:
            self._changed_books([dest.id], cause, "updated")

    async def restore_contacts(self, previous: Any, cause: Cause | None = None) -> dict[str, Any]:
        """Put contacts back as they were, from the `previous` of Delete Contacts or Move
        Contacts: one deleted is made again with its id, one there gets its vCard and address
        book back. Returns how many changed."""
        try:
            wanted = {
                str(p["id"]): (str(p["address_book"]), str(p["vcf"]).strip())
                for p in previous or []
            }
        except (KeyError, TypeError) as e:
            raise Invalid("previous is a list, each with id, address_book and vcf") from e
        there = {r["ref"]: r for r in await self._chosen_contacts(wanted)}
        by = self._by(cause)
        # By address book: what's written over what.
        changed: dict[str, tuple[list, list]] = {}
        made: list[dict[str, Any]] = []
        for ref, (book, vcf) in wanted.items():
            dest = self._writable_book(self._address_book(book))
            row = there.get(ref)
            if row is None:
                try:
                    new = content(vcf, ref, dest.id, by=by)
                except CardError as e:
                    raise Invalid(str(e)) from e
                new["history"] = [entry(clock.time(), by, Message(msg("Put back")))]
                self._put_back_contact_on_server(self._address_book(book), new)
                made.append(self._contact_outgoing(dest, new, None))
            elif row["book"] != dest.id or row["vcf"].strip() != vcf:
                b = self._writable_book(self._address_book(row["book"]))
                was, new_rows = changed.setdefault(dest.id, ([], []))
                was.append(row)
                new_rows.append(self._rewritten(row, b, dest, {"vcf": vcf}, cause))
        with self._db():
            await self.contacts.put_many(made)
        self._changed_books((r["book"] for r in made), cause, "created")
        for book, (was, new_rows) in changed.items():
            await self._write_moved(was, new_rows, self._address_book(book), cause)
        n = len(made) + sum(len(was) for was, _ in changed.values())
        if n:
            self._done(f"Put back {n} contacts", cause)
        return {"changed": n}
