"""Address books in a backup (docs/library/sharing/importing.md#what-only-a-backup-carries): each
address book's settings with its contacts' records, their vCard, who made them and their history, a
file each under `contacts/`, as calendars go (`calendar_backups.py`)."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import ValidationError

from .. import sharing
from ..calendar.calendars import message, new_id
from ..contacts import AddressBook, CardError
from ..contacts.records import content
from .base import Invalid, OperationsBase

# What a backed-up contact's record keeps besides what's worked out from its vCard.
KEPT = ("href", "etag", "pending")


class ContactBackupOps(OperationsBase):
    async def _backup_contacts(self) -> dict[str, Any] | None:
        """Every address book for a backup, by id: its settings and its contacts' records."""
        out: dict[str, Any] = {}
        with self._db():
            for b in self.address_books.ordered():
                rows = await self.contacts.of_book(b.id)
                kept = [{k: v for k, v in r.items() if k != "id"} for r in rows]
                out[b.id] = {"address_book": b.dump(), "contacts": kept}
        return out or None

    def _address_books_here(self, docs: dict[str, Any] | None) -> int:
        return sum(1 for bid in docs or {} if bid in self.address_books.items)

    async def _restore_contacts(
        self, docs: dict[str, Any], conflict: str, renames: sharing.Renames
    ) -> list[dict[str, str]]:
        """Put a backup's address books back, as calendars are: one here replaced, skipped or
        made again under a new id (Keep Both); a contact whose id another address book's has
        gets one of its own. Everything is read before anything is written."""
        del renames  # contacts have no links to follow
        ready: list[tuple[AddressBook, list[dict[str, Any]]]] = []
        for bid, doc in docs.items():
            if not isinstance(doc, dict) or not isinstance(doc.get("address_book"), dict):
                raise Invalid("The address book “{bid}” can't be read: it has no settings", bid=bid)
            here = bid in self.address_books.items
            if here and conflict == "skip":
                continue
            new = new_id() if here and conflict == "keep_both" else bid
            try:
                b = AddressBook.model_validate({**doc["address_book"], "id": new})
            except ValidationError as e:
                raise Invalid(
                    "The address book “{bid}” can't be read: {message}", bid=bid, message=message(e)
                ) from e
            rows = [_backed_up(b, r) for r in doc.get("contacts") or []]
            ready.append((b, rows))
        with self._db():
            for b, rows in ready:
                if b.id in self.address_books.items:
                    await self.contacts.delete_book(b.id)
                taken = await self.contacts.existing([r["ref"] for r in rows])
                for r in rows:
                    if r["ref"] in taken:
                        r["ref"] = uuid.uuid4().hex
                await self.contacts.put_many(rows)
                self.address_books.save(b)
                self._changed("address_books", id=b.id, action="updated")
                self._contacts_changed(b.id, None, "imported")
        return [{"id": b.id, "name": b.name} for b, _ in ready]


def _backed_up(b: AddressBook, r: Any) -> dict[str, Any]:
    """A backed-up contact's record, worked out again from its vCard, so one that doesn't read
    is refused."""
    try:
        if not isinstance(r, dict):
            raise ValueError("it isn't a contact's record")
        created = r.get("created")
        row = content(
            str(r["vcf"]),
            str(r["ref"]),
            b.id,
            history=r.get("history") if isinstance(r.get("history"), list) else None,
            by=r.get("by") if isinstance(r.get("by"), dict) else None,
            created=float(created) if isinstance(created, int | float) else None,
        )
    except (KeyError, CardError, ValueError) as e:
        raise Invalid("A contact in “{name}” can't be read: {error}", name=b.name, error=e) from e
    return {**row, **{k: r[k] for k in KEPT if k in r}}
