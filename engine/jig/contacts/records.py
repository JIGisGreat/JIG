"""Contacts as records in JIG's database (docs/communication/contacts.md#address-books), in
`system`'s `contact` table, indexed by address book: a synced one brings thousands, found by
search.

A record keeps the contact's vCard (`vcf`, `vcard.py`), what JIG shows of it worked out once as
it's saved (`data`, its photo apart as `photo`, being large), the text a search matches
(`search`), its birthday's month and day (`bday`, for the Birthdays calendar), and JIG's own: who
made it and its history. An account's address book's contact keeps where it is on the server too
(`href`, `etag`), and `pending` while a change made in JIG is still to send.

A listing is the database's (`listing.py`), by what's kept for it (`ordered`); contacts saved
before that was kept are given it once."""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any

from ..database import Database, Kept, delete_all, plain, writes
from . import fields, vcard
from .listing import COUNTED, LISTED, OMITTED, OUTLINE, RANK, filtered, ordered, uncounted

DEFINE = (
    """
DEFINE TABLE IF NOT EXISTS contact SCHEMALESS;
DEFINE INDEX IF NOT EXISTS contact_book ON contact FIELDS book;
DEFINE INDEX IF NOT EXISTS contact_uid ON contact FIELDS book, uid;
DEFINE INDEX IF NOT EXISTS contact_ref ON contact FIELDS ref;
DEFINE INDEX IF NOT EXISTS contact_href ON contact FIELDS book, href;
DEFINE INDEX IF NOT EXISTS contact_bday ON contact FIELDS bday;
DEFINE INDEX IF NOT EXISTS contact_name ON contact FIELDS name_key;
DEFINE INDEX IF NOT EXISTS contact_book_name ON contact FIELDS book, name_key;
"""
    + COUNTED
)
# A vCard this long, in characters, is read in a thread (`content_aside`).
BIG_CARD = 256 * 1024
# Changes kept in each contact's history, as an event's.
HISTORY_KEPT = 30
# Records written in one call.
BATCH = 250


async def content_aside(text: str, ref: str, book: str, **kw: Any) -> dict[str, Any]:
    """`content`, in a thread for a vCard of `BIG_CARD` or more, so reading a big photo doesn't
    hold up the engine (QA-157)."""
    if len(text) < BIG_CARD:
        return content(text, ref, book, **kw)
    return await asyncio.to_thread(content, text, ref, book, **kw)


def content(
    text: str,
    ref: str,
    book: str,
    *,
    history: list[dict[str, Any]] | None = None,
    by: dict[str, Any] | None = None,
    created: float | None = None,
) -> dict[str, Any]:
    """A record for a contact's vCard. `CardError` if it can't be read."""
    card = vcard.one(text)
    data = fields.read(card)
    photo = data.pop("photo")
    bday = data["birthday"][-5:] if data["birthday"] else None
    now = time.time()
    return {
        "ref": ref,
        "book": book,
        "uid": fields.uid_of(card) or ref,
        "version": card.version,
        "vcf": text,
        "data": data,
        "photo": photo or None,
        "search": search_text(data),
        **ordered(data, search_text(data)),
        "groups": data["groups"],
        "bday": bday,
        "history": (history or [])[:HISTORY_KEPT],
        "by": by,
        "created": created or now,
        "updated": now,
    }


def search_text(data: dict[str, Any]) -> str:
    """What Find Contacts matches: names, email addresses, phone numbers (as written and as
    digits) and the organization."""
    phones = [p["value"] for p in data["phones"]]
    words = [
        data["name"],
        data["given"],
        data["family"],
        data["organization"],
        *(e["value"] for e in data["emails"]),
        *phones,
        *(re.sub(r"\D", "", p) for p in phones),
    ]
    return " ".join(w for w in words if w).lower()


