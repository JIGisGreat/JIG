"""Messages made to send or keep as drafts
(docs/communication/mail/changing-and-sending.md#sending), with Python's `email`: plain text in
UTF-8, the HTML beside it as `multipart/alternative` when there's some, attachments, and for a reply
or a forward, the threading headers, the subject's *Re:* or
*Fwd:*, and the message quoted or carried whole. Pure: the operations fetch what it needs."""

from __future__ import annotations

import contextlib
import html as markup
import json
import mimetypes
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email import message_from_bytes, policy
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import format_datetime, formataddr, getaddresses, make_msgid, parsedate_to_datetime
from typing import Any

# What a subject already starting with them needs no more of.
RE = re.compile(r"^\s*re\s*:", re.IGNORECASE)
FWD = re.compile(r"^\s*(fwd?|fw)\s*:", re.IGNORECASE)
ADDRESS = re.compile(r"^[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]+$")
# Line breaks and the other control characters a header can't hold, folded to a space: a subject
# or a name typed with one is sent on one line, as a task's title is kept.
BREAKS = re.compile("[\x00-\x1f\x7f\u2028\u2029]+")


@dataclass
class Original:
    """The message replied to or forwarded: its headers, text and source."""

    message_id: str
    references: list[str]
    sender: dict[str, str]
    reply_to: list[dict[str, str]]
    to: list[dict[str, str]]
    cc: list[dict[str, str]]
    subject: str
    date: str
    text: str
    raw: bytes = b""


@dataclass
class Draft:
    """What's to be sent, or kept as a draft."""

    sender: str
    to: list[dict[str, str]] = field(default_factory=list)
    cc: list[dict[str, str]] = field(default_factory=list)
    bcc: list[dict[str, str]] = field(default_factory=list)
    subject: str = ""
    text: str = ""
    html: str = ""
    files: list[tuple[str, bytes]] = field(default_factory=list)
    # A draft's own, carried into the one that replaces it: its attachments kept, and the
    # threading headers of the message it replies to.
    kept: list[EmailMessage] = field(default_factory=list)
    in_reply_to: str = ""
    references: str = ""


def valid(address: str) -> bool:
    return bool(ADDRESS.match(address))


def one_line(text: str) -> str:
    """`text` for a header: its line breaks and control characters folded to a space."""
    return BREAKS.sub(" ", text).strip()


def formatted(people: list[dict[str, str]]) -> str:
    return ", ".join(
        formataddr((one_line(p.get("name", "")), one_line(p["address"]))) for p in people
    )


def subject_for(subject: str, prefix: str) -> str:
    """`Re: Lunch`, `Fwd: Lunch`; a subject that has it already is left."""
    if (prefix == "Re" and RE.match(subject)) or (prefix == "Fwd" and FWD.match(subject)):
        return subject
    return f"{prefix}: {subject}".strip()


def quoted(o: Original) -> str:
    """The original below a reply, as Thunderbird quotes it."""
    who = o.sender.get("name") or o.sender.get("address") or "someone"
    when = _shown(o.date)
    lines = "\n".join(f"> {x}" if x else ">" for x in o.text.rstrip().splitlines())
    return f"On {when}, {who} wrote:\n{lines}" if when else f"{who} wrote:\n{lines}"


def forwarded(o: Original) -> str:
    """The original in a forward's text, as Thunderbird's Forward Inline has it."""
    rows = [
        ("Subject", o.subject),
        ("Date", o.date),
        ("From", formatted([o.sender]) if o.sender.get("address") else ""),
        ("To", formatted(o.to)),
        ("Cc", formatted(o.cc)),
    ]
    head = "\n".join(f"{k}: {v}" for k, v in rows if v)
    return f"-------- Forwarded Message --------\n{head}\n\n{o.text.rstrip()}"


def _shown(date: str) -> str:
    try:
        return parsedate_to_datetime(date).strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError, IndexError):
        return ""


def _html_of(text: str) -> str:
    return "<br>\n".join(markup.escape(x) for x in text.splitlines())


