"""A message's record (docs/communication/mail/servers-and-syncing.md#messages), from what a FETCH
gives without its body: its headers read with Python's `email` (RFC 2047 names and charsets), its
flags, and its attachments' names, types and sizes from its BODYSTRUCTURE."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from email import policy
from email.parser import BytesHeaderParser
from email.utils import getaddresses, parsedate_to_datetime
from typing import Any

from .imap import Value, number, text

# The headers each message's record is made from.
HEADERS = "FROM TO CC REPLY-TO SUBJECT DATE MESSAGE-ID REFERENCES IN-REPLY-TO"
# What a sync asks for each new message.
ITEMS = f"(UID FLAGS INTERNALDATE RFC822.SIZE BODYSTRUCTURE BODY.PEEK[HEADER.FIELDS ({HEADERS})])"
FLAGS = {"\\seen": "read", "\\flagged": "flagged", "\\answered": "answered", "\\draft": "draft"}


def addresses(value: str) -> list[dict[str, str]]:
    """`Ana <ana@example.com>, bo@example.org` as `[{name, address}…]`."""
    out = []
    for name, address in getaddresses([value]):
        if address or name:
            out.append({"name": name, "address": address})
    return out


def address_list(value: Any) -> list[str]:
    """Email addresses given as a list or with commas between (`Ana <ana@lima.br>` too),
    lowercase, as Find Messages' Address and List Events' Attendee match them."""
    items = value.split(",") if isinstance(value, str) else list(value or [])
    found = (getaddresses([str(x)]) for x in items)
    return [a.strip().lower() for one in found for _, a in one if a.strip()]


def flags_of(v: Value) -> dict[str, Any]:
    """IMAP's flags as JIG's: read, flagged, answered and draft, and the server's keywords."""
    given = [text(f) for f in v] if isinstance(v, list) else []
    out: dict[str, Any] = {k: False for k in FLAGS.values()}
    keywords = []
    for f in given:
        if f.lower() in FLAGS:
            out[FLAGS[f.lower()]] = True
        elif f and not f.startswith("\\") and f != "$NotJunk":
            keywords.append(f)
    out["keywords"] = sorted(keywords)
    return out


def _when(value: str) -> float | None:
    try:
        d = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=UTC)
    return d.timestamp()


def _arrived(v: Value) -> float | None:
    try:
        return datetime.strptime(text(v), "%d-%b-%Y %H:%M:%S %z").timestamp()
    except ValueError:
        return None


def _params(v: Value) -> dict[str, str]:
    if not isinstance(v, list):
        return {}
    return {text(v[i]).lower(): text(v[i + 1]) for i in range(0, len(v) - 1, 2)}


def attachments(structure: Value) -> list[dict[str, Any]]:
    """The attachments a BODYSTRUCTURE lists: each part marked as one, or named and neither
    text nor a picture shown inline; its size as decoded."""
    out: list[dict[str, Any]] = []
    stack: list[Value] = [structure]
    while stack:
        part = stack.pop()
        if not isinstance(part, list) or not part:
            continue
        if isinstance(part[0], list):  # multipart: its parts, then its subtype
            stack.extend(reversed([p for p in part if isinstance(p, list)]))
            continue
        kind = f"{text(part[0])}/{text(part[1]) if len(part) > 1 else ''}".lower()
        params = _params(part[2]) if len(part) > 2 else {}
        encoding = text(part[5]).lower() if len(part) > 5 else ""
        size = number(part[6]) if len(part) > 6 else 0
        # Where the disposition is: after the lines for text, after the envelope, body and lines
        # for a message, else after the MD5.
        at = 9 if kind.startswith("text/") else 11 if kind == "message/rfc822" else 8
        disposition = part[at] if len(part) > at and isinstance(part[at], list) else []
        how = text(disposition[0]).lower() if disposition else ""
        name = (_params(disposition[1]) if len(disposition) > 1 else {}).get(
            "filename"
        ) or params.get("name", "")
        if how == "attachment" or (name and how != "inline" and not kind.startswith("text/")):
            out.append(
                {
                    "name": name or "attachment",
                    "type": kind,
                    "size": size * 3 // 4 if encoding == "base64" else size,
                }
            )
    return out


