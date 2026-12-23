"""New mail and the Mail received trigger
(docs/communication/mail/changing-and-sending.md#the-new-mail-trigger): whether a message is one a
trigger takes, the key it's fired for once by, and the event data it carries. Watching for it is
`operations/mail_triggers.py`'s."""

from __future__ import annotations

from typing import Any

from ..automations import Trigger
from .messages import iso

# How much of a message's text its event data carries.
TEXT_GIVEN = 20_000


def key(row: dict[str, Any]) -> str:
    """What a message is fired for once by: its account and Message-ID (its id without one)."""
    return f"{row['account']} {row.get('message_id') or row['ref']}"


def _sender(row: dict[str, Any]) -> dict[str, str]:
    people = row.get("from") or []
    return people[0] if people else {"name": "", "address": ""}


def from_matches(senders: list[str], address: str) -> bool:
    """Whether an address is one of `senders`: an address, or a domain (`@example.com` or
    `example.com`), any when there are none."""
    if not senders:
        return True
    address = address.strip().lower()
    domain = address.rpartition("@")[2]
    for s in senders:
        if s.startswith("@") or "@" not in s:
            if domain == s.lstrip("@"):
                return True
        elif address == s:
            return True
    return False


def subject_matches(t: Trigger, subject: str) -> bool:
    want = t.subject.strip().casefold()
    if not want:
        return True
    have = subject.strip().casefold()
    return have == want if t.subject_is else want in have


def matches(t: Trigger, row: dict[str, Any], account: tuple[str, str], folder: str | None) -> bool:
    """Whether a Mail received trigger takes a new message: in its folder (`folder`, the path
    the trigger's folder is in the account, None when it has none), of one of its accounts
    (`account`, the id and name; any when it names none), from its senders, with its subject."""
    if folder is None or row["folder"] != folder:
        return False
    if t.accounts and not (
        {account[0].lower(), account[1].lower()} & {a.lower() for a in t.accounts}
    ):
        return False
    return from_matches(t.senders, _sender(row)["address"]) and subject_matches(
        t, row.get("subject", "")
    )


def own(row: dict[str, Any], address: str) -> bool:
    """Whether a message is from the account's own address: what an automation sent from it, or
    the user's own mail, which a trigger on it would answer for ever."""
    mine = address.strip().lower()
    return bool(mine) and _sender(row)["address"].strip().lower() == mine


# What Precedence says of mass mail, which is never answered (RFC 3834 §3.1.8).
BULK = ("bulk", "junk", "list")


def automatic(headers: list[dict[str, Any]]) -> str | None:
    """Why a message wasn't sent by a person, from its headers, or None: an Auto-Submitted other
    than `no` (RFC 3834), or a Precedence of bulk, junk or list. A trigger doesn't run for one, so
    an automation that answers mail can't answer another's answers."""
    for h in headers:
        name, value = str(h.get("name", "")).lower(), str(h.get("value", "")).strip().lower()
        if name == "auto-submitted" and value.split(";")[0].strip() not in ("", "no"):
            return f"it's Auto-Submitted: {value}"
        if name == "precedence" and value in BULK:
            return f"its Precedence is {value}"
    return None


def event_data(row: dict[str, Any], text: str) -> dict[str, Any]:
    """What a message's trigger carries, for From trigger and an agent's message."""
    sender = _sender(row)
    return {
        "message": row["ref"],
        "from": sender["address"],
        "from_name": sender["name"],
        "to": ", ".join(p["address"] for p in row.get("to") or [] if p.get("address")),
        "subject": row.get("subject", ""),
        "date": iso(row.get("date")) or "",
        "account": row["account"],
        "folder": row["folder"],
        "text": text[:TEXT_GIVEN],
    }
