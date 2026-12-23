"""Contacts' groups (docs/communication/contacts.md#contacts): vCard's CATEGORIES, so a group is
kept only by the contacts in it. Contacts added to one or taken out, and a group renamed or
deleted across an address book's contacts, each contact's vCard written over its own copy and
sent to its server as any change is."""

from __future__ import annotations

import time as clock
from typing import Any

from ..change_history import entry
from ..contacts import CardError, fields
from ..contacts.records import HISTORY_KEPT, content
from ..messages import Message
from .base import Cause, Invalid, NotFound, OperationsBase


def _name(group: Any) -> str:
    text = str(group or "").strip()
    if "," in text:
        raise Invalid(
            "a group's name has no commas, as vCard keeps them in a list: {text}", text=repr(text)
        )
    return text


def _ids(contacts: Any) -> list[str]:
    if isinstance(contacts, str):
        contacts = contacts.split(",")
    return list(dict.fromkeys(str(c).strip() for c in contacts or [] if str(c).strip()))


class ContactGroupOps(OperationsBase):
    async def _regroup(
        self,
        rows: list[dict[str, Any]],
        groups_of: Any,
        words: Message,
        cause: Cause | None,
    ) -> dict[str, Any]:
        """Each of `rows` given the groups `groups_of(row)` says, written where they changed.
        Returns how many changed and `previous`, each changed one's id and groups before."""
        by = self._by(cause)
        writes: list[dict[str, Any]] = []
        was: list[dict[str, Any]] = []
        for row in rows:
            b = self._writable_book(self._address_book(row["book"]))
            old = list(row["data"]["groups"])
            new = groups_of(row)
            if new == old:
                continue
            try:
                text = fields.written({"groups": new}, row["vcf"], row["uid"], b.version)
                made = content(
                    text,
                    row["ref"],
                    b.id,
                    history=row.get("history"),
                    by=row.get("by"),
                    created=row.get("created"),
                )
            except CardError as e:
                raise Invalid(str(e)) from e
            made["history"] = [entry(clock.time(), by, words), *made["history"]][:HISTORY_KEPT]
            writes.append(self._contact_outgoing(b, made, row))
            was.append({"id": row["ref"], "groups": old})
        with self._db():
            await self.contacts.put_many(writes)
        for book in dict.fromkeys(w["book"] for w in writes):
            self._contacts_changed(book, cause, "updated")
        if writes:
            self._done(f"{words}: {len(writes)} contacts", cause)
        return {"changed": len(writes), "previous": was}

    async def group_contacts(
        self,
        contacts: Any,
        add: str = "",
        remove: str = "",
        previous: list[dict[str, Any]] | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Add contacts to a group (`add`), take them out of one (`remove`), or both at once.
        `previous`, as this returns it, puts each one's groups back as they were (undo). Returns
        how many changed and `previous`: each changed contact's id and groups before."""
        wanted: dict[str, list[str]] = {}
        if previous:
            wanted = {str(p["id"]): [_name(g) for g in p.get("groups") or []] for p in previous}
            ids, words = list(wanted), Message("Put back the groups as they were")
        else:
            add, remove = _name(add), _name(remove)
            if not add and not remove:
                raise Invalid("give a group to add the contacts to, or one to take them out of")
            ids = _ids(contacts)
            if add and remove:
                words = Message("Moved from the group “{was}” to “{group}”", was=remove, group=add)
            elif add:
                words = Message("Added to the group “{group}”", group=add)
            else:
                words = Message("Taken out of the group “{group}”", group=remove)
        with self._db():
            rows = await self.contacts.of_refs(ids)
        if missing := set(ids) - {r["ref"] for r in rows}:
            raise NotFound("no contact {id}", id=repr(sorted(missing)[0]))

        def groups_of(row: dict[str, Any]) -> list[str]:
            if previous:
                return wanted[row["ref"]]
            out = [g for g in row["data"]["groups"] if g != remove]
            return out + [add] if add and add not in out else out

        return await self._regroup(rows, groups_of, words, cause)

    async def rename_group(
        self, group: str, name: str, address_books: Any = None, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Rename a group in every contact of these address books (all when empty) that's in it;
        into one of that name already, they join it. Returns as Group Contacts does."""
        group, name = _name(group), _name(name)
        if not group or not name:
            raise Invalid("give the group and its new name")
        with self._db():
            rows = await self.contacts.in_group(self._book_ids(address_books), group)

        def groups_of(row: dict[str, Any]) -> list[str]:
            out = [name if g == group else g for g in row["data"]["groups"]]
            return list(dict.fromkeys(out))

        return await self._regroup(
            rows,
            groups_of,
            Message("Group “{group}” renamed “{name}”", group=group, name=name),
            cause,
        )

    async def delete_group(
        self, group: str, address_books: Any = None, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Take every contact of these address books (all when empty) out of a group, which goes
        with them; the contacts stay. Returns as Group Contacts does."""
        group = _name(group)
        if not group:
            raise Invalid("give the group to delete")
        with self._db():
            rows = await self.contacts.in_group(self._book_ids(address_books), group)

        def groups_of(row: dict[str, Any]) -> list[str]:
            return [g for g in row["data"]["groups"] if g != group]

        return await self._regroup(
            rows, groups_of, Message("Group “{group}” deleted", group=group), cause
        )
