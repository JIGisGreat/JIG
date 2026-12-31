"""Syncing accounts' mail (docs/communication/mail/servers-and-syncing.md#syncing): a loop that
keeps each account's folders and the index of their messages as the server has them. The Inbox is
watched with IDLE on a connection of its own, renewed every 25 minutes, or synced each minute
without it; the other synced folders every five minutes, and with Sync Mail.

A folder's sync asks for the messages past the highest UID seen, newest first in batches, so a
first sync fills the list from the top; the flags changed since its MODSEQ (QRESYNC's, given as
the folder is selected, else CONDSTORE's CHANGEDSINCE), else every message's; and what's gone
(QRESYNC's VANISHED, else the UIDs compared). A folder whose UIDVALIDITY changed is indexed
again. An account removed, or whose mail is turned off, has its index and bodies removed."""

from __future__ import annotations

import asyncio
import contextlib
import time
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from ..accounts import MailError
from ..mail import Folder, MailState
from ..mail.folders import merged
from ..mail.imap import number, uid_set
from ..mail.jmap import Connection, JmapMail
from ..mail.messages import ITEMS, flags_of, record
from ..mail.session import Selected, Session
from ..messages import message_of
from .base import Cause, Invalid, NotFound
from .looping import step
from .online import OnlineOps

# How often the loop looks for folders due to sync, in seconds.
SYNC_CHECK = 60.0
# How often an account's folders are listed again, and its folders other than the Inbox
# synced; the Inbox each minute when it isn't watched.
LIST_EVERY = 3600.0
REFRESH = 300.0
INBOX_EVERY = 60.0
# How long an IDLE lasts before it's renewed (RFC 2177 asks for under 29 minutes), and how long
# a watcher whose connection failed waits to try again.
IDLE_FOR = 25 * 60.0
RETRY = 60.0
# New messages fetched at a time.
BATCH = 200
FLAG_FIELDS = ("read", "flagged", "answered", "draft", "keywords")


@dataclass
class MailSyncing:
    """The loop's state: what to sync now, one sync of an account at a time, and each
    account's Inbox watcher."""

    wake: asyncio.Event | None = None
    soon: set[str] = field(default_factory=set)
    locks: dict[str, asyncio.Lock] = field(default_factory=dict)
    watchers: dict[str, asyncio.Task[None]] = field(default_factory=dict)


