"""Changing mail (docs/communication/mail/changing-and-sending.md#changing-mail): messages marked
read or flagged, moved (Archive and Junk by the folders' roles), and deleted, to Trash or for good
from it. A change goes to the server at once and to the index once it's done there; one that can't
be sent is made in the index and kept in the account's state, Not Synced, for the next sync to send.
Each change returns `previous`, the messages' folders and flags before, which Update Messages
takes back (undo)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from ..accounts import Account, MailError
from ..mail import Folder, MailState, Pending, message_json
from ..mail.jmap import Connection, JmapMail
from ..mail.session import Refused
from .base import Cause, Invalid, NotFound, OperationsBase


@dataclass
class Change:
    """What's to change of one message: its flags (None leaves one), the folder it moves to,
    or deleted for good."""

    row: dict[str, Any]
    read: bool | None = None
    flagged: bool | None = None
    to: str | None = None
    delete: bool = False


def _refs(messages: Any) -> list[str]:
    if isinstance(messages, str):
        messages = messages.split(",")
    if isinstance(messages, dict):
        messages = [messages]
    out = [str(m.get("id", "") if isinstance(m, dict) else m).strip() for m in messages or []]
    return list(dict.fromkeys(x for x in out if x))


def _plural(n: int) -> str:
    return f"{n} message" if n == 1 else f"{n} messages"


class MailChangeOps(OperationsBase):
    async def update_messages(
        self,
        messages: Any,
        read: bool | None = None,
        flagged: bool | None = None,
        folder: str = "",
        previous: list[dict[str, Any]] | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Mark messages read or unread, flagged or not, or move them to a folder (by its
        path, name or role: Archive is Gmail's All Mail when there's no Archive folder).
        `previous`, as this returns it, puts each one's folder and flags back (undo). Returns
        how many changed, the messages as they are now, and `previous`."""
        wanted: dict[str, dict[str, Any]] = {}
        if previous:
            wanted = {str(p.get("id", "")): p for p in previous}
            ids = list(wanted)
        else:
            ids = _refs(messages)
            if read is None and flagged is None and not folder.strip():
                raise Invalid("give Read, Flagged or a folder to move the messages to")
        rows = await self._mail_rows(ids)
        changes: dict[str, list[Change]] = defaultdict(list)
        states = {}
        for row in rows:
            s = states.get(row["account"]) or self.mail_states.get(row["account"])
            states[row["account"]] = s
            if previous:
                p = wanted[row["ref"]]
                to = self._mail_target(s, str(p.get("folder") or row["folder"])).path
                c = Change(row, p.get("read"), p.get("flagged"), to)
            else:
                to = self._mail_target(s, folder).path if folder.strip() else None
                c = Change(row, read, flagged, to)
            changes[row["account"]].append(c)
        done = await self._change_mail(changes, cause)
        with self._db():
            now = await self.mail.of_refs([r["ref"] for r in rows])
        words = self._change_words(read, flagged, folder, previous, len(done))
        if done:
            self._done(words, cause)
        return {
            "changed": len(done),
            "messages": [message_json(r) for r in now],
            "previous": [_before(c.row) for c in done],
        }

    async def delete_messages(self, messages: Any, cause: Cause | None = None) -> dict[str, Any]:
        """Move messages to their account's Trash, or delete them for good when they're in it
        (or there's no Trash). Returns how many were moved and deleted, and `previous` for
        those moved, which Update Messages takes back."""
        rows = await self._mail_rows(_refs(messages))
        changes: dict[str, list[Change]] = defaultdict(list)
        for row in rows:
            trash = self.mail_states.get(row["account"]).by_role("trash")
            if trash is None or trash.path == row["folder"]:
                changes[row["account"]].append(Change(row, delete=True))
            else:
                changes[row["account"]].append(Change(row, to=trash.path))
        done = await self._change_mail(changes, cause)
        moved = [c for c in done if not c.delete]
        deleted = len(done) - len(moved)
        if moved:
            self._done(f"Moved {_plural(len(moved))} to the Trash", cause)
        if deleted:
            self._done(f"Deleted {_plural(deleted)}", cause)
        return {
            "moved": len(moved),
            "deleted": deleted,
            "previous": [_before(c.row) for c in moved],
        }

    # ── Helpers ──────────────────────────────────────────────────────────────

    async def _mail_rows(self, ids: list[str]) -> list[dict[str, Any]]:
        if not ids:
            raise Invalid("give the messages, by their ids from Find Messages")
        with self._db():
            rows = await self.mail.of_refs(ids)
        if missing := set(ids) - {r["ref"] for r in rows}:
            raise NotFound("no message {id}", id=repr(sorted(missing)[0]))
        return rows

    def _mail_target(self, s: MailState, ref: str) -> Folder:
        f = s.folder(ref)
        if f is None and ref.strip().lower() == "archive":
            f = next((x for x in s.folders if x.special == "all"), None)
        if f is None:
            raise NotFound("no folder {ref}", ref=repr(ref))
        if not f.selectable:
            raise Invalid("“{folder}” holds only folders", folder=f.full)
        return f

    def _change_words(
        self, read: bool | None, flagged: bool | None, folder: str, previous: Any, n: int
    ) -> str:
        if previous:
            return f"Put back {_plural(n)} as they were"
        said = [
            *([] if read is None else ["read" if read else "unread"]),
            *([] if flagged is None else ["flagged" if flagged else "not flagged"]),
        ]
        moved = f"Moved {_plural(n)} to “{folder.strip()}”" if folder.strip() else ""
        marked = f"Marked {_plural(n)} {' and '.join(said)}" if said else ""
        return "; ".join(x for x in (moved, marked) if x)

    # ── Sending the changes ──────────────────────────────────────────────────

    async def _change_mail(
        self, changes: dict[str, list[Change]], cause: Cause | None
    ) -> list[Change]:
        """Each account's changes sent and made in the index, or kept to send when its server
        can't be reached. Returns those that changed something."""
        done: list[Change] = []
        for account, wanted in changes.items():
            a = self._mail_account(account)
            real = [c for c in wanted if _changes_something(c)]
            if not real:
                continue
            async with self._mail_lock(a.id):
                await self._change_account_mail(a, real)
            done += real
            self._mail_changed(a.id, None, "updated", cause)
            self._folders_changed(a.id)
        return done

    async def _change_account_mail(self, a: Account, changes: list[Change]) -> None:
        s = self.mail_states.get(a.id)
        pending = {p.ref: p for p in s.pending}
        for c in changes:
            if not c.row["uid"] and c.row["ref"] not in pending:
                raise Invalid(
                    "“{subject}” was just moved and its new place isn't known yet: try again after "
                    "the next sync",
                    subject=c.row.get("subject") or "A message",
                )
        session: Connection | None = None
        try:
            session = await self._mail_open(a)
        except (MailError, Invalid) as e:
            self.log.warning(f"Not synced, sent with the next sync: {e}", source="jig")
        try:
            groups: dict[str, list[Change]] = defaultdict(list)
            queued = []  # messages with changes kept to send already: joined to them
            for c in changes:
                if c.row["ref"] in pending:
                    _pend(pending, c)
                    queued.append(c)
                else:
                    groups[c.row["folder"]].append(c)
            await self._index_pending(queued)
            for path, group in groups.items():
                if session is not None:
                    try:
                        await self._send_group(a.id, s, session, path, group)
                        continue
                    except Refused as e:
                        raise Invalid(str(e)) from e
                    except MailError as e:  # the connection went: the rest wait
                        self.log.warning(f"Not synced, sent with the next sync: {e}", source="jig")
                        session = None
                for c in group:
                    _pend(pending, c)
                await self._index_pending(group)
        finally:
            if session is not None:
                await session.close()
            fresh = self.mail_states.get(a.id)
            fresh.pending = list(pending.values())
            self.mail_states.save(fresh)

    async def _send_group(
        self, account: str, s: MailState, session: Connection, path: str, group: list[Change]
    ) -> None:
        """One folder's changes sent, then made in the index."""
        f = s.folder(path)
        if f is None:
            raise Invalid("its folder, {path}, is gone", path=repr(path))
        new = await self._send_to_folder(session, s, f, [(c.row["uid"], c) for c in group])
        await self._index_sent(account, group, new)

    async def _send_to_folder(
        self, session: Connection, s: MailState, f: Folder, items: list[tuple[Any, Any]]
    ) -> dict[Any, Any]:
        """Flags, moves and deletions of one folder's messages (each a UID and what's to
        change: a Change or a Pending); each moved one's new UID where the server says."""
        await session.select(f, None, None)
        for field in ("read", "flagged"):
            for on in (True, False):
                uids = [u for u, c in items if getattr(c, field) is on]
                if uids:
                    await session.store(uids, field, on)
        new: dict[Any, Any] = {}
        moves: dict[str, list[int]] = defaultdict(list)
        for u, c in items:
            if c.to and not c.delete:
                moves[c.to].append(u)
        for to, uids in moves.items():
            dest = s.folder(to)
            if dest is None:
                raise Refused("the folder {to} is gone", to=repr(to))
            new |= await session.move(uids, dest)
        if gone := [u for u, c in items if c.delete]:
            await session.expunge(gone)
        return new

    async def _index_sent(self, account: str, group: list[Change], new: dict[Any, Any]) -> None:
        merges, gone = [], []
        for c in group:
            if c.delete:
                gone.append(c.row["ref"])
                continue
            fields: dict[str, Any] = {"unsynced": False, **_flags(c)}
            if c.to:
                fields |= {"folder": c.to, "uid": new.get(c.row["uid"], 0)}
            merges.append({"ref": c.row["ref"], "fields": fields})
        with self._db():
            await self.mail.merge_many(merges)
            await self.mail.delete_many(gone)
        self.mail_bodies.drop(gone)

    async def _index_pending(self, group: list[Change]) -> None:
        """Changes kept to send made in the index meanwhile, marked Not Synced."""
        merges, gone = [], []
        for c in group:
            if c.delete:
                gone.append(c.row["ref"])
                continue
            fields: dict[str, Any] = {"unsynced": True, **_flags(c)}
            if c.to:  # a JMAP Email keeps its id as it moves
                fields |= {
                    "folder": c.to,
                    "uid": 0 if isinstance(c.row["uid"], int) else c.row["uid"],
                }
            merges.append({"ref": c.row["ref"], "fields": fields})
        with self._db():
            await self.mail.merge_many(merges)
            await self.mail.delete_many(gone)

    async def _send_pending(self, account: str, session: Connection) -> None:
        """The changes kept while the server couldn't be reached, sent as a sync starts, a
        folder at a time; one the server refuses (its message or folder gone) is dropped."""
        s = self.mail_states.get(account)
        groups: dict[str, list[Pending]] = defaultdict(list)
        for p in s.pending:
            groups[p.folder].append(p)
        for path, group in groups.items():
            f = s.folder(path)
            try:
                if f is None:
                    raise Refused("its folder, {path}, is gone", path=repr(path))
                new = await self._send_to_folder(session, s, f, [(p.uid, p) for p in group])
            except Refused as e:
                self.log.warning(f"A change made while offline was dropped: {e}", source="jig")
                await self._refused_back(account, f, group, isinstance(session, JmapMail))
                new = None
            refs = [p.ref for p in group]
            if new is not None:
                merges = [
                    {
                        "ref": p.ref,
                        "fields": {"unsynced": False}
                        | ({"uid": new.get(p.uid, 0)} if p.to else {}),
                    }
                    for p in group
                    if not p.delete
                ]
                with self._db():
                    await self.mail.merge_many(merges)
                self.mail_bodies.drop([p.ref for p in group if p.delete])
            s = self.mail_states.get(account)
            s.pending = [p for p in s.pending if p.ref not in refs]
            self.mail_states.save(s)
        if groups:
            self._mail_changed(account, None, "synced", None)

    async def _refused_back(
        self, account: str, f: Folder | None, group: list[Pending], jmap: bool
    ) -> None:
        """A folder's changes the server refused, undone in the index: each message back where
        the server has it, and what the server has read again by the next sync (the folder's
        flags and the messages past those deleted, or over JMAP every folder), as some of the
        changes may have been made before it refused. A folder that's gone takes its own."""
        if f is None:
            with self._db():
                await self.mail.delete_many([p.ref for p in group])
            return
        back = [
            {"ref": p.ref, "fields": {"folder": p.folder, "uid": p.uid, "unsynced": False}}
            for p in group
            if not p.delete
        ]
        with self._db():
            await self.mail.merge_many(back)
        if jmap:
            s = self.mail_states.get(account)
            s.email_state = None
            self.mail_states.save(s)
            return
        deleted = [p.uid for p in group if p.delete and isinstance(p.uid, int)]
        last = min([f.last_uid, *(u - 1 for u in deleted)])
        self.mail_states.update_folder(account, f.path, modseq=None, last_uid=last)


def _changes_something(c: Change) -> bool:
    row = c.row
    if c.read is not None and c.read == bool(row.get("read")):
        c.read = None
    if c.flagged is not None and c.flagged == bool(row.get("flagged")):
        c.flagged = None
    if c.to == row["folder"]:
        c.to = None
    return c.delete or c.read is not None or c.flagged is not None or c.to is not None


def _flags(c: Change) -> dict[str, bool]:
    return {k: v for k, v in (("read", c.read), ("flagged", c.flagged)) if v is not None}


def _before(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["ref"],
        "folder": row["folder"],
        "read": bool(row.get("read")),
        "flagged": bool(row.get("flagged")),
    }


def _pend(pending: dict[str, Pending], c: Change) -> None:
    """A change kept to send: joined to the one kept for the message already, if there is."""
    row = c.row
    p = pending.get(row["ref"]) or Pending(ref=row["ref"], folder=row["folder"], uid=row["uid"])
    if c.read is not None:
        p.read = c.read
    if c.flagged is not None:
        p.flagged = c.flagged
    if c.delete:
        p.delete, p.to = True, None
    elif c.to:
        p.to = None if c.to == p.folder else c.to
    pending[row["ref"]] = p
