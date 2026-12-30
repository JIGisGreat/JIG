"""A deleted local address book's contacts, kept in memory until the engine stops, so undoing its
deletion brings back every one as it was, its history too, however many they are
(docs/communication/contacts.md#address-books). Only what JIG itself deleted comes back this
way, so the limits an import has (`vcard.MOST_CARDS` and the rest) aren't passed round."""

from __future__ import annotations

import uuid
from typing import Any

from ..contacts import AddressBook
from .base import OperationsBase


class DeletedBookOps(OperationsBase):
    def _deleted_books(self) -> dict[str, list[dict[str, Any]]]:
        return self.__dict__.setdefault("_deleted_book_contacts", {})

    async def _keep_deleted(self, b: AddressBook) -> None:
        """A local book's contacts kept, before they're deleted with it: an account's come back
        from its server."""
        if b.kind != "local":
            return
        with self._db():
            rows = await self.contacts.of_book(b.id)
        self._deleted_books()[b.id] = rows

    async def _bring_back(self, b: AddressBook) -> int:
        """Put back the contacts kept of a deleted book made again with its id; how many."""
        rows = self._deleted_books().get(b.id)
        if not rows:
            return 0
        with self._db():
            # One whose id another contact has taken since is given one of its own.
            taken = await self.contacts.existing([r["ref"] for r in rows])
            back = [
                {
                    **{k: v for k, v in r.items() if k != "id"},
                    "ref": uuid.uuid4().hex if r["ref"] in taken else r["ref"],
                }
                for r in rows
            ]
            await self.contacts.put_many(back)
        del self._deleted_books()[b.id]  # only once they're back
        return len(back)
