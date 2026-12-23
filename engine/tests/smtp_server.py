"""A small SMTP server on the loopback for sending's tests
(docs/communication/mail/changing-and-sending.md#sending), in a thread of its own: it takes
`me@example.com` with the password `pw` and keeps each message it's given with its envelope;
`refuse` names addresses it won't take."""

from __future__ import annotations

import asyncio
import base64
import threading
from dataclasses import dataclass, field
from email import message_from_bytes, policy
from email.message import EmailMessage


@dataclass
class Sent:
    sender: str
    recipients: list[str]
    raw: bytes

    @property
    def message(self) -> EmailMessage:
        m = message_from_bytes(self.raw, policy=policy.default)
        assert isinstance(m, EmailMessage)
        return m


@dataclass
class SmtpServer:
    sent: list[Sent] = field(default_factory=list)
    refuse: set[str] = field(default_factory=set)
    port: int = 0

    def __post_init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.clients: set[asyncio.StreamWriter] = set()
        self.listening: asyncio.Server | None = None
        ready = threading.Event()
        self.thread = threading.Thread(target=self._run, args=(ready,), daemon=True)
        self.thread.start()
        ready.wait(5)

    @property
    def url(self) -> str:
        return f"smtp://127.0.0.1:{self.port}"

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
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(5)

    async def _serve(self, r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        self.clients.add(w)
        w.write(b"220 fake ESMTP\r\n")
        sender, to = "", []
        while line := (await r.readline()).decode().strip():
            word = line.split()[0].upper()
            if word in ("EHLO", "HELO"):
                w.write(b"250-fake\r\n250-8BITMIME\r\n250 AUTH PLAIN\r\n")
            elif word == "AUTH":
                _, user, secret = base64.b64decode(line.split()[2]).decode().split("\0")
                ok = (user, secret) == ("me@example.com", "pw")
                w.write(b"235 OK\r\n" if ok else b"535 5.7.8 Bad credentials\r\n")
            elif word == "MAIL":
                sender, to = line.split(":", 1)[1].split()[0].strip("<>"), []
                w.write(b"250 OK\r\n")
            elif word == "RCPT":
                who = line.split(":", 1)[1].split()[0].strip("<>")
                if who in self.refuse:
                    w.write(b"550 5.1.1 no such user\r\n")
                else:
                    to.append(who)
                    w.write(b"250 OK\r\n")
            elif word == "DATA":
                w.write(b"354 go ahead\r\n")
                await w.drain()
                data = bytearray()
                while (part := await r.readline()) != b".\r\n":
                    data += part[1:] if part.startswith(b"..") else part
                self.sent.append(Sent(sender, to, bytes(data)))
                w.write(b"250 OK queued\r\n")
            elif word in ("RSET", "NOOP"):
                w.write(b"250 OK\r\n")
            elif word == "QUIT":
                w.write(b"221 bye\r\n")
                await w.drain()
                break
            else:
                w.write(b"502 no\r\n")
            await w.drain()
        w.close()