def contact_json(row: dict[str, Any], photo: bool = False) -> dict[str, Any]:
    """A contact as the API and nodes give it; its photo only when asked for."""
    out = {
        "id": row["ref"],
        "address_book": row["book"],
        "uid": row["uid"],
        **row["data"],
        "has_photo": bool(row.get("photo") or row.get("has_photo")),
        "not_synced": bool(row.get("pending")),
        "by": row.get("by"),
        "history": row.get("history") or [],
        "created": row.get("created"),
        "updated": row.get("updated"),
    }
    if photo:
        out["photo"] = row.get("photo") or ""
    return out


class ContactStore:
    def __init__(self, db: Database):
        self.db = db
        self._defined = -1
        self._named = Kept(db)

    def forget_tables(self) -> None:
        """Its table was removed (Delete Everything): define it again on the next call."""
        self._defined = -1
        self._named.changed()

    async def _run(self, text: str, variables: dict[str, Any] | None = None) -> Any:
        if self._defined != self.db.generation or self.db.generation == 0:
            await self.db.one("root", DEFINE)
            self._defined = self.db.generation
            await self._fill_order()
        try:
            return plain(await self.db.one("root", text, variables))
        finally:
            if writes(text):
                self._named.changed()

    async def _fill_order(self) -> None:
        """Contacts saved before what they're listed by was kept (`ordered`) are given it, once,
        leaving `updated` as it was, so a sync doesn't take them for changed."""
        if plain(await self.db.one("root", "RETURN record::exists(contact_count:ordered)")):
            return
        rows = plain(
            await self.db.one(
                "root",
                "SELECT ref, data.name AS name, search FROM contact WHERE name_key = NONE",
            )
        )
        for i in range(0, len(rows or []), BATCH):
            given = [
                {"ref": r["ref"], **ordered({"name": r.get("name") or ""}, r.get("search") or "")}
                for r in rows[i : i + BATCH]
            ]
            await self.db.one(
                "root",
                "FOR $r IN $rows { UPDATE type::record('contact', $r.ref) SET "
                "name_key = $r.name_key, name_lower = $r.name_lower, words = $r.words; }",
                {"rows": given},
            )
        await self.db.one("root", "UPSERT contact_count:ordered")

    async def get(self, ref: str) -> dict[str, Any] | None:
        rows = await self._run("SELECT * FROM type::record('contact', $key)", {"key": ref})
        return rows[0] if rows else None

    async def of_book(self, book: str) -> list[dict[str, Any]]:
        return await self._run("SELECT * FROM contact WHERE book = $book", {"book": book})

    async def of_refs(self, refs: list[str]) -> list[dict[str, Any]]:
        return await self._run("SELECT * FROM contact WHERE ref IN $refs", {"refs": refs})

    async def in_group(self, books: list[str], group: str) -> list[dict[str, Any]]:
        return await self._run(
            "SELECT * FROM contact WHERE book IN $books AND $group IN groups",
            {"books": books, "group": group},
        )

    async def listed(
        self,
        books: list[str],
        group: str = "",
        text: str = "",
        limit: int = 0,
        offset: int = 0,
        emails: bool = False,
    ) -> list[dict[str, Any]]:
        """The contacts in these address books (in a group, when one is named; with `text`, a
        lowercase search, in their names, email addresses, phone numbers or organization; with
        `emails`, those with an email address), by name, or closest first for a search, each with
        its `rank`; their photos left out. The page from `offset`, `limit` long (0 for the rest)."""
        where, variables = filtered(books, group, text)
        if emails:
            where += " AND array::len(data.emails ?? []) > 0"
        page = (" LIMIT $limit" if limit > 0 else "") + (" START $offset" if offset > 0 else "")
        rank, by = (f", {RANK}", "rank, name_key") if text else ("", "name_key")
        return await self._run(
            f"SELECT {LISTED}{rank} {OMITTED} FROM contact WHERE {where} ORDER BY {by}{page}",
            {**variables, "limit": limit, "offset": offset},
        )

    async def order(self, books: list[str], group: str = "", text: str = "") -> list[list[str]]:
        """What `listed` gives, in its order, as `[id, name, organization, address book]` each:
        what the Contacts editor lists, whose contacts it asks for as it shows them."""
        where, variables = filtered(books, group, text)
        if not text:
            return await self._run(
                f"SELECT VALUE {OUTLINE} FROM contact WHERE {where} ORDER BY name_key", variables
            )
        return await self._run(
            f"SELECT VALUE {OUTLINE} FROM (SELECT ref, data, book, name_key, {RANK} "
            f"FROM contact WHERE {where} ORDER BY rank, name_key)",
            variables,
        )

    async def of_ids(self, refs: list[str]) -> list[dict[str, Any]]:
        """These contacts, as `listed` gives them, in this order; those not found left out."""
        rows = await self._run(
            f"SELECT {LISTED} {OMITTED} FROM array::map($refs, |$k| type::record('contact', $k))",
            {"refs": refs},
        )
        found = {r["ref"]: r for r in rows or [] if r.get("ref")}
        return [found[r] for r in dict.fromkeys(refs) if r in found]

    async def named(self) -> list[dict[str, Any]]:
        """Every contact's name and organization, for Find Anything (`operations/finding.py`),
        which scores them itself; kept between changes."""
        return await self._named.rows(
            lambda: self._run(
                "SELECT ref, book, data.name AS name, data.organization AS organization "
                "FROM contact"
            )
        )

    async def addressed(self) -> list[dict[str, Any]]:
        """Every contact with an email address: its id, name and addresses, as `{ref, name,
        emails}`."""
        return await self._run(
            "SELECT ref, data.name AS name, data.emails.value AS emails, name_key FROM contact "
            "WHERE array::len(data.emails ?? []) > 0 ORDER BY name_key"
        )

    async def counted(self) -> tuple[dict[str, int], dict[str, dict[str, int]]]:
        """How many contacts each address book has, and each of its groups."""
        rows = await self._run(
            "SELECT book, name, n FROM contact_count WHERE book != NONE AND n > 0"
        )
        counts: dict[str, int] = {}
        groups: dict[str, dict[str, int]] = {}
        for r in rows or []:
            if r["name"]:
                groups.setdefault(r["book"], {})[r["name"]] = r["n"]
            else:
                counts[r["book"]] = r["n"]
        return counts, groups

    async def with_birthdays(
        self, books: list[str], days: list[str] | None = None
    ) -> list[dict[str, Any]]:
        """Contacts with birthdays, on these days (`MM-DD`) when they're given: `{ref, book,
        name, birthday}` each."""
        on = "bday IN $days" if days is not None else "bday != NONE AND bday != NULL"
        return await self._run(
            "SELECT ref, book, data.name AS name, data.birthday AS birthday FROM contact "
            f"WHERE {on} AND book IN $books",
            {"books": books, "days": days},
        )

    async def at_hrefs(self, book: str, hrefs: list[str]) -> list[dict[str, Any]]:
        return await self._run(
            "SELECT * FROM contact WHERE book = $book AND href IN $hrefs",
            {"book": book, "hrefs": hrefs},
        )

    async def pending(self, book: str) -> list[dict[str, Any]]:
        return await self._run(
            "SELECT * FROM contact WHERE book = $book AND pending = true", {"book": book}
        )

    async def sent(
        self,
        row: dict[str, Any],
        href: str,
        etag: str | None,
        history: list | None,
        done: bool = True,
    ) -> bool:
        """A contact's change sent, or refused for the server's (with `history` saying so): where
        it is on the server and its ETag, and no longer pending unless it changed meanwhile or isn't
        `done` (made there, the rest to send).
        False when it was deleted or moved to another address book meanwhile, as an event's."""
        update: dict[str, Any] = {"href": href, "etag": etag}
        if history is not None:
            update["history"] = history
        clear = (
            "UPDATE contact SET pending = false "
            "WHERE ref = $key AND book = $book AND updated = $updated; "
        )
        kept = await self._run(
            (clear if done else "")
            + "UPDATE contact MERGE $fields WHERE ref = $key AND book = $book RETURN VALUE ref;",
            {
                "key": row["ref"],
                "book": row["book"],
                "fields": update,
                "updated": row.get("updated"),
            },
        )
        return bool(kept)

    async def existing(self, refs: list[str]) -> set[str]:
        found = await self._run("SELECT VALUE ref FROM contact WHERE ref IN $refs", {"refs": refs})
        return set(found or [])

    async def put(self, row: dict[str, Any]) -> dict[str, Any]:
        rows = await self._run(
            "UPSERT type::record('contact', $key) CONTENT $data RETURN AFTER",
            {"key": row["ref"], "data": row},
        )
        return rows[0]

    async def put_many(
        self, rows: list[dict[str, Any]], read: dict[str, Any] | None = None
    ) -> set[str]:
        """With `read`, each record's `updated` when a sync read it: one changed or deleted since
        isn't written, as events' aren't (`EventStore.put_many`). Returns the ids not written."""
        known = [{"row": r, "was": read[r["ref"]]} for r in rows if read and r["ref"] in read]
        fresh = [r for r in rows if not read or r["ref"] not in read]
        for i in range(0, len(fresh), BATCH):
            await self._run(
                "FOR $r IN $rows { UPSERT type::record('contact', $r.ref) CONTENT $r; }",
                {"rows": fresh[i : i + BATCH]},
            )
        written: set[str] = set()
        for i in range(0, len(known), BATCH):
            batch = known[i : i + BATCH]
            done = await self._run(
                "FOR $r IN $rows { UPDATE contact CONTENT $r.row "
                "WHERE ref = $r.row.ref AND updated = $r.was; }; "
                "SELECT VALUE ref FROM contact WHERE ref IN $refs AND updated IN $stamps;",
                {
                    "rows": batch,
                    "refs": [k["row"]["ref"] for k in batch],
                    "stamps": [k["row"]["updated"] for k in batch],
                },
            )
            written |= set(done or [])
        return {k["row"]["ref"] for k in known} - written

    async def delete_many(self, refs: list[str], read: dict[str, Any] | None = None) -> set[str]:
        """With `read`, one changed since it was read stays. Returns the ids that stayed."""
        if read is None:
            for i in range(0, len(refs), BATCH):
                await self._run(
                    "FOR $k IN $keys { DELETE type::record('contact', $k); }",
                    {"keys": refs[i : i + BATCH]},
                )
            return set()
        stayed: set[str] = set()
        for i in range(0, len(refs), BATCH):
            keys = [{"ref": r, "was": read.get(r)} for r in refs[i : i + BATCH]]
            left = await self._run(
                "FOR $k IN $keys { DELETE contact WHERE ref = $k.ref AND updated = $k.was; }; "
                "SELECT VALUE ref FROM contact WHERE ref IN $refs;",
                {"keys": keys, "refs": refs[i : i + BATCH]},
            )
            stayed |= set(left or [])
        return stayed

    async def delete(self, ref: str) -> None:
        await self._run("DELETE type::record('contact', $key)", {"key": ref})

    async def delete_book(self, book: str, kept: list[dict[str, Any]] | None = None) -> int:
        """Delete a book's contacts (`delete_all`); how many. With `kept`, they're added to it
        as they were."""
        async with uncounted(self._run, [book]):
            return await delete_all(self._run, "contact", "book", book, self.put_many, kept)

    async def restore(self, rows: list[dict[str, Any]]) -> None:
        """Records put back as they were deleted (an undone deletion)."""
        async with uncounted(self._run, sorted({str(r.get("book") or "") for r in rows})):
            await self.put_many(rows)