def build(
    d: Draft,
    domain: str,
    reply: Original | None = None,
    forward: Original | None = None,
    as_attachment: bool = False,
    quote: bool = True,
) -> EmailMessage:
    """The message, with a new Message-ID at `domain` and the date now."""
    m = EmailMessage()
    m["From"] = d.sender
    for name, people in (("To", d.to), ("Cc", d.cc), ("Bcc", d.bcc)):
        if people:
            m[name] = formatted(people)
    m["Subject"] = one_line(d.subject)
    m["Date"] = format_datetime(datetime.now(UTC))
    m["Message-ID"] = make_msgid(domain=domain or None)
    text, html = d.text, d.html
    tail = ""
    if reply is not None:
        if reply.message_id:
            m["In-Reply-To"] = reply.message_id
            m["References"] = " ".join([*reply.references, reply.message_id])
        if quote:
            tail = quoted(reply)
    elif d.in_reply_to:
        m["In-Reply-To"] = d.in_reply_to
        if d.references:
            m["References"] = d.references
    if forward is not None and not as_attachment:
        tail = forwarded(forward)
    if tail:
        text = f"{text.rstrip()}\n\n{tail}\n" if text.strip() else f"{tail}\n"
        if html:
            html = f"{html}\n<blockquote>{_html_of(tail)}</blockquote>"
    m.set_content(text or "\n")
    if html:
        m.add_alternative(html, subtype="html")
    for part in d.kept:
        _keep(m, part)
    for name, data in d.files:
        name = one_line(name)
        kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
        main, sub = kind.split("/", 1)
        m.add_attachment(data, maintype=main, subtype=sub, filename=name)
    if forward is not None and as_attachment and forward.raw:
        whole = message_from_bytes(forward.raw, policy=policy.default)
        name = re.sub(r'[\\/:*?"<>|]+', "_", forward.subject or "message").strip() or "message"
        m.add_attachment(whole, filename=f"{name[:80]}.eml")
    return m


def _keep(m: EmailMessage, part: EmailMessage) -> None:
    """A draft's attachment, as it was, in the message replacing it."""
    name = part.get_filename() or "attachment"
    if part.get_content_type() == "message/rfc822":
        inner = part.get_content()
        if isinstance(inner, EmailMessage):
            m.add_attachment(inner, filename=name)
            return
    payload = part.get_payload(decode=True)
    data = payload if isinstance(payload, bytes) else b""
    main, sub = part.get_content_maintype(), part.get_content_subtype()
    m.add_attachment(data, maintype=main, subtype=sub, filename=name)


def carried(raw: bytes, dropped: list[str]) -> tuple[list[EmailMessage], str, str]:
    """What a draft carries into the one replacing it: its attachments but those named in
    `dropped`, its In-Reply-To and its References."""
    m = message_from_bytes(raw, policy=policy.default)
    assert isinstance(m, EmailMessage)
    gone = set(dropped)
    kept = [
        p
        for p in m.iter_attachments()
        if isinstance(p, EmailMessage) and (p.get_filename() or "attachment") not in gone
    ]
    return kept, str(m.get("In-Reply-To", "") or ""), str(m.get("References", "") or "")


def resent(raw: bytes) -> EmailMessage:
    """A draft's source, to send as it is: dated now."""
    m = message_from_bytes(raw, policy=policy.default)
    assert isinstance(m, EmailMessage)
    del m["Date"]
    m["Date"] = format_datetime(datetime.now(UTC))
    if "Message-ID" not in m:
        m["Message-ID"] = make_msgid()
    return m


def recipients(m: EmailMessage) -> list[dict[str, str]]:
    """Everyone a message goes to: To, Cc and Bcc."""
    values = [str(v) for k in ("To", "Cc", "Bcc") for v in m.get_all(k, [])]
    return [{"name": n, "address": a} for n, a in getaddresses(values) if a]


def domain_of(email: str) -> str:
    return email.rpartition("@")[2]


def sender_of(email: str) -> str:
    return str(Address(addr_spec=email)) if email else ""


def people(value: Any) -> list[Any]:
    """A recipients value as its items: a list as it is (or as JSON), a string's addresses and
    names (`Ana <ana@example.com>, Bo Lee`), a dict as one."""
    if isinstance(value, str) and value.strip().startswith(("[", "{")):
        # A list linked into a text input arrives as its JSON.
        with contextlib.suppress(ValueError):
            value = json.loads(value)
    if isinstance(value, dict):
        return [value]
    if isinstance(value, str):
        out: list[Any] = []
        for item in _split(value):
            if "@" not in item:  # a contact's name, as it's written
                out.append(item)
            else:
                out += [{"name": n, "address": a} for n, a in getaddresses([item]) if a]
        return out
    return list(value or [])


def _split(value: str) -> list[str]:
    """Text split at its commas, but those in quotes or angle brackets: `"Lee, Sam" <s@x>`."""
    parts, now, quoted, angled = [], "", False, False
    for ch in value:
        if ch == '"':
            quoted = not quoted
        elif ch in "<>" and not quoted:
            angled = ch == "<"
        elif ch in ",;" and not quoted and not angled:
            parts.append(now)
            now = ""
            continue
        now += ch
    return [x.strip() for x in [*parts, now] if x.strip()]
