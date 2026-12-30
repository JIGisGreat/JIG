"""A deleted local address book's contacts, or a local calendar's events, kept in memory until the
engine stops, so undoing its deletion brings back every one as it was, its history and links
too, however many they are (docs/communication/contacts.md#operations-and-nodes,
docs/communication/calendar.md#operations-and-nodes). Only what JIG itself deleted comes back this
way, so the limits an import has (`vcard.MOST_CARDS`, `ical.MOST_EVENTS` and the rest) aren't
passed round."""

from __future__ import annotations

import uuid
from typing import Any, Protocol

from .base import OperationsBase


class Records(Protocol):
    """A store of records by `ref`: the contacts', the events'."""

    async def existing(self, refs: list[str]) -> set[str]: ...

    async def put_many(
        self, rows: list[dict[str, Any]], read: dict[str, Any] | None = None
    ) -> set[str]: ...


class DeletedKeptOps(OperationsBase):
    def _deleted_kept(self) -> dict[str, list[dict[str, Any]]]:
        """The records kept, by the key of what held them (`addressbook:<id>`, `calendar:<id>`)."""
        return self.__dict__.setdefault("_deleted_records", {})

    def _keep_deleted(self, key: str, rows: list[dict[str, Any]]) -> None:
        """What held `rows` is about to be deleted with them: keep them."""
        self._deleted_kept()[key] = rows

    async def _bring_back(self, key: str, store: Records) -> int:
        """Put back the records kept of a deletion, what held them made again with its id; how
        many."""
        rows = self._deleted_kept().get(key)
        if not rows:
            return 0
        with self._db():
            # One whose id another has taken since is given one of its own.
            taken = await store.existing([r["ref"] for r in rows])
            back = [
                {
                    **{k: v for k, v in r.items() if k != "id"},
                    "ref": uuid.uuid4().hex if r["ref"] in taken else r["ref"],
                }
                for r in rows
            ]
            await store.put_many(back)
        del self._deleted_kept()[key]  # only once they're back
        return len(back)
