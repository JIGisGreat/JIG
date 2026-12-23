"""Calendars: local, accounts' and subscribed ones, fetching, and iCalendar files
(docs/communication/calendar.md). Their events' operations are `events.py`'s, and syncing an
account's calendar is `caldav.py`'s."""

from __future__ import annotations

import asyncio
import contextlib
import time
import uuid
from functools import cached_property
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .. import files, web
from ..calendar import KINDS, Calendar, CalendarStore, EventError, EventStore, ical
from ..calendar.calendars import message
from ..calendar.events import HISTORY_KEPT, content
from ..change_history import entry
from ..messages import Message, message_of
from .base import Cause, Invalid, NotFound, OperationsBase, Unsent, describe, user
from .errors import UNSENT
from .looping import step

# How often the engine looks for subscribed calendars due to be fetched, in seconds.
REFRESH_CHECK = 60.0
# What a calendar's settings may be changed to; its kind stays.
CHANGEABLE = ("name", "colour", "icon", "url", "refresh", "reminders", "remind_here")


class CalendarOps(OperationsBase):
    # ── The stores ───────────────────────────────────────────────────────────

    @cached_property
    def calendars(self) -> CalendarStore:
        return CalendarStore(self.paths.calendars)

    @cached_property
    def events(self) -> EventStore:
        return EventStore(self.database)

    # ── Calendars (docs/communication/calendar.md#calendars) ─────────────────

    def _calendar(self, ref: str | None) -> Calendar:
        """A calendar by id, key or name."""
        found = self.calendars.find(str(ref or ""))
        if found is None:
            why = self.calendars.broken.get(str(ref or "").strip())
            raise NotFound(
                f"calendar {ref!r} can't be read: {why}" if why else f"no calendar {ref!r}"
            )
        return found

    def _default_calendar(self, cause: Cause | None) -> Calendar:
        """Where an event goes when no calendar is named: the first local one, made if there's
        none, as Google's own calendar is always there."""
        found = next((c for c in self.calendars.ordered() if c.kind == "local"), None)
        if found is not None:
            return found
        made = Calendar(name="Calendar", colour=self.calendars.next_colour())
        self.calendars.save(made)
        self._calendar_changed(made, f"Created the calendar “{made.name}”", cause, "created")
        return made

    def _calendar_model(self, data: dict[str, Any]) -> Calendar:
        try:
            return Calendar.model_validate(data)
        except ValidationError as e:
            raise Invalid(message(e)) from e

    def calendar_info(self, c: Calendar) -> dict[str, Any]:
        out = {**c.dump(), "key": c.key, "label": KINDS[c.kind], "read_only": c.read_only}
        if c.kind == "account":
            a = next((a for a in self.accounts.items if a.id == c.account), None)
            out["account_name"] = a.name if a else c.account
            out["unsent"] = len(c.deleted)
            out.pop("deleted", None)
            out.pop("sync_token", None)
        return out

    def list_calendars(self) -> list[dict[str, Any]]:
        """Every calendar, local ones first, each by name."""
        return [self.calendar_info(c) for c in self.calendars.ordered()]

    def get_calendar(self, ref: str) -> dict[str, Any]:
        return self.calendar_info(self._calendar(ref))

    def _calendar_changed(
        self, c: Calendar, message: str, cause: Cause | None, action: str, **fields: Any
    ) -> None:
        self._done(message, cause, calendar={"id": c.id, "name": c.name})
        by = describe(cause or user())
        self._changed("calendars", id=c.id, action=action, by=by, **fields)

    def _events_changed(self, calendar: str, cause: Cause | None, action: str, **f: Any) -> None:
        if action != "synced":
            self._send_soon(calendar)
        self._changed(
            "calendar_events", calendar=calendar, action=action, by=describe(cause or user()), **f
        )

    async def create_calendar(
        self, data: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """A new calendar: local, subscribed to an iCalendar address (`url`), or one of an
        account's (`account` and its `url` on the server); the last two fetched first, so one
        that can't be read isn't added. An `id` brings one back with it (undo)."""
        data = {k: v for k, v in data.items() if v is not None}
        if data.get("id") and self.calendars.find(str(data["id"])) is not None:
            raise Invalid("there's already a calendar {id}", id=repr(data["id"]))
        c = self._calendar_model({"colour": self.calendars.next_colour(), **data})
        if c.kind == "subscribed" and not c.url:
            raise Invalid("a subscribed calendar needs its address (webcal:// or https://)")
        if c.kind == "account":
            c = self._account_calendar(c)
        if c.kind != "local":
            self.calendars.save(c)
            try:
                if c.kind == "subscribed":
                    await self._fetch(c, cause, first=True)
                else:
                    await self._sync_account_calendar(c.id, cause)
            except Invalid:
                self.calendars.delete(c.id)
                with self._db():
                    await self.events.delete_calendar(c.id)
                raise
            c = self.calendars.items[c.id]
        else:
            self.calendars.save(c)
        self._calendar_changed(c, f"Created the calendar “{c.name}”", cause, "created")
        self._join_made(cause, keys=[c.key])
        return self.calendar_info(c)

    async def update_calendar(
        self, ref: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Change a calendar's name, colour, icon, reminders, Remind Me Here, or a subscribed
        one's address (fetched again) and how often it's fetched."""
        c = self._calendar(ref)
        unknown = set(changes) - set(CHANGEABLE)
        if unknown:
            raise Invalid("a calendar has no {list} to change", list=", ".join(sorted(unknown)))
        if c.kind == "local" and changes.get("url"):
            raise Invalid("“{name}” is a local calendar, so it has no address", name=c.name)
        if c.kind == "account" and changes.get("url", c.url) != c.url:
            raise Invalid(
                "“{name}” is an account's calendar, which stays at its address", name=c.name
            )
        new = self._calendar_model({**c.dump(), **changes, "updated": time.time()})
        moved = new.url != c.url
        if moved:
            new = new.model_copy(update={"etag": None})
        self.calendars.save(new)
        if moved:
            await self._fetch(new, cause)
            new = self.calendars.items[new.id]
        self._calendar_changed(new, f"Changed the calendar “{new.name}”", cause, "updated")
        return self.calendar_info(new)

    async def delete_calendar(
        self, ref: str, cause: Cause | None = None, discard: bool = False
    ) -> dict[str, Any]:
        """Delete a calendar and its events. An account's is only left out of JIG, kept on its
        server, and isn't added again: its changes are sent first, and if they can't be, it's
        refused (`Unsent`) unless `discard`. Returns it, with how many events went."""
        c = self._calendar(ref)
        if c.kind == "account" and not discard and await self._calendar_unsent(c.id):
            try:
                await self._sync_account_calendar(c.id, cause)
            except Invalid as e:
                n = await self._calendar_unsent(c.id)
                raise Unsent(UNSENT, n, name=c.name, error=e) from e
        if c.kind == "account" and c.account and c.url:
            with contextlib.suppress(LookupError):
                self.accounts.leave_out(c.account, c.url, c.name)
                self._changed("accounts", id=c.account)
        with self._db():
            n = await self.events.delete_calendar(c.id)
        self.calendars.delete(c.id)
        done = f"Deleted the calendar “{c.name}” and its {n} events"
        self._calendar_changed(c, done, cause, "deleted")
        self._events_changed(c.id, cause, "deleted")
        self._forget(c.key, cause=cause)
        return {**self.calendar_info(c), "events": n}

    async def _calendar_unsent(self, calendar: str) -> int:
        """How many of an account's calendar's changes are still to send: deletions and events."""
        with self._db():
            return len(self._calendar(calendar).deleted) + len(await self.events.pending(calendar))

    def _account_calendar(self, c: Calendar) -> Calendar:
        """An account's calendar to add: its account's, at an address on its server, not there
        already; shown again if it was left out."""
        a = next((a for a in self.accounts.items if a.id == c.account), None)
        if a is None:
            raise Invalid(
                "no account {account}: an account's calendar names its account",
                account=repr(c.account),
            )
        if not c.url:
            raise Invalid("an account's calendar needs its address on the server (url)")
        if any(x.account == a.id and x.url == c.url for x in self.calendars.items.values()):
            raise Invalid("“{name}”'s calendar at {url} is in JIG already", name=a.name, url=c.url)
        if any(x.get("url") == c.url and not x.get("what") for x in a.left_out):
            self.accounts.leave_out(a.id, c.url, c.name, out=False)
            self._changed("accounts", id=a.id)
        return c.model_copy(update={"deleted": [], "sync_token": None, "fetched": None})

    # ── Subscribed calendars ─────────────────────────────────────────────────

    async def sync_calendar(self, ref: str, cause: Cause | None = None) -> dict[str, Any]:
        """Fetch a subscribed calendar now, or sync an account's both ways. Returns how many events
        were added, changed and removed (`unchanged`: a subscribed one's address said none had);
        for an account's, how many changes were sent and conflicts kept the server's copy."""
        c = self._calendar(ref)
        if c.kind == "local":
            raise Invalid("“{name}” is kept only in JIG, so there's nothing to sync", name=c.name)
        if c.kind == "account":
            return {"calendar": c.id, **await self._sync_account_calendar(c.id, cause)}
        return {"calendar": c.id, **await self._fetch(c, cause)}

    async def _fetch(self, c: Calendar, cause: Cause | None, first: bool = False) -> dict:
        """Fetch a subscribed calendar's address, unless its ETag says it hasn't changed, and
        make its events what it gives."""
        assert c.url
        asked = web.headers({"If-None-Match": c.etag} if c.etag and not first else None)
        try:
            got = await web.request("GET", c.url, headers=asked, timeout=30.0)
            counts = (
                {"added": 0, "changed": 0, "removed": 0, "unchanged": True}
                if got.status == 304
                else await self._take_in(c, got.text, cause, replace=True)
            )
        except (web.WebError, Invalid) as e:
            why = str(e)
            self._save_fetched(c.id, c.url, error=why, error_said=message_of(e))
            if not first:
                self.log.warning(f"Couldn't fetch the calendar “{c.name}”: {why}", source="jig")
                self._changed("calendars", id=c.id, action="updated")
            raise Invalid(why) from e
        etag = got.headers.get("etag") if got.status != 304 else c.etag
        self._save_fetched(c.id, c.url, etag=etag, error=None, error_said=None)
        if not first:
            self._changed("calendars", id=c.id, action="updated")
        return counts

    def _save_fetched(self, calendar: str, url: str | None, **fields: Any) -> None:
        """A fetch's outcome saved on the calendar as it is now: it may have been renamed, or
        its colour changed, while the fetch was under way. Not when it was removed, or given
        another address, whose own fetch says how that went."""
        now = self.calendars.items.get(calendar)
        if now is not None and now.url == url:
            self.calendars.save(now.model_copy(update={**fields, "fetched": time.time()}))

    async def refresh_calendars(self) -> None:
        """Fetch each subscribed calendar when it's due (every hour, unless it's set), for as
        long as the engine runs."""
        while True:
            now = time.time()
            for c in list(self.calendars.items.values()):
                if c.kind == "subscribed" and (c.fetched or 0) + c.refresh * 60 <= now:
                    # One that fails says so on its card and in the log, and is tried next time;
                    # so is one the database wasn't ready for.
                    with step(self.log, f"Fetching the calendar “{c.name}”"):
                        await self._fetch(c, None)
            await asyncio.sleep(REFRESH_CHECK)

    # ── iCalendar files (docs/communication/calendar.md#syncing) ─────────────

    async def _take_in(
        self, c: Calendar, text: str, cause: Cause | None, replace: bool = False
    ) -> dict[str, Any]:
        """Put iCalendar text's events in a calendar, by UID, so what's there is updated rather
        than doubled; with `replace`, those it doesn't have go (a subscribed calendar)."""
        try:
            given = ical.grouped(ical.parse(text))
        except EventError as e:
            raise Invalid(str(e)) from e
        by = self._by(cause)
        writes: list[dict[str, Any]] = []
        added = changed = 0
        with self._db():
            had = {r["uid"]: r for r in await self.events.of_calendar(c.id)}
            fresh = [uid for uid in given if uid not in had]
            taken = {r["ref"] for r in had.values()} | await self.events.existing(fresh)
            for uid, cal in given.items():
                row = had.get(uid)
                try:
                    if row is None:
                        ref = self._free_ref(uid, taken)
                        new = self._outgoing(c, content(cal, ref, c.id, by=by), None)
                        if not c.read_only:
                            new["history"] = [entry(time.time(), by, Message("Imported"))]
                        added += 1
                    elif row["ics"] != ical.text_of(cal):
                        new = content(
                            cal, row["ref"], c.id, links=row.get("links"), by=row.get("by")
                        )
                        new = self._outgoing(c, new, row)
                        new["created"] = row.get("created") or new["created"]
                        new["history"] = row.get("history") or []
                        if not c.read_only:
                            change = entry(time.time(), by, Message("Changed by an import"))
                            new["history"] = [change, *new["history"]][:HISTORY_KEPT]
                        changed += 1
                    else:
                        continue
                except EventError as e:
                    why = Invalid("The event {uid} can't be read: {error}", uid=repr(uid), error=e)
                    if not replace:
                        raise why from e
                    self.log.warning(str(why), source="jig")  # a feed: the rest still come
                    continue
                taken.add(new["ref"])
                writes.append(new)
            await self.events.put_many(writes)
            gone = [r["ref"] for uid, r in had.items() if uid not in given] if replace else []
            await self.events.delete_many(gone)
        removed = len(gone)
        if added or changed or removed:
            self._events_changed(c.id, cause, "imported")
        return {"added": added, "changed": changed, "removed": removed}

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
            text = self.read_text_file(path, cause=cause).text
        counts = await self._take_in(c, text, cause)
        where = f" from {self.path(path).name}" if str(path).strip() else ""
        self._done(
            f"Imported {counts['added'] + counts['changed']} events into “{c.name}”{where}",
            cause,
            calendar={"id": c.id, "name": c.name},
        )
        return {"calendar": c.id, "added": counts["added"], "changed": counts["changed"]}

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
