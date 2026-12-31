"""iCalendar files (docs/communication/calendar/syncing.md): an `.ics` file or text imported into
a calendar, a subscribed calendar's taken in as it's fetched, within the limits an import keeps
to (`calendar/limits.py`: `MOST_FILE`, `MOST_EVENTS`, `MOST_EVENT`), and a calendar exported."""

from __future__ import annotations

import asyncio
import time
import uuid
from pathlib import Path
from typing import Any

import icalendar

from .. import files, sizes
from ..calendar import Calendar, EventError, ical, limits
from ..calendar.events import HISTORY_KEPT, content
from ..change_history import entry
from ..messages import Message, Numbered, quoted
from .base import Cause, Invalid, OperationsBase

# Text this long or longer is read in a thread.
BIG_TEXT = 256 * 1024


# Records gone through on the loop between letting other requests in.
YIELDED = 1000


def _read(text: str) -> dict[str, icalendar.Calendar]:
    return ical.grouped(ical.parse(text))


def _records(
    given: dict[str, icalendar.Calendar],
    had: dict[str, dict[str, Any]],
    taken: set[str],
    calendar: str,
    by: dict[str, Any],
    replace: bool,
) -> list[tuple[str, str, icalendar.Calendar, Any]]:
    """What each event read comes to, in order, worked out in a thread: `("new" | "changed",
    uid, cal, (record, its row))`, `("big", uid, cal, size)` past `limits.MOST_EVENT`, or
    `("broken", uid, cal, EventError)`; one unchanged is left out. A file's first problem ends
    it (the import is refused); a subscribed calendar's are passed over, the rest taken in."""
    out: list[tuple[str, str, icalendar.Calendar, Any]] = []
    for uid, cal in given.items():
        row = had.get(uid)
        ics = ical.text_of(cal)
        if (n := sizes.size(ics)) > limits.MOST_EVENT:
            out.append(("big", uid, cal, n))
            if not replace:
                break
            continue
        if row is not None and row["ics"] == ics:
            continue
        try:
            if row is None:
                ref = CalendarFileOps._free_ref(uid, taken)
                new = content(cal, ref, calendar, by=by, ics=ics)
            else:
                links, made_by = row.get("links"), row.get("by")
                new = content(cal, row["ref"], calendar, links=links, by=made_by, ics=ics)
        except EventError as e:
            out.append(("broken", uid, cal, e))
            if not replace:
                break
            continue
        taken.add(new["ref"])
        out.append(("new" if row is None else "changed", uid, cal, (new, row)))
    return out


