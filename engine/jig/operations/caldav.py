"""Accounts' calendars over CalDAV (docs/communication/calendar/syncing.md): found on the
account's server and added, each synced every five minutes (its Refresh), when it's opened in
the Calendar editor and with Sync Calendar, and a change made in JIG sent at once.

A sync sends JIG's changes first, each with the ETag it was read at, then takes the server's:
what changed since the calendar's sync token, else every event's ETag compared. When both
changed, the server's copy is kept, as Thunderbird keeps it, and JIG's change goes into the
event's history and Info. An event changed in JIG is `pending`, *Not Synced*, until it's sent;
one deleted leaves `{href, etag, title}` in its calendar's `deleted` until the server's is.
Taking the server's changes is `caldav_taking.py`'s.

Task lists linked to an account's calendar of tasks are synced by the same loop, the same way
(`task_sync.py`), and so are accounts' address books over CardDAV (`carddav.py`)."""

from __future__ import annotations

import asyncio
import contextlib
import time
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from .. import accounts, change_history
from ..accounts.syncing import Adapter, Conflict, Unfinished
from ..calendar import Calendar
from ..calendar.calendars import SYNC
from ..calendar.events import HISTORY_KEPT
from ..messages import message_of
from .base import Cause, Invalid
from .caldav_taking import CalDavTakingOps
from .looping import step
from .online import OnlineOps

# How often the loop looks for calendars due to sync, in seconds.
SYNC_CHECK = 60.0
# How often an account's server is asked for calendars it has that JIG hasn't, in seconds.
FIND_EVERY = 3600.0
# How long the loop waits after a change before sending it, so a drag's steps go as one.
SETTLE = 0.3


@dataclass
class Syncing:
    """The loop's state: what to send now, one sync of a calendar at a time, and when each
    account's server was last asked for its calendars."""

    wake: asyncio.Event | None = None
    soon: set[str] = field(default_factory=set)
    locks: dict[str, asyncio.Lock] = field(default_factory=dict)
    found: dict[str, float] = field(default_factory=dict)


