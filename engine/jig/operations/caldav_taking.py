"""An account's calendar taking its server's changes (docs/communication/calendar/syncing.md):
what changed since its sync token, else every event's ETag compared, fetched many to a request,
those too big to take in left out (`caldav_big.py`). An event changed there keeps JIG's links and
history and says so in it; one still to send is a conflict, the server's copy kept. Sending is
`caldav.py`'s."""

from __future__ import annotations

import asyncio
import time
from typing import Any

from .. import change_history
from ..accounts.syncing import Adapter, kept_too_big
from ..calendar import Calendar, EventError, ical
from ..calendar.events import HISTORY_KEPT, content
from ..messages import Message
from .caldav_big import CalDavBigOps
from .calendar_files import CalendarFileOps


class CalDavTakingOps(CalDavBigOps):
    async def _take_changes(self, calendar: str, server: Adapter) -> dict[str, int]:
        """The server's changes: since the sync token, else every event's ETag compared."""
        c = self._calendar(calendar)
        got = await server.changes(str(c.url), c.sync_token)
        with self._db():
            if got.full:
                rows = await self.events.of_calendar(c.id)
            else:
                rows = await self.events.at_hrefs(c.id, [*got.etags, *got.removed])
        by_href = {r["href"]: r for r in rows if r.get("href")}
        if got.full:
            gone = [h for h, r in by_href.items() if h not in got.etags and not r.get("pending")]
        else:
            gone = [h for h in got.removed if h in by_href]
        # Those left out for their size before, while they're on the server as they were.
        big = kept_too_big(c.too_big, got)
        wanted = [
            h for h, e in got.etags.items() if by_href.get(h, {}).get("etag") != e and h not in big
        ]
        fetched = await server.fetch(str(c.url), wanted) if wanted else {}
        big |= self._events_too_big(c, server, got, wanted, fetched)
        writes, counts = await self._taken(c, fetched, by_href)
        conflicts = counts.pop("conflicts")
        for h in gone:
            if by_href[h].get("pending"):
                conflicts += 1
                self._sync_conflict(c, by_href[h], "changed")
        read = {r["ref"]: r.get("updated") for r in by_href.values()}
        with self._db():
            kept = await self.events.put_many(writes, read)
            stayed = await self.events.delete_many([by_href[h]["ref"] for h in gone], read)
        skipped = kept | stayed
        # One changed in JIG while the server was asked is left for the next sync, which sends
        # it and asks again from the token before: both changed, so the server's copy is kept.
        update: dict[str, Any] = {"too_big": big, **({} if skipped else {"sync_token": got.token})}
        self.calendars.save(self._calendar(c.id).model_copy(update=update))
        if writes or gone:
            self._events_changed(c.id, None, "synced")
        counts["changed"] -= len(kept)
        return {**counts, "removed": len(gone) - len(stayed), "conflicts": conflicts}

    async def _taken(
        self, c: Calendar, fetched: dict[str, tuple[str | None, str]], by_href: dict[str, dict]
    ) -> tuple[list[dict[str, Any]], dict[str, int]]:
        """Records for the events fetched: a new one's id its UID where that's free, and one
        changed keeping JIG's links and history, with what came from the server in it. Read
        and worked out in threads, so a first sync of a big calendar doesn't hold up the
        engine."""
        parsed, unread = await asyncio.to_thread(_parsed, fetched)
        for e in unread:
            self.log.warning(f"An event in “{c.name}” can't be read: {e}", source="jig")
        with self._db():
            fresh = [uid for h, (uid, _, _) in parsed.items() if h not in by_href]
            taken = await self.events.existing(fresh)
        made = await asyncio.to_thread(_records, parsed, by_href, taken, c.id)
        writes: list[dict[str, Any]] = []
        added = changed = conflicts = 0
        now = time.time()
        for href, uid, new in made:
            row = by_href.get(href)
            history = list(row.get("history") or []) if row else []
            if row is not None and row.get("pending"):
                conflicts += 1
                history = self._sync_conflict(c, row, "changed")
            if isinstance(new, EventError):
                self.log.warning(
                    f"The event {uid!r} in “{c.name}” can't be read: {new}", source="jig"
                )
                continue
            if row is not None:
                entry = change_history.entry(now, None, Message("Changed on the server"))
                new["history"] = [entry, *history][:HISTORY_KEPT]
                changed += 1
            else:
                added += 1
            writes.append(new)
        return writes, {"added": added, "changed": changed, "conflicts": conflicts}


def _parsed(
    fetched: dict[str, tuple[str | None, str]],
) -> tuple[dict[str, tuple[str, Any, str | None]], list[EventError]]:
    """The events fetched, read: each one's UID, iCalendar and ETag by its place, and what
    couldn't be read."""
    parsed: dict[str, tuple[str, Any, str | None]] = {}
    unread: list[EventError] = []
    for href, (etag, text) in fetched.items():
        try:
            groups = ical.grouped(ical.parse(text))
        except EventError as e:
            unread.append(e)
            continue
        if groups:  # a task in a calendar of events and tasks is F10f's
            uid, cal = next(iter(groups.items()))
            parsed[href] = (uid, cal, etag)
    return parsed, unread


def _records(
    parsed: dict[str, tuple[str, Any, str | None]],
    by_href: dict[str, dict],
    taken: set[str],
    calendar: str,
) -> list[tuple[str, str, dict[str, Any] | EventError]]:
    """Each event's record, its history left for the loop to give it, or why it can't be read:
    by its place, with its UID."""
    out: list[tuple[str, str, dict[str, Any] | EventError]] = []
    for href, (uid, cal, etag) in parsed.items():
        row = by_href.get(href)
        try:
            new = content(
                cal,
                row["ref"] if row else CalendarFileOps._free_ref(uid, taken),
                calendar,
                links=row.get("links") if row else None,
                by=row.get("by") if row else None,
                created=row.get("created") if row else None,
            )
        except EventError as e:
            out.append((href, uid, e))
            continue
        taken.add(new["ref"])
        out.append((href, uid, {**new, "href": href, "etag": etag, "pending": False}))
    return out
