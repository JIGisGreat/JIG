"""What an import reads of an address book's contacts to compare with what it's given
(docs/communication/contacts.md#vcard-files), `ContactStore`'s."""

from __future__ import annotations

from typing import Any

# Records looked up in one call; an import reads `READ` a call.
BATCH = 250
READ = 5000


class Compared:
    async def _run(self, text: str, variables: dict[str, Any] | None = None) -> Any:
        raise NotImplementedError

    async def compared(self, book: str) -> list[dict[str, Any]]:
        """An address book's contacts as an import compares them, without what they show: a
        page at a time by UID (`contact_uid`), so a big book's don't hold up the engine as
        they're decoded. A synced book's contacts can share a UID; an import takes one to a
        UID, so another left out at a page's end is one it wouldn't have taken."""
        rows: list[dict[str, Any]] = []
        while page := await self._run(
            "SELECT ref, book, uid, vcf, by, created, updated, history, href, etag "
            f"FROM contact WHERE book = $book AND uid > $after ORDER BY uid LIMIT {READ}",
            {"book": book, "after": rows[-1]["uid"] if rows else ""},
        ):
            rows += page
            if len(page) < READ:
                break
        return rows

    async def uids_among(self, book: str, uids: list[str]) -> set[str]:
        """Which of these UIDs an address book's contacts have."""
        found: set[str] = set()
        for i in range(0, len(uids), BATCH):
            found |= set(
                await self._run(
                    "SELECT VALUE uid FROM contact WHERE book = $book AND uid IN $uids",
                    {"book": book, "uids": uids[i : i + BATCH]},
                )
                or []
            )
        return found

    async def existing(self, refs: list[str]) -> set[str]:
        """Which of these ids contacts have."""
        found: set[str] = set()
        for i in range(0, len(refs), BATCH):
            found |= set(
                await self._run(
                    "SELECT VALUE ref FROM contact WHERE ref IN $refs",
                    {"refs": refs[i : i + BATCH]},
                )
                or []
            )
        return found
