"""vCard files (docs/communication/contacts.md#vcard-files): a `.vcf` file or text imported into
an address book, and an address book, or some contacts, exported."""

from __future__ import annotations

import asyncio
import time
import uuid
from pathlib import Path
from typing import Any

from .. import files, sizes
from ..change_history import entry
from ..contacts import AddressBook, CardError, vcard
from ..contacts.records import BIG_CARD, HISTORY_KEPT, content
from ..messages import Message, Numbered, quoted
from .base import Cause, Invalid
from .calendar_files import CalendarFileOps
from .contacts import ContactOps

# Records gone through on the loop between letting other requests in.
YIELDED = 1000


def _read(text: str) -> dict[str, vcard.Card]:
    """A file's vCards by UID, one without a UID given one; the last of a UID's wins."""
    given: dict[str, vcard.Card] = {}
    for card in vcard.parse(text):
        found = card.first("UID")
        uid = (found.text().strip() if found else "") or uuid.uuid4().hex
        given[uid] = card
    return given


def _records(
    given: dict[str, vcard.Card],
    had: dict[str, dict[str, Any]],
    taken: set[str],
    book: str,
    by: dict[str, Any],
) -> list[tuple[dict[str, Any], dict[str, Any] | None]]:
    """Each contact's record and the row it changes (None for a new one), in order, worked out
    in a thread; one unchanged is left out. The file's first problem ends it: the import is
    refused."""
    out: list[tuple[dict[str, Any], dict[str, Any] | None]] = []
    for uid, card in given.items():
        if not card.first("UID"):
            card.lines.append(vcard.Line("UID", vcard.escaped(uid)))
        text = card.text()
        if (n := sizes.size(text)) > vcard.MOST_CARD:
            raise Invalid(
                "The contact {name} is {size} MB, more than the {most} MB a contact can be",
                name=quoted(vcard.named(card, uid)),
                size=Numbered(sizes.megabytes(n)),
                most=Numbered(sizes.megabytes(vcard.MOST_CARD)),
            )
        row = had.get(uid)
        try:
            if row is None:
                ref = CalendarFileOps._free_ref(uid, taken)
                new = content(text, ref, book, by=by)
            elif row["vcf"] != text:
                new = content(text, row["ref"], book, history=row.get("history"))
                new["by"], new["created"] = row.get("by"), row.get("created")
            else:
                continue
        except CardError as e:
            raise Invalid(
                "The contact {name} can't be read: {error}",
                name=quoted(vcard.named(card, uid)),
                error=e,
            ) from e
        taken.add(new["ref"])
        out.append((new, row))
    return out


