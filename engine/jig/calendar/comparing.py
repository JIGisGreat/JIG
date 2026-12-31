"""What an import reads of a calendar's events to compare with what it's given
(docs/communication/calendar/syncing.md), `EventStore`'s."""

from __future__ import annotations

from typing import Any

# Records written or looked up in one call; an import reads `READ` a call.
BATCH = 250
READ = 5000


class Compared:
    async def _run(self, text: str, variables: dict[str, Any] | None = None) -> Any:
        raise NotImplementedError

    async def compared(self, calendar: str) -> list[dict[str, Any]]:
        """A calendar's events as an import compares them, without what they show: a page at a
        time by UID (`event_uid`), so a big calendar's don't hold up the engine as they're
        decoded. An import takes one event to a UID, and so does this."""
        rows: list[dict[str, Any]] = []
        while page := await self._run(
            "SELECT ref, calendar, uid, ics, links, by, created, updated, history, href, etag "
            "FROM event "
            f"WHERE calendar = $calendar AND uid > $after ORDER BY uid LIMIT {READ}",
            {"calendar": calendar, "after": rows[-1]["uid"] if rows else ""},
        ):
            rows += page
            if len(page) < READ:
                break
        return rows

    async def uids_among(self, calendar: str, uids: list[str]) -> set[str]:
        """Which of these UIDs a calendar's events have."""
        found: set[str] = set()
        for i in range(0, len(uids), BATCH):
            found |= set(
                await self._run(
                    "SELECT VALUE uid FROM event WHERE calendar = $calendar AND uid IN $uids",
                    {"calendar": calendar, "uids": uids[i : i + BATCH]},
                )
                or []
            )
        return found
