"""Mail for `mail_server.py`'s IMAP server: messages made as `email` writes them, a message's
BODYSTRUCTURE as much as the engine reads, and the server's folders and messages."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email import policy
from email.message import EmailMessage
from typing import Any


def message(
    subject: str,
    sender: str = "Ana Lima <ana@example.com>",
    to: str = "me@example.com",
    text: str = "Hello there",
    html: str = "",
    attachment: tuple[str, bytes] | None = None,
    date: str = "Mon, 09 Nov 2026 09:00:00 -0500",
    message_id: str = "",
    reply_to: str = "",
) -> bytes:
    m = EmailMessage()
    m["From"], m["To"], m["Subject"], m["Date"] = sender, to, subject, date
    m["Message-ID"] = message_id or f"<{abs(hash(subject))}@example.com>"
    if reply_to:
        m["In-Reply-To"] = m["References"] = reply_to
    m.set_content(text)
    if html:
        m.add_alternative(html, subtype="html")
    if attachment:
        m.add_attachment(
            attachment[1], maintype="application", subtype="pdf", filename=attachment[0]
        )
    return m.as_bytes(policy=policy.SMTP)


def structure(part: Any) -> str:
    """A message's BODYSTRUCTURE, as much of it as the engine reads."""
    if part.is_multipart():
        inner = "".join(structure(p) for p in part.get_payload())
        return f'({inner} "{part.get_content_subtype()}")'
    main, sub = part.get_content_maintype(), part.get_content_subtype()
    payload = str(part.get_payload())
    encoding = str(part.get("Content-Transfer-Encoding", "7bit"))
    name = part.get_filename()
    params = '("charset" "utf-8")' if main == "text" else f'("name" "{name}")' if name else "NIL"
    how = part.get_content_disposition()
    disposition = f'("{how}" ("filename" "{name}"))' if how and name else "NIL"
    head = f'("{main}" "{sub}" {params} NIL NIL "{encoding}" {len(payload.encode())}'
    if main == "text":
        return f"{head} {payload.count(chr(10))} NIL {disposition} NIL)"
    return f"{head} NIL {disposition} NIL)"


@dataclass
class Message:
    raw: bytes
    flags: set[str]
    modseq: int
    # INTERNALDATE: when it arrived, now unless given.
    arrived: str = field(default_factory=lambda: internal_date(time.time()))


def internal_date(at: float) -> str:
    """A time as IMAP's INTERNALDATE: "09-Nov-2026 09:00:05 +0000"."""
    return datetime.fromtimestamp(at, UTC).strftime("%d-%b-%Y %H:%M:%S +0000")


@dataclass
class Box:
    special: str = ""
    uidvalidity: int = 1
    uidnext: int = 1
    messages: dict[int, Message] = field(default_factory=dict)
    # UIDs expunged, and the MODSEQ each was expunged at, for QRESYNC.
    expunged: dict[int, int] = field(default_factory=dict)

    def seq(self, uid: int) -> int:
        return sorted(self.messages).index(uid) + 1

    def uids(self, given: str) -> list[int]:
        """The UIDs a set such as `1:3,7` or `5:*` names that it has."""
        top = max(self.messages, default=0)
        out: set[int] = set()
        for part in given.split(","):
            lo, _, hi = part.partition(":")
            a = top if lo == "*" else int(lo)
            z = top if hi == "*" else int(hi or lo)
            out |= {u for u in self.messages if min(a, z) <= u <= max(a, z)}
        return sorted(out)