class CalendarFileOps(OperationsBase):
    async def _take_in(
        self, c: Calendar, text: str, cause: Cause | None, replace: bool = False
    ) -> dict[str, Any]:
        """Put iCalendar text's events in a calendar, by UID, so what's there is updated rather
        than doubled; with `replace`, those it doesn't have go (a subscribed calendar). Text with
        more than `limits.MOST_EVENTS` events is refused, nothing taken in; so is a file with one
        event past `MOST_EVENT`, which a subscribed calendar leaves out, said in Info."""
        if (n := sizes.counted(text, "VEVENT")) > limits.MOST_EVENTS:
            raise Invalid(
                "It has {n} events, more than the {most} that can be taken in at once",
                n=Numbered(n),
                most=Numbered(limits.MOST_EVENTS),
            )
        # What's there is read before the text is, which takes a while: what's made, changed or
        # deleted from here on is left as it is.
        started = time.time()
        with self._db():
            had = {r["uid"]: r for r in await self.events.compared(c.id)}
        try:
            # Read in a thread, so a big file doesn't hold up the engine.
            big = len(text) >= BIG_TEXT
            given = await asyncio.to_thread(_read, text) if big else _read(text)
        except EventError as e:
            raise Invalid(str(e)) from e
        by = self._by(cause)
        with self._db():
            fresh = [uid for uid in given if uid not in had]
            taken = {r["ref"] for r in had.values()} | await self.events.existing(fresh)
        # Each event's record worked out in a thread, so a big file doesn't hold up the engine.
        made = await asyncio.to_thread(_records, given, had, taken, c.id, by, replace)
        writes: list[dict[str, Any]] = []
        added = changed = 0
        for i, (kind, uid, cal, found) in enumerate(made):
            if i % YIELDED == YIELDED - 1:
                await asyncio.sleep(0)  # let other requests in between
            if kind == "big":
                self._event_too_big(c, uid, cal, found, replace)
                continue
            if kind == "broken":
                why = Invalid("The event {uid} can't be read: {error}", uid=repr(uid), error=found)
                if not replace:
                    raise why from found
                self.log.warning(str(why), source="jig")  # a feed: the rest still come
                continue
            new, row = found
            if row is None:
                new = self._outgoing(c, new, None)
                if not c.read_only:
                    new["history"] = [entry(time.time(), by, Message("Imported"))]
                added += 1
            else:
                new = self._outgoing(c, new, row)
                new["created"] = row.get("created") or new["created"]
                new["history"] = row.get("history") or []
                if not c.read_only:
                    change = entry(time.time(), by, Message("Changed by an import"))
                    new["history"] = [change, *new["history"]][:HISTORY_KEPT]
                changed += 1
            writes.append(new)
        # One changed while the calendar was being read, a page at a time, has no stamp to match.
        read = {
            r["ref"]: was if (was := r.get("updated")) is None or was <= started else None
            for r in had.values()
        }
        with self._db():
            writes, doubled = await self._still_new(c.id, writes, read)
            kept = await self.events.put_many(writes, read)
            gone = [r["ref"] for uid, r in had.items() if uid not in given] if replace else []
            stayed = await self.events.delete_many(gone, read)
        added -= doubled
        changed -= len(kept)
        removed = len(gone) - len(stayed)
        if left := doubled + len(kept) + len(stayed):
            self.log.info(
                f"Events in “{c.name}” made, changed or deleted while they were being taken in "
                f"were left as they are: {left}",
                source="jig",
                calendar={"id": c.id, "name": c.name},
            )
        if added or changed or removed:
            self._events_changed(c.id, cause, "imported")
        return {"added": added, "changed": changed, "removed": removed}

    async def _still_new(
        self, calendar: str, writes: list[dict[str, Any]], read: dict[str, Any]
    ) -> tuple[list[dict[str, Any]], int]:
        """The records to write, without the new ones whose UID the calendar has been given
        since it was read, and how many those were. A new one whose id has been taken since
        is given one of its own."""
        new = [r for r in writes if r["ref"] not in read]
        had = await self.events.uids_among(calendar, [r["uid"] for r in new])
        taken = await self.events.existing([r["ref"] for r in new if r["uid"] not in had])
        out: list[dict[str, Any]] = []
        for r in writes:
            if r["ref"] not in read:
                if r["uid"] in had:
                    continue
                if r["ref"] in taken:
                    r = {**r, "ref": uuid.uuid4().hex}
            out.append(r)
        return out, len(writes) - len(out)

    def _event_too_big(
        self, c: Calendar, uid: str, cal: icalendar.Calendar, n: int, replace: bool
    ) -> None:
        """An event past `limits.MOST_EVENT`, `n` bytes: a file's is refused, and a subscribed
        calendar's left out, said in Info, the rest taken in."""
        name = str(ical.master(cal).get("summary") or "").strip() or uid
        size, most = sizes.megabytes(n), sizes.megabytes(limits.MOST_EVENT)
        if not replace:
            raise Invalid(
                "The event {name} is {size} MB, more than the {most} MB an event can be",
                name=quoted(name),
                size=Numbered(size),
                most=Numbered(most),
            )
        self.log.warning(
            f"“{name}” in the calendar “{c.name}” is {size} MB, more than the {most} MB an "
            "event can be, so it wasn't taken in",
            source="jig",
            calendar={"id": c.id, "name": c.name},
        )

    @staticmethod
    def _free_ref(uid: str, taken: set[str]) -> str:
        """An event's id: its UID, unless that's an event's already (in another calendar, a file
        imported into two), when it's one of its own."""
        ok = 0 < len(uid) <= 255 and not any(ch.isspace() for ch in uid)
        if ok and uid not in taken:
            return uid
        return uuid.uuid4().hex

    async def import_calendar(
        self, ref: str, path: str | Path = "", text: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """Read an `.ics` file, or iCalendar text, into a calendar. Events already there by UID
        are updated rather than doubled. Returns how many were added and changed."""
        c = self._calendar(ref)
        if c.read_only:
            raise Invalid(
                "“{name}” can't be changed in JIG, so nothing can be imported into it", name=c.name
            )
        if not text.strip():
            if not str(path).strip():
                raise Invalid("give the file to import, or iCalendar text")
            found = self.file_info(path, cause)
            self._ics_not_too_big(found.get("size") or 0, found.get("name") or str(path))
            # In a thread, as it's decoded: a big file would hold up the engine.
            text = (await asyncio.to_thread(self.read_text_file, path, cause=cause)).text
        else:
            self._ics_not_too_big(sizes.size(text), "")
        counts = await self._take_in(c, text, cause)
        where = f" from {self.path(path).name}" if str(path).strip() else ""
        self._done(
            f"Imported {counts['added'] + counts['changed']} events into “{c.name}”{where}",
            cause,
            calendar={"id": c.id, "name": c.name},
        )
        return {"calendar": c.id, "added": counts["added"], "changed": counts["changed"]}

    @staticmethod
    def _ics_not_too_big(n: int, name: str) -> None:
        """A file, or text, past `limits.MOST_FILE` refused before it's read."""
        if n <= limits.MOST_FILE:
            return
        size, most = sizes.megabytes(n), sizes.megabytes(limits.MOST_FILE)
        if name:
            raise Invalid(
                "“{name}” is {size} MB, more than the {most} MB a calendar file can be",
                name=name,
                size=Numbered(size),
                most=Numbered(most),
            )
        raise Invalid(
            "The iCalendar text is {size} MB, more than the {most} MB that can be imported",
            size=Numbered(size),
            most=Numbered(most),
        )

    async def calendar_text(self, ref: str) -> str:
        """A calendar's events as one iCalendar text, with the time zones they name."""
        c = self._calendar(ref)
        with self._db():
            rows = await self.events.of_calendar(c.id)
        try:
            return ical.joined([self.events.parsed(r) for r in rows], c.name)
        except EventError as e:
            raise Invalid(str(e)) from e

    async def export_calendar(
        self,
        ref: str,
        path: str | Path,
        cause: Cause | None = None,
        if_exists: str = "overwrite",
        padding: int = 3,
        delimiter: str = ".",
    ) -> str:
        """Write a calendar to an `.ics` file. If the file is there, `if_exists` overwrites it,
        numbers the new one's name or stops (`overwrite`, `number`, `error`). Returns where."""
        if if_exists not in ("overwrite", "number", "error"):
            raise Invalid(
                "If Exists is overwrite, number or error, not {if_exists}",
                if_exists=repr(if_exists),
            )
        c = self._calendar(ref)
        target = self.path(path)
        self._keep_out(cause, target)
        text = await self.calendar_text(c.id)
        with self._fs():
            if if_exists == "number":
                target = files.numbered(target, padding, delimiter)
            elif if_exists == "error" and target.exists():
                raise FileExistsError(f"{target} exists and If Exists is Error")
        made = self._made(target)
        with self._fs():
            files.write_text(target, text)
        self._files_changed(
            f"Exported the calendar “{c.name}” to {target}", cause, target, made=made
        )
        return str(target)