class ContactFileOps(ContactOps):
    async def _take_in_cards(self, b: AddressBook, text: str, cause: Cause | None) -> dict:
        """Put a `.vcf` file's contacts in an address book, by UID, so what's there is updated
        rather than doubled. One too big (`vcard.MOST_FILE`), with too many contacts
        (`MOST_CARDS`) or one contact too big (`MOST_CARD`) is refused, nothing taken in."""
        if (n := sizes.counted(text, "VCARD")) > vcard.MOST_CARDS:
            raise Invalid(
                "It has {n} contacts, more than the {most} a file can import",
                n=Numbered(n),
                most=Numbered(vcard.MOST_CARDS),
            )
        # A big file takes a while: the editor says how many are coming in.
        self._changed("contacts_import", address_book=b.id, count=n)
        # What's there is read before the text is, which takes a while: what's made, changed or
        # deleted from here on is left as it is.
        started = time.time()
        with self._db():
            had = {r["uid"]: r for r in await self.contacts.compared(b.id)}
        try:
            # Read in a thread, so a big file doesn't hold up the engine.
            big = len(text) >= BIG_CARD
            given = await asyncio.to_thread(_read, text) if big else _read(text)
        except CardError as e:
            raise Invalid(str(e)) from e
        by = self._by(cause)
        with self._db():
            fresh = [uid for uid in given if uid not in had]
            taken = {r["ref"] for r in had.values()} | await self.contacts.existing(fresh)
        # Each contact's record worked out in a thread, so a big file doesn't hold up the engine.
        found = await asyncio.to_thread(_records, given, had, taken, b.id, by)
        now = time.time()
        writes: list[dict[str, Any]] = []
        for i, (new, row) in enumerate(found):
            if i % YIELDED == YIELDED - 1:
                await asyncio.sleep(0)  # let other requests in between
            if row is None:
                new["history"] = [entry(now, by, Message("Imported"))]
            else:
                change = entry(now, by, Message("Changed by an import"))
                new["history"] = [change, *new["history"]][:HISTORY_KEPT]
            writes.append(self._contact_outgoing(b, new, row))
        # One changed while the file was being read has no stamp to match.
        read = {
            r["ref"]: was if (was := r.get("updated")) is None or was <= started else None
            for r in had.values()
        }
        with self._db():
            writes, doubled = await self._still_new_contacts(b.id, writes, read)
            kept = await self.contacts.put_many(writes, read)
        if left := doubled + len(kept):
            self.log.info(
                f"Contacts in “{b.name}” made, changed or deleted while they were being taken "
                f"in were left as they are: {left:,}",
                source="jig",
                address_book={"id": b.id, "name": b.name},
            )
        written = [w["ref"] for w in writes if w["ref"] not in kept]
        made = [ref for ref in written if ref not in read]
        before = {r["ref"]: r["vcf"] for r in had.values()}
        previous = [{"id": ref, "vcf": before[ref]} for ref in written if ref in read]
        if written:
            self._contacts_changed(b.id, cause, "imported")
        return {
            "added": len(made),
            "changed": len(previous),
            "left": left,
            "made": made,
            "previous": previous,
        }

    async def _still_new_contacts(
        self, book: str, writes: list[dict[str, Any]], read: dict[str, Any]
    ) -> tuple[list[dict[str, Any]], int]:
        """The records to write, without the new ones whose UID the address book has been given
        since it was read, and how many those were. A new one whose id has been taken since is
        given one of its own."""
        new = [r for r in writes if r["ref"] not in read]
        had = await self.contacts.uids_among(book, [r["uid"] for r in new])
        taken = await self.contacts.existing([r["ref"] for r in new if r["uid"] not in had])
        out: list[dict[str, Any]] = []
        for r in writes:
            if r["ref"] not in read:
                if r["uid"] in had:
                    continue
                if r["ref"] in taken:
                    r = {**r, "ref": uuid.uuid4().hex}
            out.append(r)
        return out, len(writes) - len(out)

    async def import_contacts(
        self, ref: str, path: str | Path = "", text: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """Read a `.vcf` file, or vCard text, into an address book. Contacts already there by
        UID are updated rather than doubled. Returns how many were added, changed and `left`
        as they are (made, changed or deleted while they were being taken in), and for
        undo the ids of those `made` and `previous`, each changed one's id and vCard before."""
        b = self._address_book(ref)
        if b.read_only:
            raise Invalid(
                "“{name}”'s server lets it only be read, so nothing can be imported", name=b.name
            )
        if not text.strip():
            if not str(path).strip():
                raise Invalid("give the file to import, or vCard text")
            found = self.file_info(path, cause)
            self._not_too_big(found.get("size") or 0, found.get("name") or str(path))
            # In a thread, as it's decoded: a big file would hold up the engine.
            text = (await asyncio.to_thread(self.read_text_file, path, cause=cause)).text
        else:
            self._not_too_big(sizes.size(text), "")
        counts = await self._take_in_cards(b, text, cause)
        where = f" from {self.path(path).name}" if str(path).strip() else ""
        self._done(
            f"Imported {counts['added'] + counts['changed']:,} contacts into “{b.name}”{where}",
            cause,
            address_book={"id": b.id, "name": b.name},
        )
        return {"address_book": b.id, **counts}

    @staticmethod
    def _not_too_big(n: int, name: str) -> None:
        if n <= vcard.MOST_FILE:
            return
        size, most = sizes.megabytes(n), sizes.megabytes(vcard.MOST_FILE)
        if name:
            raise Invalid(
                "“{name}” is {size} MB, more than the {most} MB a contacts file can be",
                name=name,
                size=Numbered(size),
                most=Numbered(most),
            )
        raise Invalid(
            "The vCard text is {size} MB, more than the {most} MB that can be imported",
            size=Numbered(size),
            most=Numbered(most),
        )

    async def contacts_text(self, ref: str, contacts: Any = None) -> str:
        """An address book's contacts as one `.vcf` text, by name; or the contacts named, by
        their ids, wherever they are."""
        ids = [str(c).strip() for c in contacts or [] if str(c).strip()]
        with self._db():
            rows = (
                await self.contacts.of_refs(ids)
                if ids
                else await self.contacts.of_book(self._address_book(ref).id)
            )
        rows.sort(key=lambda r: r["data"]["name"].lower())
        return "".join(r["vcf"] if r["vcf"].endswith("\n") else r["vcf"] + "\r\n" for r in rows)

    async def export_contacts(
        self,
        ref: str,
        path: str | Path,
        cause: Cause | None = None,
        if_exists: str = "overwrite",
        padding: int = 3,
        delimiter: str = ".",
        contacts: Any = None,
    ) -> str:
        """Write an address book to a `.vcf` file, or only `contacts`, by their ids (the address
        book may then be empty). If the file is there, `if_exists` overwrites it, numbers the new
        one's name or stops (`overwrite`, `number`, `error`). Returns where."""
        if if_exists not in ("overwrite", "number", "error"):
            raise Invalid(
                "If Exists is overwrite, number or error, not {if_exists}",
                if_exists=repr(if_exists),
            )
        target = self.path(path)
        self._keep_out(cause, target)
        text = await self.contacts_text(ref, contacts)
        n = text.count("BEGIN:VCARD")
        what = f"{n} contacts" if contacts else f"the address book “{self._address_book(ref).name}”"
        with self._fs():
            if if_exists == "number":
                target = files.numbered(target, padding, delimiter)
            elif if_exists == "error" and target.exists():
                raise FileExistsError(f"{target} exists and If Exists is Error")
        made = self._made(target)
        with self._fs():
            files.write_text(target, text)
        self._files_changed(f"Exported {what} to {target}", cause, target, made=made)
        return str(target)