class CalDavOps(CalDavTakingOps, OnlineOps):
    @cached_property
    def syncing(self) -> Syncing:
        s = Syncing()

        def heard(event: dict[str, Any]) -> None:
            # An account changed, added or removed: its calendars and address books are looked
            # for (or removed).
            if event.get("what") == "accounts":
                s.found.pop(str(event.get("id")), None)
                s.found.pop(f"contacts:{event.get('id')}", None)
                self._wake_sync()

        self.listeners.add(heard)
        return s

    def _wake_sync(self) -> None:
        if self.syncing.wake is not None:
            self.syncing.wake.set()

    # ── Changes in JIG, marked to send ───────────────────────────────────────

    def _outgoing(self, c: Calendar, row: dict[str, Any], was: dict[str, Any] | None) -> dict:
        """`row`, about to be written in `c`, as syncing needs it: where `was` is on the server
        kept when it stays in its calendar, or deleted there when it leaves an account's; and
        `pending` in an account's calendar, to send, once its server can hold it."""
        if c.kind == "account":
            self._outlook_holds(c, row)
        if was is not None and was.get("href"):
            if was["calendar"] == row["calendar"]:
                row["href"], row["etag"] = was["href"], was.get("etag")
            else:
                self._delete_on_server(was)
        if c.kind == "account":
            row["pending"] = True
        return row

    def _delete_on_server(self, row: dict[str, Any]) -> None:
        """An event gone from an account's calendar in JIG, to delete on the server."""
        c = self.calendars.items.get(row["calendar"])
        if c is None or c.kind != "account" or not row.get("href"):
            return
        gone = {
            "href": row["href"],
            "etag": row.get("etag"),
            "title": row["data"]["title"],
            "ref": row["ref"],
        }
        self.calendars.save(c.model_copy(update={"deleted": [*c.deleted, gone]}))
        self._send_soon(c.id)

    def _put_back_on_server(self, c: Calendar, row: dict[str, Any]) -> None:
        """An event put back (undo) where it was deleted from: not deleted there after all, when
        the deletion hasn't gone yet."""
        if c.kind != "account":
            return
        gone = next((d for d in c.deleted if d.get("ref") == row["ref"]), None)
        if gone is not None:
            row["href"], row["etag"] = gone["href"], gone.get("etag")
            kept = [d for d in c.deleted if d is not gone]
            self.calendars.save(c.model_copy(update={"deleted": kept}))

    def _send_soon(self, calendar: str) -> None:
        c = self.calendars.items.get(calendar)
        if c is not None and c.kind == "account":
            self.syncing.soon.add(calendar)
            self._wake_sync()

    # ── The loop ─────────────────────────────────────────────────────────────

    async def sync_account_calendars(self) -> None:
        """Sync each account's calendars when due, a change as it's made, for as long as the
        engine runs; and look for calendars their servers have that JIG hasn't."""
        s = self.syncing
        s.wake = asyncio.Event()
        while True:
            s.wake.clear()
            with step(self.log, "Syncing accounts' calendars"):
                await self._sync_due()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(s.wake.wait(), SYNC_CHECK)
            await asyncio.sleep(SETTLE)

    async def _sync_due(self) -> None:
        s, now = self.syncing, time.time()
        ids = {a.id for a in self.accounts.items}
        for c in list(self.calendars.items.values()):
            if c.kind == "account" and c.account not in ids:
                with step(self.log, f"Removing the calendar “{c.name}”"):
                    await self._drop_account_calendar(c)
        for a in self.accounts.items:
            finds = a.caldav or accounts.KINDS[a.kind].graph
            if "calendars" in a.uses and finds and s.found.get(a.id, 0) + FIND_EVERY <= now:
                s.found[a.id] = now
                # One that can't be reached, or has no password yet, is asked again next hour,
                # or when it changes or passes Test Account.
                where = a.caldav or accounts.graph.BASE
                heard = (self.online, where, f"find:{a.id}")
                with step(self.log, f"Finding the calendars of “{a.name}”", a.id, heard):
                    await self._find_account_calendars(a.id)
        for c in list(self.calendars.items.values()):
            due = c.id in s.soon or (c.fetched or 0) + c.refresh * 60 <= now
            if c.kind == "account" and due:
                s.soon.discard(c.id)
                # What went wrong is on the calendar and in Info; it's tried again when due.
                with step(self.log, f"Syncing the calendar “{c.name}”"):
                    await self._sync_account_calendar(c.id, None)
        await self._sync_due_task_lists(ids, now)
        await self._sync_due_address_books(ids, now)
        self.online.settle()

    async def _drop_account_calendar(self, c: Calendar) -> None:
        """An account's calendar whose account was removed: its copy in JIG goes."""
        with self._db():
            await self.events.delete_calendar(c.id)
        self.calendars.delete(c.id)
        self._calendar_changed(
            c, f"Removed the calendar “{c.name}” with its account", None, "deleted"
        )
        self._events_changed(c.id, None, "synced")
        self._forget(c.key)

    # ── Finding an account's calendars ───────────────────────────────────────

    async def _find_account_calendars(self, account: str) -> list[Calendar]:
        """The calendars of events on an account's server that JIG hasn't, added (all but those
        the user left out); each one's colour from the server's, and whether it can be changed
        kept up to date; and its calendars of tasks, as task lists. Returns the calendars added."""
        a = self.accounts.get(account)
        auth = await self.account_auth(a.id, "calendars")
        if accounts.KINDS[a.kind].graph:
            found = await accounts.graph_calendars.calendars(auth)
            found += await accounts.graph_tasks.task_lists(auth)
        else:
            found = await accounts.collections(a.caldav, "caldav", auth)
        mine = {c.url: c for c in self.calendars.items.values() if c.account == a.id}
        left = {str(x.get("url")) for x in a.left_out if not x.get("what")}
        made = []
        for col in found:
            if "VTODO" in col.components:
                self._found_task_list(a.id, col)
            if "VEVENT" not in col.components:
                continue
            here = mine.get(col.url)
            if here is not None:
                if here.writable != col.writable:
                    self.calendars.save(here.model_copy(update={"writable": col.writable}))
                    self._changed("calendars", id=here.id, action="updated")
                continue
            if col.url in left:
                continue
            c = Calendar(
                name=col.name or a.name,
                colour=col.colour or self.calendars.next_colour(),
                kind="account",
                account=a.id,
                url=col.url,
                refresh=SYNC,
                writable=col.writable,
            )
            self.calendars.save(c)
            self._calendar_changed(
                c, f"Added the calendar “{c.name}” from “{a.name}”", None, "created"
            )
            made.append(c)
        if made:
            self._wake_sync()
        return made

    # ── Syncing one calendar ─────────────────────────────────────────────────

    async def _sync_account_calendar(self, calendar: str, cause: Cause | None) -> dict[str, Any]:
        """Send JIG's changes to an account's calendar, then take the server's. Returns how many
        were sent, added, changed and removed, and how many conflicts kept the server's copy."""
        lock = self.syncing.locks.setdefault(calendar, asyncio.Lock())
        async with lock:
            c = self._calendar(calendar)
            a = next((x for x in self.accounts.items if x.id == c.account), None)
            try:
                if a is None:
                    raise Invalid("Its account ({account}) is gone", account=c.account)
                if "calendars" not in a.uses:
                    raise Invalid("The account “{name}” isn't used for calendars", name=a.name)
                server = await self.account_adapter(a.id, "calendars")
                sent, conflicts = await self._send_changes(c.id, server)
                counts = await self._take_changes(c.id, server)
            except (Invalid, accounts.DavError) as e:
                why = str(e)
                now = self._calendar(c.id)
                failed = {"error": why, "error_said": message_of(e), "fetched": time.time()}
                self.calendars.save(now.model_copy(update=failed))
                said = f"Couldn't sync the calendar “{c.name}”: {why}" if now.error != why else None
                self.online.failed(str(c.url or ""), f"calendar:{c.id}", e, said)
                self._changed("calendars", id=c.id, action="updated")
                raise Invalid(why) from e
            self.online.reached(str(c.url or ""), f"calendar:{c.id}")
            now = self._calendar(c.id)
            synced = {"error": None, "error_said": None, "fetched": time.time()}
            self.calendars.save(now.model_copy(update=synced))
            self._changed("calendars", id=c.id, action="updated")
            counts["conflicts"] += conflicts
            return {**counts, "sent": sent}

    async def _send_changes(self, calendar: str, server: Adapter) -> tuple[int, int]:
        """Deletions, then changed and new events, each sent with the ETag it was read at."""
        c = self._calendar(calendar)
        sent = conflicts = 0
        done: list[str] = []
        try:
            for gone in c.deleted:
                try:
                    await server.delete(str(c.url), gone["href"], gone.get("etag"))
                    sent += 1
                except Conflict:
                    conflicts += 1
                    if await self._event_too_big_there(server, str(c.url), gone["href"]):
                        self._say_event_too_big_to_delete(c, gone.get("title") or "")
                    else:
                        self._sync_conflict(c, gone.get("title") or "", "deleted")
                done.append(gone["href"])
        finally:
            # Read again: while the deletions went, more may have been made, or the calendar
            # renamed, and those stay.
            now = self.calendars.items.get(calendar)
            if done and now is not None:
                kept = [d for d in now.deleted if d["href"] not in done]
                self.calendars.save(now.model_copy(update={"deleted": kept}))
        with self._db():
            rows = await self.events.pending(c.id)
        for row in rows:
            href = row.get("href") or server.new_href(str(c.url), row["uid"])
            etag = row.get("etag") if row.get("href") else None
            unfinished = None
            # Left out for its size: a change can't be made over it, and waits, said once.
            if row.get("href") in c.too_big:
                self._say_event_too_big_to_change(c, row)
                continue
            try:
                href, etag = await server.put(str(c.url), href, row["ics"], etag)
                sent += 1
                history = None
            except Conflict:
                # The server's copy comes in next, over this one; the change is in its history.
                conflicts += 1
                if await self._event_too_big_there(server, str(c.url), href):
                    self._say_event_too_big_to_change(c, row)  # still to send: Not Synced
                    continue
                etag = row.get("etag")
                history = self._sync_conflict(c, row, "changed")
            except Unfinished as e:  # kept where it was made, the rest sent next time
                href, etag, history, unfinished = e.href, e.etag, None, e
            with self._db():
                here = await self.events.sent(row, href, etag, history, unfinished is None)
            if not here:  # deleted or moved while it went, so it's deleted there too
                self._delete_on_server({**row, "href": href, "etag": etag})
            if unfinished is not None:
                raise unfinished
        return sent, conflicts

    def _sync_conflict(self, c: Calendar, row: dict[str, Any] | str, what: str) -> list[dict]:
        """Both changed: the server's copy is kept, and JIG's change is said in Info and, for an
        event still here, its history (returned)."""
        title = row if isinstance(row, str) else row["data"]["title"]
        history = [] if isinstance(row, str) else list(row.get("history") or [])
        change = history[0]["text"] if history else ""
        said = f" ({change})" if change and what == "changed" else ""
        yours = "deletion" if what == "deleted" else "change"
        self.log.warning(
            f"“{title or 'An event'}” changed in “{c.name}” on the server too, so the server's "
            f"copy was kept and your {yours}{said} wasn't sent",
            notify=True,
            calendar={"id": c.id, "name": c.name},
        )
        entry = change_history.entry(time.time(), None, change_history.not_sent(history, what))
        return [entry, *history][:HISTORY_KEPT]
