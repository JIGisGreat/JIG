"""Syncing an account's mail over JMAP (docs/communication/mail/servers-and-syncing.md#jmap), into
the same index as IMAP's. JMAP keeps one state for all of an account's Emails, so a sync asks what
changed since it (Email/changes) and applies it to every folder already indexed: an Email made,
changed or moved is read again and its records added, changed or removed by the mailboxes it's in
now; one destroyed loses its records. A folder not yet indexed is read whole, newest first in
batches; the state is taken before, so nothing that changes meanwhile is missed. When the server
can't say what changed since (`cannotCalculateChanges`), each folder is read whole again and
compared. The event source, where the server has one, is watched as IDLE is over IMAP."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from typing import Any

from ..accounts import MailError
from ..accounts.jmap import MethodError
from ..mail import Folder
from ..mail.jmap import BATCH, JmapMail, flags_of, record
from .base import Cause, Invalid, NotFound, OperationsBase
from .looping import step

FLAG_FIELDS = ("read", "flagged", "answered", "draft", "keywords")
# How long the event source is kept open before it's opened again, and how long a watcher whose
# connection failed waits to try again, as IDLE's are.
PUSH_FOR = 25 * 60.0
RETRY = 60.0


def _zero() -> dict[str, int]:
    return {"added": 0, "changed": 0, "removed": 0}


class MailJmapOps(OperationsBase):
    async def _jmap_sync(
        self, account: str, session: JmapMail, folders: list[Folder], cause: Cause | None
    ) -> dict[str, int]:
        """What changed since the last sync applied to the folders indexed, then those of
        `folders` not yet indexed read whole. Returns how many were added, changed and removed."""
        s = self.mail_states.get(account)
        indexed = [f for f in s.folders if f.selectable and f.fetched is not None]
        fresh = [f for f in folders if f.selectable and f.fetched is None]
        totals, whole, now = _zero(), list(indexed), None
        if s.email_state:
            try:
                changed, gone, now = await session.changes(s.email_state)
                whole = []
                totals = await self._jmap_apply(account, session, indexed, changed, gone, cause)
            except MethodError as e:
                if e.kind != "cannotCalculateChanges":
                    raise
        if now is None:
            now = await session.state()
        for f in whole + fresh:
            got = await self._jmap_whole(account, session, f, cause)
            for k in totals:
                totals[k] += got[k]
        s = self.mail_states.get(account)
        s.email_state = now
        done = {f.path for f in indexed + fresh}
        at = time.time()
        s.folders = [
            f.model_copy(update={"fetched": at, "error": None}) if f.path in done else f
            for f in s.folders
        ]
        self.mail_states.save(s)
        self._folders_changed(account)
        return totals

    async def _jmap_apply(
        self,
        account: str,
        session: JmapMail,
        indexed: list[Folder],
        changed: list[str],
        gone: list[str],
        cause: Cause | None,
    ) -> dict[str, int]:
        """Emails made, changed or destroyed, as their records in the folders indexed."""
        if not changed and not gone:
            return _zero()
        paths = {f.path: f for f in indexed}
        emails = {e["id"]: e for e in await session.emails(changed)}
        with self._db():
            rows = await self.mail.at_ids(account, [*changed, *gone])
        held: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
        for r in rows:
            held[r["uid"]][r["folder"]] = r
        added: dict[str, list[dict[str, Any]]] = defaultdict(list)
        merges, removed, touched = [], [], set()
        for id in dict.fromkeys([*changed, *gone]):
            e = emails.get(id)
            boxes = set(e.get("mailboxIds") or {}) if e else set()
            flags = flags_of(e.get("keywords")) if e else {}
            for folder, r in held.get(id, {}).items():
                if folder not in boxes:
                    removed.append(r["ref"])
                    touched.add(folder)
                elif any(r.get(k) != flags[k] for k in FLAG_FIELDS):
                    merges.append({"ref": r["ref"], "fields": {k: flags[k] for k in FLAG_FIELDS}})
                    touched.add(folder)
            for folder in (boxes & set(paths)) - set(held.get(id, {})):
                if e is not None:
                    added[folder].append(record(account, folder, e))
        with self._db():
            await self.mail.merge_many(merges)
            await self.mail.delete_many(removed)
            await self.mail.put_many([r for group in added.values() for r in group])
        self.mail_bodies.drop(removed)
        for folder, group in added.items():
            self._mail_arrived(group, paths[folder].fetched)
        for folder in touched | set(added):
            self._mail_changed(account, folder, "synced", cause)
        n = sum(len(g) for g in added.values())
        return {"added": n, "changed": len(merges), "removed": len(removed)}

    async def _jmap_whole(
        self, account: str, session: JmapMail, f: Folder, cause: Cause | None
    ) -> dict[str, int]:
        """A folder read whole and compared with the index: what's new added newest first in
        batches, each written and announced as it comes, the flags of the rest taken, and
        what's gone removed."""
        ids = await session.query({"inMailbox": f.path})
        with self._db():
            known = await self.mail.known(account, f.path)
        there = set(ids)
        gone = [r["ref"] for u, r in known.items() if u not in there]
        merges = []
        for e in await session.emails([u for u in ids if u in known], ["id", "keywords"]):
            row, flags = known[e["id"]], flags_of(e.get("keywords"))
            if any(row.get(k) != flags[k] for k in FLAG_FIELDS):
                merges.append({"ref": row["ref"], "fields": {k: flags[k] for k in FLAG_FIELDS}})
        with self._db():
            await self.mail.merge_many(merges)
            await self.mail.delete_many(gone)
        self.mail_bodies.drop(gone)
        new = [u for u in ids if u not in known]
        for i in range(0, len(new), BATCH):
            rows = [record(account, f.path, e) for e in await session.emails(new[i : i + BATCH])]
            with self._db():
                await self.mail.put_many(rows)
            self._mail_arrived(rows, f.fetched)
            if rows:
                self._mail_changed(account, f.path, "synced", cause)
        if merges or gone:
            self._mail_changed(account, f.path, "synced", cause)
        return {"added": len(new), "changed": len(merges), "removed": len(gone)}

    # ── Watching ─────────────────────────────────────────────────────────────

    async def _jmap_watch(self, account: str) -> None:
        """An account's event source watched on a connection of its own, its mail synced as
        soon as the server says it changed (its folders listed again when they did); opened
        again every 25 minutes, and a minute after it fails. It ends when the server has none."""
        while True:
            began = time.monotonic()
            try:
                a = self._mail_account(account)
                session = await self._mail_open(a)
                try:
                    if not isinstance(session, JmapMail) or not session.c.pushes:
                        return
                    async for changed in session.c.changes(PUSH_FOR):
                        with step(self.log, f"Syncing the mail of “{a.name}”"):
                            await self._sync_mail_account(a.id, [], "Mailbox" in changed, None)
                finally:
                    await session.close()
                if time.monotonic() - began >= PUSH_FOR:
                    continue
            except (MailError, Invalid, NotFound, OSError):
                pass
            except Exception as e:  # noqa: BLE001 — anything at all, or the watcher ends silently
                self.log.error(f"Watching for mail failed: {type(e).__name__}: {e}", source="jig")
            await asyncio.sleep(RETRY)