def record(account: str, folder: str, item: dict[str, Value]) -> dict[str, Any] | None:
    """A message's record from a FETCH's items, or None when it has no UID."""
    uid = number(item.get("UID"))
    if not uid:
        return None
    raw = next((v for k, v in item.items() if k.startswith("BODY[HEADER")), b"")
    h = BytesHeaderParser(policy=policy.default).parsebytes(raw if isinstance(raw, bytes) else b"")

    def header(name: str) -> str:
        try:
            return str(h.get(name, "") or "").strip()
        except (ValueError, IndexError):  # a header `email` can't read is left out
            return ""

    message_id = header("Message-ID")
    references = header("References").split()
    reply_to = header("In-Reply-To").split()
    thread = (references[:1] or reply_to[:1] or [message_id])[0]
    sender = addresses(header("From"))
    to, cc = addresses(header("To")), addresses(header("Cc"))
    subject = header("Subject")
    arrived = _arrived(item.get("INTERNALDATE"))
    files = attachments(item.get("BODYSTRUCTURE"))
    flags = flags_of(item.get("FLAGS"))
    return {
        "ref": uuid.uuid4().hex,
        "account": account,
        "folder": folder,
        "uid": uid,
        "message_id": message_id,
        "thread": thread,
        "from": sender,
        "to": to,
        "cc": cc,
        "reply_to": addresses(header("Reply-To")),
        "subject": subject,
        "date": _when(header("Date")) or arrived,
        "arrived": arrived,
        "size": number(item.get("RFC822.SIZE")),
        **flags,
        "attachments": files,
        "has_attachments": bool(files),
        "search": search_text(sender, to, cc, subject),
        "from_text": search_text(sender),
        "to_text": search_text(to, cc),
        "addresses": addresses_of(sender, to, cc),
        # The text of its body once it's been fetched, for search.
        "text": "",
    }


def search_text(*parts: Any) -> str:
    """What Find Messages' text matches in the index: names, addresses and the subject."""
    words: list[str] = []
    for p in parts:
        if isinstance(p, str):
            words.append(p)
        else:
            words.extend(f"{a['name']} {a['address']}" for a in p)
    return " ".join(w for w in words if w).lower()


def addresses_of(*people: list[dict[str, str]]) -> list[str]:
    """Everyone a message is from, to or copied to, by address, lowercase and once each:
    Find Messages' Address reads them through the `mail_addresses` index."""
    found = (a["address"].strip().lower() for group in people for a in group)
    return list(dict.fromkeys(a for a in found if a))


def iso(t: float | None) -> str | None:
    return datetime.fromtimestamp(t, UTC).isoformat() if t else None


def message_json(row: dict[str, Any]) -> dict[str, Any]:
    """A message as the API and nodes give it, without its body."""
    return {
        "id": row["ref"],
        "account": row["account"],
        "folder": row["folder"],
        "message_id": row.get("message_id", ""),
        "thread": row.get("thread", ""),
        "from": row["from"][0] if row.get("from") else {"name": "", "address": ""},
        "to": row.get("to") or [],
        "cc": row.get("cc") or [],
        "reply_to": row.get("reply_to") or [],
        "subject": row.get("subject", ""),
        "date": iso(row.get("date")),
        "arrived": iso(row.get("arrived")),
        "size": row.get("size", 0),
        "read": bool(row.get("read")),
        "flagged": bool(row.get("flagged")),
        "answered": bool(row.get("answered")),
        "draft": bool(row.get("draft")),
        "keywords": row.get("keywords") or [],
        "attachments": row.get("attachments") or [],
        # False while a change made in JIG waits to be sent (Not Synced).
        "synced": not row.get("unsynced"),
    }
