"""A CardDAV contact too big to take in (`vcard.MOST_CARD`): left out of a sync, and a change
made in JIG to one whose server copy has grown past it waits, said in Info
(docs/communication/contacts.md#address-books)."""

from __future__ import annotations

from typing import Any

from ..accounts import caldav
from ..accounts.syncing import Adapter, Dav
from ..contacts import AddressBook, vcard
from .base import OperationsBase


class CardDavBigOps(OperationsBase):
    def _contact_too_big(self, b: AddressBook, href: str, size: str | None) -> None:
        """A contact on the server too big to take in (`vcard.MOST_CARD`), said in Info: left
        out, as one that can't be read is, and the rest synced. Without its `size`, it was past
        what an answer is read to."""
        name = href.rstrip("/").rsplit("/", 1)[-1]
        big = f"{size} MB" if size else f"over {vcard.megabytes(caldav.MOST_ANSWER)} MB"
        most = vcard.megabytes(vcard.MOST_CARD)
        self.log.warning(
            f"“{name}” in the address book “{b.name}” is {big}, more than the {most} MB a "
            "contact can be, so it wasn't taken in",
            source="jig",
            address_book={"id": b.id, "name": b.name},
        )

    async def _too_big_there(self, server: Adapter, url: str, href: str) -> bool:
        """Whether the server's copy of a contact is past what JIG takes in (`vcard.MOST_CARD`),
        so it can't be kept in place of JIG's."""
        fetched = await server.fetch(url, [href])
        if isinstance(server, Dav) and href in server.too_big:
            return True
        return href in fetched and vcard.size(fetched[href][1]) > vcard.MOST_CARD

    def _say_too_big_to_change(self, b: AddressBook, row: dict[str, Any]) -> None:
        """Said once for each change that waits because the server's copy is too big."""
        said: set = self.__dict__.setdefault("_too_big_said", set())
        if (key := (b.id, row["ref"], row.get("updated"))) in said:
            return
        said.add(key)
        self.log.warning(
            f"“{row['data']['name'] or 'A contact'}” in “{b.name}” is too big to take in on the "
            "server, so neither copy was changed: your change is kept in JIG, not synced",
            notify=True,
            address_book={"id": b.id, "name": b.name},
        )

    def _say_too_big_to_delete(self, b: AddressBook, name: str) -> None:
        self.log.warning(
            f"“{name or 'A contact'}” in “{b.name}” changed on the server too, to a copy too big "
            "to take in, so it wasn't deleted there, only in JIG: delete it on the server too, or "
            "make it smaller there to have it back",
            notify=True,
            address_book={"id": b.id, "name": b.name},
        )
