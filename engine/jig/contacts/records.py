"""Contacts as records in JIG's database (docs/communication/contacts.md#address-books), in
`system`'s `contact` table, indexed by address book: a synced one brings thousands, found by
search.

A record keeps the contact's vCard (`vcf`, `vcard.py`), what JIG shows of it worked out once as
it's saved (`data`, its photo apart as `photo`, being large), the text a search matches
(`search`), its birthday's month and day (`bday`, for the Birthdays calendar), and JIG's own: who
made it and its history. An account's address book's contact keeps where it is on the server too
(`href`, `etag`), and `pending` while a change made in JIG is still to send."""

from __future__ import annotations

import asyncio
import re
import time
import unicodedata
from typing import Any

from ..database import Database, Kept, plain, writes
from . import fields, vcard

DEFINE = """
DEFINE TABLE IF NOT EXISTS contact SCHEMALESS;
DEFINE INDEX IF NOT EXISTS contact_book ON contact FIELDS book;
DEFINE INDEX IF NOT EXISTS contact_uid ON contact FIELDS book, uid;
DEFINE INDEX IF NOT EXISTS contact_ref ON contact FIELDS ref;
DEFINE INDEX IF NOT EXISTS contact_href ON contact FIELDS book, href;
DEFINE INDEX IF NOT EXISTS contact_bday ON contact FIELDS bday;
"""
# A vCard this long, in characters, is read in a thread (`content_aside`).
BIG_CARD = 256 * 1024
# Changes kept in each contact's history, as an event's.
HISTORY_KEPT = 30
# Records written in one call.
BATCH = 250
# The most records a search looks through to rank.
CANDIDATES = 2000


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


# Whether a contact has a photo, for a listing that leaves the photo out (its cards show it).
HAS_PHOTO = "(photo != NONE AND photo != NULL AND photo != '') AS has_photo"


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


def name_order(name: str) -> tuple[str, str, str]:
    """Where a name goes in a list by name: its letters without their accents and case first, so
    "Élise" is among the E's, then with its accents and case, then as written, so names that
    differ only by those keep one order."""
    folded = name.strip().casefold()
    base = "".join(c for c in unicodedata.normalize("NFKD", folded) if not unicodedata.combining(c))
    return base, folded, name


def rank(row: dict[str, Any], text: str) -> int:
    """How closely a contact matches a search, lowest first: its name is it, starts with it, has
    a word starting with it; then anything else with it."""
    name = row["data"]["name"].lower()
    if name == text:
        return 0
    if name.startswith(text):
        return 1
    if any(w.startswith(text) for w in re.split(r"[\s,.@-]+", row["search"])):
        return 2
    return 3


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
        try:
            return plain(await self.db.one("root", text, variables))
        finally:
            if writes(text):
                self._named.changed()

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

    async def listed(self, books: list[str], group: str = "") -> list[dict[str, Any]]:
        """The contacts in these address books (in a group, when one is named), by name; their
        photos left out."""
        where = "book IN $books" + (" AND $group IN groups" if group else "")
        rows = await self._run(
            f"SELECT *, {HAS_PHOTO} OMIT vcf, photo FROM contact WHERE {where}",
            {"books": books, "group": group},
        )
        return sorted(rows or [], key=lambda r: name_order(r["data"]["name"]))

    async def named(self) -> list[dict[str, Any]]:
        """Every contact's name and organization, for Find Anything (`operations/finding.py`),
        which scores them itself; kept between changes."""
        return await self._named.rows(
            lambda: self._run(
                "SELECT ref, book, data.name AS name, data.organization AS organization "
                "FROM contact"
            )
        )

    async def matching(self, books: list[str], text: str, group: str = "") -> list[dict]:
        """Contacts with `text` in their names, email addresses, phone numbers or organization,
        closest first."""
        where = "book IN $books AND string::contains(search, $text)"
        where += " AND $group IN groups" if group else ""
        rows = await self._run(
            f"SELECT *, {HAS_PHOTO} OMIT vcf, photo FROM contact WHERE {where} LIMIT {CANDIDATES}",
            {"books": books, "text": text, "group": group},
        )
        return sorted(rows or [], key=lambda r: (rank(r, text), name_order(r["data"]["name"])))

    async def groups(self) -> list[dict[str, Any]]:
        """Each address book's contacts' groups, as `{book, groups}` rows."""
        return await self._run("SELECT book, groups FROM contact WHERE array::len(groups) > 0")

    async def with_birthdays(self, books: list[str]) -> list[dict[str, Any]]:
        return await self._run(
            "SELECT ref, book, data FROM contact WHERE book IN $books AND bday != NONE "
            "AND bday != NULL",
            {"books": books},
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

    async def counts(self) -> dict[str, int]:
        rows = await self._run("SELECT book, count() AS n FROM contact GROUP BY book")
        return {r["book"]: r["n"] for r in rows or []}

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
        """Delete a book's contacts; how many. With `kept`, they're added to it as they were."""
        gone = await self._run("DELETE contact WHERE book = $book RETURN BEFORE", {"book": book})
        if kept is not None:
            kept += gone or []
        return len(gone or [])
