"""A small IMAP server on the loopback, in a thread of its own, for mail's tests
(docs/communication/mail/servers-and-syncing.md#syncing): folders with special uses, messages with
UIDs, flags and MODSEQs, UID SEARCH and UID FETCH, CONDSTORE and QRESYNC, and IDLE; UID STORE, MOVE,
COPY and EXPUNGE (UIDPLUS's COPYUID with them), APPEND, and folders made, renamed and deleted; each
extension able to be turned off. It takes `me@example.com` with the password `pw`. Tests change its
mail with `add`, `flag`, `expunge`, `renumber` and `make`, which tell a client in IDLE."""

from __future__ import annotations

import asyncio
import re
import threading
from collections.abc import Callable
from email import message_from_bytes, policy
from typing import Any

from mail_data import Box, Message, internal_date, message, structure

from jig.mail import imap

__all__ = ["ImapServer", "message"]

ACCOUNT = {"email": "me@example.com", "password": "pw"}


class ImapServer:
    def __init__(
        self,
        idle: bool = True,
        condstore: bool = True,
        qresync: bool = True,
        move: bool = True,
        uidplus: bool = True,
    ):
        self.idle, self.condstore, self.qresync = idle, condstore, qresync
        self.move, self.uidplus = move, uidplus
        self.modseq = 1
        self.boxes: dict[str, Box] = {
            "INBOX": Box(),
            "Sent": Box(special="\\Sent"),
            "Drafts": Box(special="\\Drafts"),
            "&AMk-t&AOk-": Box(),  # Été
            "[Gmail]/All Mail": Box(special="\\All"),
        }
        self.said: list[str] = []
        self.idlers: dict[asyncio.StreamWriter, str] = {}
        self.loop = asyncio.new_event_loop()
        # Its connections, closed as it stops.
        self.clients: set[asyncio.StreamWriter] = set()
        self.listening: asyncio.Server | None = None
        self.port = 0
        ready = threading.Event()
        self.thread = threading.Thread(target=self._run, args=(ready,), daemon=True)
        self.thread.start()
        ready.wait(5)

    @property
    def url(self) -> str:
        return f"imap://127.0.0.1:{self.port}"

    def _run(self, ready: threading.Event) -> None:
        asyncio.set_event_loop(self.loop)

        async def start() -> None:
            self.listening = await asyncio.start_server(self._serve, "127.0.0.1", 0)
            self.port = self.listening.sockets[0].getsockname()[1]
            ready.set()

        self.loop.run_until_complete(start())
        self.loop.run_forever()
        if self.listening is not None:
            self.listening.close()
        for w in self.clients:
            w.close()
        self.loop.run_until_complete(asyncio.sleep(0))
        self.loop.close()

    def stop(self) -> None:
        if self.loop.is_closed():
            return
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(5)

    # ── Changing its mail, from the test's thread ───────────────────────────

    def _call(self, fn: Callable[[], Any]) -> Any:
        async def run() -> Any:
            return fn()

        return asyncio.run_coroutine_threadsafe(run(), self.loop).result(5)

    def _tell(self, box: str, line: str) -> None:
        for w, where in list(self.idlers.items()):
            if where == box:
                w.write(f"* {line}\r\n".encode())

    def add(
        self, box: str, raw: bytes, flags: tuple[str, ...] = (), arrived: float | None = None
    ) -> int:
        """A message put in a box, arriving now or at `arrived`."""
        return self._call(lambda: self._put(box, raw, flags, arrived))

    def _put(self, box: str, raw: bytes, flags: tuple[str, ...], arrived: float | None) -> int:
        b = self.boxes[box]
        uid, b.uidnext = b.uidnext, b.uidnext + 1
        self.modseq += 1
        b.messages[uid] = Message(raw, set(flags), self.modseq)
        if arrived is not None:
            b.messages[uid].arrived = internal_date(arrived)
        self._tell(box, f"{len(b.messages)} EXISTS")
        return uid

    def flag(self, box: str, uid: int, flags: tuple[str, ...]) -> None:
        def go() -> None:
            self.modseq += 1
            m = self.boxes[box].messages[uid]
            m.flags, m.modseq = set(flags), self.modseq
            self._tell(box, f"{self.boxes[box].seq(uid)} FETCH (FLAGS ({' '.join(flags)}))")

        self._call(go)

    def expunge(self, box: str, uid: int) -> None:
        def go() -> None:
            b = self.boxes[box]
            seq = b.seq(uid)
            self.modseq += 1
            del b.messages[uid]
            b.expunged[uid] = self.modseq
            self._tell(box, f"{seq} EXPUNGE")

        self._call(go)

    def make(self, box: str, special: str = "") -> None:
        self._call(lambda: self.boxes.setdefault(box, Box(special=special)))

    def subjects(self, box: str) -> list[str]:
        """The subjects in a folder, by UID."""

        def go() -> list[str]:
            b = self.boxes[box]
            return [
                str(message_from_bytes(b.messages[u].raw, policy=policy.default)["Subject"])
                for u in sorted(b.messages)
            ]

        return self._call(go)

    def sources(self, box: str) -> list[bytes]:
        """The messages in a folder as they are, by UID."""
        return self._call(lambda: [m.raw for _, m in sorted(self.boxes[box].messages.items())])

    def flags(self, box: str) -> dict[str, set[str]]:
        """Each message's flags in a folder, by its subject."""

        def go() -> dict[str, set[str]]:
            b = self.boxes[box]
            return {
                str(message_from_bytes(m.raw, policy=policy.default)["Subject"]): set(m.flags)
                for m in b.messages.values()
            }

        return self._call(go)

    def renumber(self, box: str) -> None:
        """A new UIDVALIDITY: every message's UID means something else."""

        def go() -> None:
            b = self.boxes[box]
            b.uidvalidity += 1
            old = [b.messages[u] for u in sorted(b.messages)]
            b.messages = {100 + i: m for i, m in enumerate(old)}
            b.uidnext, b.expunged = 100 + len(old), {}

        self._call(go)

    # ── Serving ─────────────────────────────────────────────────────────────

    def caps(self) -> str:
        extra = [
            *(["IDLE"] if self.idle else []),
            *(["CONDSTORE"] if self.condstore else []),
            *(["ENABLE", "QRESYNC"] if self.qresync else []),
            *(["MOVE"] if self.move else []),
            *(["UIDPLUS"] if self.uidplus else []),
        ]
        return " ".join(["IMAP4rev1", "AUTH=XOAUTH2", *extra])

    async def _serve(self, r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        self.clients.add(w)
        w.write(b"* OK ready\r\n")
        selected: list[str] = [""]
        while line := (await r.readline()).decode().strip():
            self.said.append(line)
            tag, _, rest = line.partition(" ")
            command, _, args = rest.partition(" ")
            command = command.upper()
            if command == "UID":
                command, _, args = args.partition(" ")
                command = "UID " + command.upper()
            if command == "LOGOUT":
                w.write(f"* BYE\r\n{tag} OK bye\r\n".encode())
                await w.drain()
                break
            if command == "IDLE" and self.idle:
                w.write(b"+ idling\r\n")
                self.idlers[w] = selected[0]
                await w.drain()
                await r.readline()  # DONE
                self.idlers.pop(w, None)
                w.write(f"{tag} OK idled\r\n".encode())
            elif command == "APPEND":
                w.write(b"+ go ahead\r\n")
                await w.drain()
                raw = await r.readexactly(int(args.rsplit("{", 1)[1].rstrip("}")))
                await r.readline()
                w.write(self._append(tag, args, raw))
            else:
                w.write(self._answer(tag, command, args, selected))
            await w.drain()
        self.idlers.pop(w, None)
        w.close()

    def _answer(self, tag: str, command: str, args: str, selected: list[str]) -> bytes:
        if command == "CAPABILITY":
            return f"* CAPABILITY {self.caps()}\r\n{tag} OK done\r\n".encode()
        if command == "LOGIN":
            user, _, password = args.partition(" ")
            ok = (user.strip('"'), password.strip('"')) == ("me@example.com", "pw")
            return f"{tag} {'OK in' if ok else 'NO [AUTHENTICATIONFAILED] wrong'}\r\n".encode()
        if command == "ENABLE":
            return f"* ENABLED QRESYNC\r\n{tag} OK enabled\r\n".encode()
        if command == "NOOP":
            return f"{tag} OK noop\r\n".encode()
        if command == "LIST":
            out = "".join(
                f'* LIST (\\HasNoChildren{" " + b.special if b.special else ""}) "/" "{name}"\r\n'
                for name, b in self.boxes.items()
            )
            return f"{out}{tag} OK listed\r\n".encode()
        if command == "SELECT":
            return self._select(tag, args, selected)
        if command == "UID SEARCH":
            return self._search(tag, args, selected[0])
        if command == "UID FETCH":
            return self._fetch(tag, args, selected[0])
        if command == "UID STORE":
            return self._store(tag, args, selected[0])
        if command in ("UID MOVE", "UID COPY") and (self.move or command == "UID COPY"):
            return self._copy(tag, args, selected[0], command == "UID MOVE")
        if command == "EXPUNGE" or (command == "UID EXPUNGE" and self.uidplus):
            return self._expunge_deleted(tag, args if command == "UID EXPUNGE" else "", selected[0])
        if command in ("CREATE", "RENAME", "DELETE"):
            return self._folders(tag, command, args)
        return f"{tag} BAD unknown\r\n".encode()

    def _append(self, tag: str, args: str, raw: bytes) -> bytes:
        name = re.match(r'"((?:[^"\\]|\\.)*)"', args)
        flags = re.search(r"\(([^)]*)\)", args)
        box = name.group(1) if name else args.split()[0]
        if box not in self.boxes:
            return f"{tag} NO [TRYCREATE] no such folder\r\n".encode()
        uid = self._put(box, raw, tuple(flags.group(1).split()) if flags else (), None)
        said = f"[APPENDUID {self.boxes[box].uidvalidity} {uid}] " if self.uidplus else ""
        return f"{tag} OK {said}appended\r\n".encode()

    def _store(self, tag: str, args: str, box: str) -> bytes:
        b = self.boxes[box]
        given, how, flags = args.split(" ", 2)
        names = set(flags.strip("()").split())
        self.modseq += 1
        for uid in b.uids(given):
            m = b.messages[uid]
            m.flags = m.flags | names if how.startswith("+") else m.flags - names
            m.modseq = self.modseq
        return f"{tag} OK stored\r\n".encode()

    def _copy(self, tag: str, args: str, box: str, moving: bool) -> bytes:
        b = self.boxes[box]
        given, _, to = args.partition(" ")
        to = to.strip('"')
        if to not in self.boxes:
            return f"{tag} NO [TRYCREATE] no such folder\r\n".encode()
        dest = self.boxes[to]
        old, new = [], []
        for uid in b.uids(given):
            m = b.messages[uid]
            self.modseq += 1
            dest.messages[dest.uidnext] = Message(m.raw, set(m.flags), self.modseq, m.arrived)
            old.append(uid)
            new.append(dest.uidnext)
            dest.uidnext += 1
        said = f"[COPYUID {dest.uidvalidity} {imap.uid_set(old)} {imap.uid_set(new)}] "
        said = said if self.uidplus and old else ""
        if not moving:
            return f"{tag} OK {said}copied\r\n".encode()
        lines = [f"* OK {said}moving"] if said else []
        for uid in old:
            lines.append(f"* {b.seq(uid)} EXPUNGE")
            self.modseq += 1
            del b.messages[uid]
            b.expunged[uid] = self.modseq
        return ("\r\n".join([*lines, f"{tag} OK moved"]) + "\r\n").encode()

    def _expunge_deleted(self, tag: str, given: str, box: str) -> bytes:
        b = self.boxes[box]
        chosen = set(b.uids(given)) if given else set(b.messages)
        lines = []
        for uid in sorted(chosen, reverse=True):
            if "\\Deleted" in b.messages[uid].flags:
                lines.append(f"* {b.seq(uid)} EXPUNGE")
                self.modseq += 1
                del b.messages[uid]
                b.expunged[uid] = self.modseq
        return ("".join(x + "\r\n" for x in lines) + f"{tag} OK expunged\r\n").encode()

    def _folders(self, tag: str, command: str, args: str) -> bytes:
        names = re.findall(r'"((?:[^"\\]|\\.)*)"', args)
        if command == "CREATE":
            if names[0] in self.boxes:
                return f"{tag} NO [ALREADYEXISTS] there\r\n".encode()
            self.boxes[names[0]] = Box()
        elif names[0] not in self.boxes or names[0] == "INBOX":
            return f"{tag} NO [NONEXISTENT] no such folder\r\n".encode()
        elif command == "RENAME":
            for name in [n for n in self.boxes if n == names[0] or n.startswith(names[0] + "/")]:
                self.boxes[names[1] + name[len(names[0]) :]] = self.boxes.pop(name)
        else:
            del self.boxes[names[0]]
        return f"{tag} OK done\r\n".encode()

    def _select(self, tag: str, args: str, selected: list[str]) -> bytes:
        m = re.match(r'"((?:[^"\\]|\\.)*)"\s*(.*)$', args)
        name, extra = (m.group(1), m.group(2)) if m else (args.split()[0], "")
        if name not in self.boxes:
            return f"{tag} NO no such folder\r\n".encode()
        selected[0] = name
        b = self.boxes[name]
        out = [
            "* FLAGS (\\Seen \\Flagged \\Answered \\Draft \\Deleted)",
            f"* {len(b.messages)} EXISTS",
            f"* OK [UIDVALIDITY {b.uidvalidity}] valid",
            f"* OK [UIDNEXT {b.uidnext}] next",
        ]
        if self.condstore:
            out.append(f"* OK [HIGHESTMODSEQ {self.modseq}] modseq")
        q = re.search(r"QRESYNC \((\d+) (\d+)\)", extra)
        if q and self.qresync and int(q.group(1)) == b.uidvalidity:
            since = int(q.group(2))
            gone = [u for u, at in b.expunged.items() if at > since]
            if gone:
                out.append(f"* VANISHED (EARLIER) {imap.uid_set(gone)}")
            for uid in sorted(b.messages):
                msg = b.messages[uid]
                if msg.modseq > since:
                    flags = " ".join(sorted(msg.flags))
                    out.append(
                        f"* {b.seq(uid)} FETCH (UID {uid} FLAGS ({flags}) MODSEQ ({msg.modseq}))"
                    )
        return ("\r\n".join(out) + f"\r\n{tag} OK [READ-WRITE] selected\r\n").encode()

    def _search(self, tag: str, args: str, box: str) -> bytes:
        b = self.boxes[box]
        args = re.sub(r"^CHARSET \S+ ", "", args)
        if args.startswith("UID "):
            found = b.uids(args[4:])
        elif args.startswith("TEXT "):
            words = args[5:].strip('"').lower().encode()
            found = [u for u, m in b.messages.items() if words in m.raw.lower()]
        else:
            found = sorted(b.messages)
        return f"* SEARCH {' '.join(map(str, found))}\r\n{tag} OK searched\r\n".encode()

    def _fetch(self, tag: str, args: str, box: str) -> bytes:
        b = self.boxes[box]
        given, _, items = args.partition(" ")
        since = re.search(r"\(CHANGEDSINCE (\d+)\)", items)
        out = bytearray()
        for uid in b.uids(given):
            m = b.messages[uid]
            if since and m.modseq <= int(since.group(1)):
                continue
            parts = [f"UID {uid}".encode(), f"FLAGS ({' '.join(sorted(m.flags))})".encode()]
            if since or "MODSEQ" in items:
                parts.append(f"MODSEQ ({m.modseq})".encode())
            if "INTERNALDATE" in items:
                parts.append(f'INTERNALDATE "{m.arrived}"'.encode())
            if "RFC822.SIZE" in items:
                parts.append(f"RFC822.SIZE {len(m.raw)}".encode())
            if "BODYSTRUCTURE" in items:
                parsed = message_from_bytes(m.raw, policy=policy.default)
                parts.append(f"BODYSTRUCTURE {structure(parsed)}".encode())
            if h := re.search(r"BODY\.PEEK\[HEADER\.FIELDS \(([^)]*)\)\]", items):
                head = m.raw.split(b"\n\n", 1)[0].split(b"\r\n\r\n", 1)[0] + b"\r\n\r\n"
                parts.append(
                    f"BODY[HEADER.FIELDS ({h.group(1)})] {{{len(head)}}}\r\n".encode() + head
                )
            if "BODY.PEEK[]" in items:
                parts.append(f"BODY[] {{{len(m.raw)}}}\r\n".encode() + m.raw)
            out += f"* {b.seq(uid)} FETCH (".encode() + b" ".join(parts) + b")\r\n"
        return bytes(out) + f"{tag} OK fetched\r\n".encode()
