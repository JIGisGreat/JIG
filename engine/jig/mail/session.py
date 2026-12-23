"""A connection to an account's IMAP server
(docs/communication/mail/servers-and-syncing.md#syncing): its folders listed, one selected with what
changed since (CONDSTORE and QRESYNC, RFC 7162, where the server has them), messages searched and
fetched, and IDLE (RFC 2177) on the Inbox; and changes (#changing-mail): flags stored, messages
moved (MOVE, RFC 6851, else copied and expunged) or deleted, and folders made, renamed and deleted;
and messages appended (#sending). Signing in is `accounts/mail.py`'s."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Sequence
from dataclasses import dataclass, field
from typing import Any

import aioimaplib

from ..accounts import mail
from ..accounts.dav import Auth
from ..messages import msg
from . import imap
from .folders import Folder, listed
from .imap import uid_set

Lines = Sequence[bytes | bytearray]
FAILED = (OSError, TimeoutError, aioimaplib.AioImapException)
# What an IDLE push says that's worth a sync.
CHANGES = (b"EXISTS", b"EXPUNGE", b"FETCH", b"VANISHED")
# How much of what arrives aioimaplib is given at a time, in bytes.
SLICE = 4096
# The flags JIG changes, by the field each sets.
FLAGS = {"read": "\\Seen", "flagged": "\\Flagged", "answered": "\\Answered"}


class Refused(mail.MailError):
    """The server answered, but no: the connection is still good."""


@dataclass
class Selected:
    """A folder selected: what the server says of it, and with QRESYNC what changed since."""

    uidvalidity: int | None
    uidnext: int | None
    modseq: int | None
    exists: int
    vanished: list[int] = field(default_factory=list)
    changed: list[dict[str, Any]] = field(default_factory=list)


class Session:
    def __init__(self, c: aioimaplib.IMAP4, url: str):
        self.c = c
        self.url = url
        assert c.protocol is not None
        self.p = c.protocol
        self.qresync = False
        _sliced(self.p)

    @property
    def capabilities(self) -> set[str]:
        return {x.upper() for x in self.p.capabilities}

    @classmethod
    async def open(cls, url: str, auth: Auth) -> Session:
        s = cls(await mail.imap(url, auth), url)
        try:
            # What it can do once signed in, which may be more than it said before.
            await s._run(s.p.capability())
            caps = s.capabilities
            if "QRESYNC" in caps and "ENABLE" in caps:
                got = await s._run(s.p.simple_command("ENABLE", "QRESYNC"))
                s.qresync = got.result == "OK"
        except mail.MailError:
            await s.close()
            raise
        return s

    async def close(self) -> None:
        try:
            await asyncio.wait_for(self.c.logout(), 5)
        except FAILED:
            transport = self.p.transport
            if transport is not None:
                transport.close()

    async def _run(self, call: Awaitable[Any], what: str = "", **values: str) -> Any:
        """The server's answer to `call`; `what` refused, if it's given and the server
        refuses: a message with `{url}` and `{said}`, the server's words, and `values`."""
        try:
            got = await asyncio.wait_for(call, mail.TIMEOUT)
        except FAILED as e:
            raise mail.MailError(
                "{url} stopped answering ({type})", url=self.url, type=type(e).__name__
            ) from e
        if what and (got is None or got.result != "OK"):
            said = imap.text(got.lines[-1]) if got is not None and got.lines else "nothing"
            raise Refused(what, url=self.url, said=said[:200], **values)
        return got

    # ── Folders ─────────────────────────────────────────────────────────────

    async def folders(self) -> list[Folder]:
        got = await self._run(
            self.p.simple_command("LIST", '""', '"*"'),
            msg("{url} wouldn't list its folders: {said}"),
        )
        rows: list[list[bytes | bytearray]] = []
        for line in got.lines[:-1]:
            if isinstance(line, bytes) and line.startswith(b"("):
                rows.append([line])
            elif rows:
                rows[-1].append(line)
        return listed([[b"LIST", *imap.parse(r)] for r in rows])

    async def select(self, f: Folder, uidvalidity: int | None, modseq: int | None) -> Selected:
        """Select a folder, with QRESYNC's changes since `modseq` when the server has it and
        the folder is as it was (`uidvalidity`), else CONDSTORE's MODSEQ where it has that."""
        name = aioimaplib.quoted(f.path)
        caps = self.capabilities
        if self.qresync and uidvalidity and modseq:
            name += f" (QRESYNC ({uidvalidity} {modseq}))"
        elif "CONDSTORE" in caps or self.qresync:
            name += " (CONDSTORE)"
        got = await self._run(
            self.p.select(name), msg("{url} wouldn't open “{folder}”: {said}"), folder=f.full
        )
        said = imap.status(got.lines)
        return Selected(
            uidvalidity=said.get("UIDVALIDITY"),
            uidnext=said.get("UIDNEXT"),
            modseq=None if "NOMODSEQ" in said else said.get("HIGHESTMODSEQ"),
            exists=said.get("EXISTS", 0),
            vanished=imap.vanished(got.lines),
            changed=imap.fetched(got.lines),
        )

    # ── Messages ────────────────────────────────────────────────────────────

    async def search(self, *criteria: str, charset: str | None = None) -> list[int]:
        got = await self._run(
            self.p.search(*criteria, charset=charset, by_uid=True),
            msg("{url} wouldn't search the folder: {said}"),
        )
        # The last line is the server's word that it's done.
        return [u for line in got.lines[:-1] if isinstance(line, bytes) for u in _uids(line)]

    async def search_text(self, words: str) -> list[int]:
        """`UID SEARCH TEXT`: the server looks through what it keeps. Line breaks are spaces,
        as a quoted string can't hold them."""
        quoted = aioimaplib.quoted(" ".join(words.replace("\0", " ").split()))
        return await self.search("TEXT", quoted, charset=None if quoted.isascii() else "UTF-8")

    async def fetch(self, uids: str, items: str) -> list[dict[str, imap.Value]]:
        got = await self._run(
            self.p.fetch(uids, items, by_uid=True), msg("{url} wouldn't send the messages: {said}")
        )
        return imap.fetched(got.lines[:-1])

    async def body(self, uid: int) -> bytes | None:
        """A message's whole source, not marked as read; None when it's gone."""
        for item in await self.fetch(str(uid), "(UID BODY.PEEK[])"):
            if imap.number(item.get("UID")) == uid:
                raw = item.get("BODY[]")
                return raw if isinstance(raw, bytes) else b""
        return None

    # ── Changes ─────────────────────────────────────────────────────────────

    async def store(self, uids: list[int], field: str, on: bool) -> None:
        """A flag (`FLAGS`' field) set or cleared on messages of the folder selected."""
        sign = "+" if on else "-"
        await self._run(
            self.p.store(uid_set(uids), f"{sign}FLAGS.SILENT", f"({FLAGS[field]})", by_uid=True),
            msg("{url} wouldn't change the messages' flags: {said}"),
        )

    async def move(self, uids: list[int], to: Folder) -> dict[int, int]:
        """Messages of the folder selected moved to another; each one's new UID where the
        server says (UIDPLUS's COPYUID). Without MOVE they're copied, then deleted here."""
        name = aioimaplib.quoted(to.path)
        if "MOVE" in self.capabilities:
            got = await self._run(
                self.p.move(uid_set(uids), name, by_uid=True),
                msg("{url} wouldn't move them to “{folder}”: {said}"),
                folder=to.full,
            )
            return imap.copied(got.lines)
        got = await self._run(
            self.p.copy(uid_set(uids), name, by_uid=True),
            msg("{url} wouldn't copy them to “{folder}”: {said}"),
            folder=to.full,
        )
        await self.expunge(uids)
        return imap.copied(got.lines)

    async def expunge(self, uids: list[int]) -> None:
        """Messages of the folder selected deleted for good. Without UIDPLUS's UID EXPUNGE,
        every message marked deleted in the folder goes, as other apps do it."""
        await self._run(
            self.p.store(uid_set(uids), "+FLAGS.SILENT", "(\\Deleted)", by_uid=True),
            msg("{url} wouldn't delete the messages: {said}"),
        )
        if "UIDPLUS" in self.capabilities:
            await self._run(
                self.p.expunge(uid_set(uids), by_uid=True),
                msg("{url} wouldn't delete the messages: {said}"),
            )
        else:
            await self._run(self.p.expunge(), msg("{url} wouldn't delete the messages: {said}"))

    async def append(self, f: Folder, raw: bytes, flags: str) -> int | None:
        """A message put in a folder (a copy of one sent, a draft) with its flags; its UID
        where the server says (UIDPLUS's APPENDUID)."""
        got = await self._run(
            self.p.append(raw, aioimaplib.quoted(f.path), flags),
            msg("{url} wouldn't keep it in “{folder}”: {said}"),
            folder=f.full,
        )
        return imap.appended(got.lines)

    async def create(self, path: str) -> None:
        await self._run(
            self.p.simple_command("CREATE", aioimaplib.quoted(path)),
            msg("{url} wouldn't make the folder: {said}"),
        )

    async def rename(self, path: str, new: str) -> None:
        await self._run(
            self.p.simple_command("RENAME", aioimaplib.quoted(path), aioimaplib.quoted(new)),
            msg("{url} wouldn't rename the folder: {said}"),
        )

    async def delete(self, path: str) -> None:
        await self._run(
            self.p.simple_command("DELETE", aioimaplib.quoted(path)),
            msg("{url} wouldn't delete the folder: {said}"),
        )

    # ── IDLE ────────────────────────────────────────────────────────────────

    async def idle(self, timeout: float) -> bool:
        """Wait, with IDLE, until the server says the folder changed (True) or `timeout`
        passes (False)."""
        try:
            waiting = await asyncio.wait_for(self.c.idle_start(timeout), mail.TIMEOUT)
            pushed = await self.c.wait_server_push(timeout + 5)
            self.c.idle_done()
            await asyncio.wait_for(waiting, mail.TIMEOUT)
        except FAILED as e:
            raise mail.MailError(
                "{url} stopped answering ({type})", url=self.url, type=type(e).__name__
            ) from e
        if not isinstance(pushed, list):  # its time passed
            return False
        return any(isinstance(x, bytes) and any(w in x for w in CHANGES) for x in pushed)


def _sliced(p: aioimaplib.IMAP4ClientProtocol) -> None:
    """What arrives handed to aioimaplib a few kilobytes at a time: it takes each line with a
    call deeper, so a read holding a thousand short lines (a big MOVE's EXPUNGEs, QRESYNC's
    FETCHes) would run out of stack. TCP splits anywhere anyway, so it reads the same."""
    receive = p.data_received

    def received(data: bytes) -> None:
        for i in range(0, len(data), SLICE):
            receive(data[i : i + SLICE])

    setattr(p, "data_received", received)  # noqa: B010 — on this one connection


def _uids(line: bytes) -> list[int]:
    """A SEARCH line's UIDs, the word itself taken off by aioimaplib."""
    return imap.searched([b"SEARCH " + line.removeprefix(b"SEARCH")])