class MailSyncOps(OnlineOps):
    @cached_property
    def mail_syncing(self) -> MailSyncing:
        s = MailSyncing()

        def heard(event: dict[str, Any]) -> None:
            # An account changed, added or removed: its mail is listed again (or removed).
            if event.get("what") == "accounts":
                s.soon.add(str(event.get("id")))
                # Its watcher too, which may be IMAP's and it JMAP's now: started again.
                watcher = s.watchers.pop(str(event.get("id")), None)
                if watcher is not None:
                    watcher.cancel()
                if s.wake is not None:
                    s.wake.set()

        self.listeners.add(heard)
        return s

    # ── The loop ─────────────────────────────────────────────────────────────

    async def sync_mail_accounts(self) -> None:
        """Sync each account's mail when it's due, for as long as the engine runs."""
        s = self.mail_syncing
        s.wake = asyncio.Event()
        try:
            while True:
                s.wake.clear()
                with step(self.log, "Syncing accounts' mail"):
                    await self._mail_due()
                self.online.settle()
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(s.wake.wait(), SYNC_CHECK)
        finally:
            for task in s.watchers.values():
                task.cancel()

    async def _mail_due(self) -> None:
        s, now = self.mail_syncing, time.time()
        wanted = {a.id: a for a in self._mail_accounts()}
        with self._db():
            indexed = await self.mail.accounts()
        for account in (set(self.mail_states.accounts()) | indexed) - set(wanted):
            with step(self.log, f"Removing the mail of {account}"):
                await self._drop_mail(account)
        for account, task in list(s.watchers.items()):
            if account not in wanted or task.done():
                task.cancel()
                del s.watchers[account]
        for a in wanted.values():
            state = self.mail_states.get(a.id)
            watch = "PUSH" if a.jmap else "IDLE"
            if watch in state.capabilities and a.id not in s.watchers:
                s.watchers[a.id] = asyncio.create_task(
                    self._jmap_watch(a.id) if a.jmap else self._watch_inbox(a.id)
                )
            listing = a.id in s.soon or (state.listed or 0) + LIST_EVERY <= now
            due = [f.path for f in state.folders if self._folder_due(a.id, f, now)]
            if listing or due:
                s.soon.discard(a.id)
                # What went wrong is on the account or folder and in Info; it's tried again.
                with step(self.log, f"Syncing the mail of “{a.name}”"):
                    # Folders not yet listed are synced once they are.
                    await self._sync_mail_account(
                        a.id, due if state.folders else None, listing, None
                    )

    def _folder_due(self, account: str, f: Folder, now: float) -> bool:
        if not f.synced or not f.selectable:
            return False
        watched = f.role == "inbox" and account in self.mail_syncing.watchers
        every = INBOX_EVERY if f.role == "inbox" and not watched else REFRESH
        return (f.fetched or 0) + every <= now

    async def sync_mail(
        self, account: str = "", folder: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """Sync an account's mail now (every mail account's when none is named), or one of its
        folders, by its path, name or role. Returns how many messages were added, changed and
        removed in the index."""
        totals = {"added": 0, "changed": 0, "removed": 0}
        for a in self._mail_chosen([account] if account.strip() else None):
            state = self.mail_states.get(a.id)
            if folder.strip() and state.folders and state.folder(folder) is None:
                raise NotFound("no folder {folder} in “{name}”", folder=repr(folder), name=a.name)
            got = await self._sync_mail_account(
                a.id, [folder.strip()] if folder.strip() else None, not folder.strip(), cause
            )
            for k in totals:
                totals[k] += got[k]
        return totals

    # ── Syncing an account ───────────────────────────────────────────────────

    async def _sync_mail_account(
        self, account: str, only: list[str] | None, listing: bool, cause: Cause | None
    ) -> dict[str, int]:
        """List the account's folders when `listing` (or none are known), then sync those in
        `only` (paths, names or roles), or every synced folder when it's None."""
        totals = {"added": 0, "changed": 0, "removed": 0}
        async with self._mail_lock(account):
            a = self._mail_account(account)
            try:
                session = await self._mail_open(a)
            except (MailError, Invalid) as e:
                self._mail_failed(a.id, a.name, e)
                raise Invalid(str(e)) from e
            try:
                state = self.mail_states.get(a.id)
                if listing or not state.folders:
                    state = await self._list_mail_folders(a.id, session)
                elif state.error:
                    state.error, state.error_said = None, None
                    self.mail_states.save(state)
                    self._folders_changed(a.id)
                # What was changed while the server couldn't be reached goes first.
                await self._send_pending(a.id, session)
                state = self.mail_states.get(a.id)
                if isinstance(session, JmapMail):  # one state for every folder
                    totals = await self._jmap_sync(a.id, session, self._picked(state, only), cause)
                for f in [] if isinstance(session, JmapMail) else self._picked(state, only):
                    got = await self._sync_folder(a.id, session, f, cause)
                    for k in totals:
                        totals[k] += got[k]
            except MailError as e:  # the connection went: the folders not reached wait
                self._mail_failed(a.id, a.name, e)
                raise Invalid(str(e)) from e
            finally:
                await session.close()
            self.online.reached(self._mail_where(a.id), f"mail:{a.id}")
        # New mail's triggers fire once the account is let go, so their runs can use it.
        await self._mail_arrivals()
        return totals

    def _mail_lock(self, account: str) -> asyncio.Lock:
        """One sync of an account, or change to its mail, at a time."""
        return self.mail_syncing.locks.setdefault(account, asyncio.Lock())

    def _picked(self, state: MailState, only: list[str] | None) -> list[Folder]:
        if only is None:
            return [f for f in state.folders if f.synced and f.selectable]
        picked = [state.folder(x) for x in only]
        return [f for f in picked if f is not None and f.selectable]

    def _mail_where(self, account: str) -> str:
        """The server an account's mail is synced with, for `online`."""
        a = next((x for x in self.accounts.items if x.id == account), None)
        return (a.jmap or a.imap) if a is not None else ""

    def _mail_failed(self, account: str, name: str, e: Exception) -> None:
        state = self.mail_states.get(account)
        why = str(e)
        said = f"Couldn't sync the mail of “{name}”: {why}" if state.error != why else None
        self.online.failed(self._mail_where(account), f"mail:{account}", e, said)
        state.error, state.error_said = why, message_of(e)
        self.mail_states.save(state)
        self._folders_changed(account)

    async def _list_mail_folders(self, account: str, session: Connection) -> MailState:
        state = self.mail_states.get(account)
        found = await session.folders()
        gone = {f.path for f in state.folders} - {f.path for f in found}
        for path in gone:  # those with changes to send wait for them (`_send_pending`)
            with self._db():
                self.mail_bodies.drop(await self.mail.delete_folder(account, path, False))
        state.folders = merged(state.folders, found)
        state.listed = time.time()
        state.capabilities = sorted(session.capabilities)
        state.error, state.error_said = None, None
        self.mail_states.save(state)
        self._folders_changed(account)
        return state

    # ── Syncing a folder ─────────────────────────────────────────────────────

    async def _sync_folder(
        self, account: str, session: Connection, f: Folder, cause: Cause | None
    ) -> dict[str, int]:
        if isinstance(session, JmapMail):
            return await self._jmap_sync(account, session, [f], cause)
        try:
            got = await self._sync_folder_now(account, session, f)
        except MailError as e:
            why = str(e)
            said = f"Couldn't sync the folder “{f.full}”: {why}" if f.error != why else None
            self.online.failed(self._mail_where(account), f"mail:{account}:{f.path}", e, said)
            self.mail_states.update_folder(
                account, f.path, error=why, error_said=message_of(e), fetched=time.time()
            )
            self._folders_changed(account)
            if not session.p.transport or session.p.transport.is_closing():
                raise
            return {"added": 0, "changed": 0, "removed": 0}
        self.online.reached(self._mail_where(account), f"mail:{account}:{f.path}")
        if any(got.values()):
            self._mail_changed(account, f.path, "synced", cause)
        self._folders_changed(account)
        return got

    async def _sync_folder_now(self, account: str, session: Session, f: Folder) -> dict[str, int]:
        sel = await session.select(f, f.uidvalidity, f.modseq)
        removed = 0
        if f.uidvalidity is not None and sel.uidvalidity != f.uidvalidity:
            # Every UID it had means something else now: indexed again.
            with self._db():
                refs = await self.mail.delete_folder(account, f.path)
            self.mail_bodies.drop(refs)
            removed = len(refs)
            f = f.model_copy(
                update={"last_uid": 0, "modseq": None, "uidvalidity": None, "fetched": None}
            )
        with self._db():
            known = await self.mail.known(account, f.path)
        flags, gone = await self._flags_and_gone(session, f, sel, known)
        changes = []
        for item in flags:
            row = known.get(number(item.get("UID")))
            if row is None:
                continue
            new = flags_of(item.get("FLAGS"))
            if any(row.get(k) != new[k] for k in FLAG_FIELDS):
                changes.append({"ref": row["ref"], "fields": {k: new[k] for k in FLAG_FIELDS}})
        refs = [known[u]["ref"] for u in gone]
        with self._db():
            await self.mail.merge_many(changes)
            await self.mail.delete_many(refs)
        self.mail_bodies.drop(refs)
        added, last = await self._fetch_new(account, session, f, sel.uidnext, known)
        self.mail_states.update_folder(
            account,
            f.path,
            uidvalidity=sel.uidvalidity,
            last_uid=last,
            modseq=sel.modseq,
            fetched=time.time(),
            error=None,
            error_said=None,
        )
        return {"added": added, "changed": len(changes), "removed": removed + len(refs)}

    async def _flags_and_gone(
        self, session: Session, f: Folder, sel: Selected, known: dict[int, dict[str, Any]]
    ) -> tuple[list[dict[str, Any]], list[int]]:
        """The flags changed since the last sync, and the UIDs no longer there."""
        if not known:
            return [], []
        if session.qresync and f.modseq and f.uidvalidity == sel.uidvalidity:
            return sel.changed, [u for u in sel.vanished if u in known]
        if f.modseq and sel.modseq is not None:
            flags = (
                await session.fetch("1:*", f"(UID FLAGS) (CHANGEDSINCE {f.modseq})")
                if sel.modseq != f.modseq
                else []
            )
            there = set(await session.search("ALL")) if sel.exists else set()
            return flags, [u for u in known if u not in there]
        flags = await session.fetch(f"1:{max(known)}", "(UID FLAGS)") if sel.exists else []
        there = {number(x.get("UID")) for x in flags}
        return flags, [u for u in known if u not in there]

    async def _fetch_new(
        self,
        account: str,
        session: Session,
        f: Folder,
        uidnext: int | None,
        known: dict[int, dict[str, Any]],
    ) -> tuple[int, int]:
        """The messages past the highest UID seen, newest first in batches, each batch written
        and announced as it comes. Returns how many and the highest UID now."""
        if uidnext is not None and uidnext <= f.last_uid + 1:
            return 0, f.last_uid
        found = await session.search("UID", f"{f.last_uid + 1}:*")
        new = sorted((u for u in found if u > f.last_uid and u not in known), reverse=True)
        added = 0
        for i in range(0, len(new), BATCH):
            items = await session.fetch(uid_set(new[i : i + BATCH]), ITEMS)
            rows = [r for x in items if (r := record(account, f.path, x)) is not None]
            rows = await self._moved_here(account, f.path, rows)
            with self._db():
                await self.mail.put_many(rows)
            self._mail_arrived(rows, f.fetched)
            added += len(rows)
            if rows:
                self._mail_changed(account, f.path, "synced", None)
        return added, max([f.last_uid, *found])

    async def _moved_here(
        self, account: str, folder: str, rows: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """New messages that are ones moved here in JIG, whose new UIDs the server didn't
        say, given to them, keeping their ids; the rest, to add."""
        with self._db():
            moved = await self.mail.unplaced(account, folder)
        if not moved:
            return rows
        found = [r for r in rows if r["message_id"] in moved]
        with self._db():
            await self.mail.merge_many(
                [
                    {
                        "ref": moved[r["message_id"]],
                        "fields": {k: r[k] for k in ("uid", *FLAG_FIELDS)},
                    }
                    for r in found
                ]
            )
        if found:
            self._mail_changed(account, folder, "synced", None)
        return [r for r in rows if r["message_id"] not in moved]

    # ── Watching the Inbox ───────────────────────────────────────────────────

    async def _watch_inbox(self, account: str) -> None:
        """An account's Inbox watched with IDLE on a connection of its own, synced as soon as
        the server says it changed; renewed every 25 minutes, and tried again a minute after
        the connection fails. It ends when the server has no IDLE."""
        while True:
            try:
                a = self._mail_account(account)
                inbox = self.mail_states.get(a.id).by_role("inbox")
                if inbox is None:
                    return
                session = await Session.open(a.imap, await self.account_auth(a.id))
                try:
                    if "IDLE" not in session.capabilities:
                        return
                    await session.select(inbox, None, None)
                    while True:
                        if await session.idle(IDLE_FOR):
                            with step(self.log, f"Syncing the Inbox of “{a.name}”"):
                                await self._sync_mail_account(a.id, [inbox.path], False, None)
                finally:
                    await session.close()
            except (MailError, Invalid, NotFound, OSError):
                pass
            except Exception as e:  # noqa: BLE001 — anything at all, or the watcher ends silently
                self.log.error(f"Watching the Inbox failed: {type(e).__name__}: {e}", source="jig")
            await asyncio.sleep(RETRY)
