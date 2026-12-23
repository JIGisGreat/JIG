"""Forms on published pages (docs/library/sites/forms.md#forms): what a page's Form takes, as the
publish page described it; a visitor's submission checked against it; the proof of work a browser
does before sending one; and the inbox, a folder of submissions the public server writes and the
engine takes into the site's table. Shared by the public server, which must never import the
app, and the engine, so it keeps to the standard library and Pydantic."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
from datetime import date
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

# What a field holds, as the publish page names a control in a Form.
Kind = Literal[
    "text",
    "email",
    "url",
    "phone",
    "textarea",
    "number",
    "range",
    "select",
    "choice",
    "checkboxes",
    "checkbox",
    "date",
    "time",
]
# The most a field holds: a line, and lines; the most fields a form has, and options a field.
MOST_LINE = 1000
MOST_LINES = 10_000
MOST_FIELDS = 50
MOST_OPTIONS = 200
# The most a submission's body is, in bytes.
MOST_BODY = 64 * 1024
# A record's own fields, which no field is named (the publish page names them otherwise).
OWN = ("form", "page", "received")
# What a submission sends besides its fields: the form and page it's from, the challenge it
# proved and its proof, and the field a person never sees, which a bot fills in.
FORM, PAGE, TOKEN, NONCE, TRAP = "_jig_form", "_jig_page", "_jig_token", "_jig_nonce", "website"
# The proof of work: how many of its hash's first bits are zero, about 260,000 tries, under a
# second in a browser; how soon after its challenge a form may be sent, and how long after, in
# seconds.
BITS = 18
SOONEST = 3.0
LATEST = 2 * 3600.0
# The most submissions a site's inbox holds while the engine hasn't taken them.
MOST_WAITING = 1000
# The most a site's submissions table keeps: past it the engine marks the inbox full (`FULL`),
# and the public server takes no more until the owner deletes some.
MOST_KEPT = 10_000
# A full site is taken forms again only once it's this far under the cap, so the notice and the
# tray's aren't repeated with each deletion at it.
ROOM = 1000
FULL = ".full"

EMAIL = re.compile(r"^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$")
URL = re.compile(r"^https?://[^\s/]+\.[^\s]+$", re.IGNORECASE)
PHONE = re.compile(r"^\+?[0-9][0-9 ().-]{5,24}$")
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
COMPONENT = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
PART = re.compile(r"^[A-Za-z0-9._~-]+$")


class Refused(Exception):
    """A submission that isn't taken, and why, for the log of tests; a visitor sees only that it
    wasn't sent."""


class FormField(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    kind: Kind = "text"
    required: bool = False
    options: list[str] = Field(default_factory=list, max_length=MOST_OPTIONS)
    min: float | None = None
    max: float | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v or v.startswith("_jig_") or v == TRAP or v.lower() in OWN:
            raise ValueError(f"a form's field can't be named {v!r}")
        return v


# A web address a Form may send a visitor on to, whole, nothing in it a header can't hold.
WEB = re.compile(r"https?://[^\s\\<>\"']{1,2000}", re.IGNORECASE)


class Form(BaseModel):
    """A Form on a published page: its component's id, its name, where a visitor goes once it's
    sent (none, back to this one, saying so), and its fields. Where it goes is an address in the
    site, a page picked by target given as where it's published now
    (docs/library/sites/publishing.md#links-to-the-sites-pages), or a web address, the site's own
    choice."""

    id: str = Field(pattern=COMPONENT.pattern)
    name: str = "Form"
    then: str = ""
    fields: list[FormField] = Field(default_factory=list, max_length=MOST_FIELDS)

    @field_validator("then")
    @classmethod
    def _then(cls, v: str) -> str:
        if WEB.fullmatch(v.strip()):
            return v.strip()
        parts = [p for p in v.strip().split("/") if p]
        if any(p in (".", "..") or not PART.fullmatch(p) for p in parts):
            raise ValueError(
                f"a form's page to go to is an address in the site or the web's, not {v!r}"
            )
        return "/" + "".join(f"{p}/" for p in parts) if v.strip() else ""

    @field_validator("fields")
    @classmethod
    def _unique(cls, v: list[FormField]) -> list[FormField]:
        names = [f.name for f in v]
        if len(set(names)) != len(names):
            raise ValueError("a form's fields have names of their own")
        return v


def _one(field: FormField, got: list[str]) -> Any:
    """A field's value from what was sent for it, checked; None for nothing."""
    if field.kind == "checkboxes":
        chosen = [g for g in dict.fromkeys(got) if g]
        if any(c not in field.options for c in chosen):
            raise Refused(f"{field.name}: not one of its options")
        return chosen or None
    if field.kind == "checkbox":
        return bool(got and got[0])
    if len(got) > 1:
        raise Refused(f"{field.name}: sent more than once")
    text = (got[0] if got else "").strip()
    if field.kind != "textarea":
        text = " ".join(text.split())
    most = MOST_LINES if field.kind == "textarea" else MOST_LINE
    if len(text) > most:
        raise Refused(f"{field.name}: longer than {most}")
    if not text:
        return None
    if field.kind == "email" and not EMAIL.match(text):
        raise Refused(f"{field.name}: not an email address")
    if field.kind == "url" and not URL.match(text):
        raise Refused(f"{field.name}: not a web address")
    if field.kind == "phone" and not PHONE.match(text):
        raise Refused(f"{field.name}: not a phone number")
    if field.kind in ("select", "choice") and text not in field.options:
        raise Refused(f"{field.name}: not one of its options")
    if field.kind == "time" and not TIME.match(text):
        raise Refused(f"{field.name}: not a time")
    if field.kind == "date":
        try:
            date.fromisoformat(text)
        except ValueError:
            raise Refused(f"{field.name}: not a date") from None
    if field.kind in ("number", "range"):
        try:
            n = float(text)
        except ValueError:
            raise Refused(f"{field.name}: not a number") from None
        if n != n or n in (float("inf"), float("-inf")):
            raise Refused(f"{field.name}: not a number")
        if (field.min is not None and n < field.min) or (field.max is not None and n > field.max):
            raise Refused(f"{field.name}: out of its range")
        return int(n) if n.is_integer() else n
    return text


def checked(form: Form, sent: dict[str, list[str]]) -> dict[str, Any]:
    """A submission's fields, by name, checked against its form: what else was sent is left
    out; `Refused` for one that's wrong or leaves out what's required."""
    out: dict[str, Any] = {}
    for f in form.fields:
        value = _one(f, sent.get(f.name, []))
        if f.required and value in (None, False):
            raise Refused(f"{f.name}: required")
        out[f.name] = value
    return out


# ── The proof of work ─────────────────────────────────────────────────────────


def _signed(key: bytes, body: str) -> str:
    return hmac.new(key, body.encode(), hashlib.sha256).hexdigest()[:32]


def challenge(key: bytes, site: str, now: float) -> str:
    """A challenge for a visitor's browser to prove work on: the site, when it was asked for,
    something of its own, and the server's signature over them."""
    body = f"{site}.{int(now)}.{secrets.token_hex(8)}"
    return f"{body}.{_signed(key, body)}"


def worked(token: str, nonce: str) -> bool:
    """Whether `nonce` proves the work: the SHA-256 of `<token>:<nonce>` starts with `BITS` zero
    bits, as the site's script finds one."""
    if len(nonce) > 32:
        return False
    digest = hashlib.sha256(f"{token}:{nonce}".encode()).digest()
    return int.from_bytes(digest[:4], "big") >> (32 - BITS) == 0


def proved(key: bytes, token: str, nonce: str, site: str, now: float) -> float:
    """When a challenge was asked for, if this site's server signed it, it's neither too new
    nor too old, and `nonce` proves the work on it; `Refused` otherwise."""
    body, _, sig = token.rpartition(".")
    parts = body.split(".")
    if len(parts) != 3 or not hmac.compare_digest(sig, _signed(key, body)):
        raise Refused("a challenge this server didn't make")
    if parts[0] != site:
        raise Refused("another site's challenge")
    try:
        asked = float(parts[1])
    except ValueError:
        raise Refused("a challenge this server didn't make") from None
    if now - asked < SOONEST:
        raise Refused("sent too soon")
    if now - asked > LATEST:
        raise Refused("a challenge too old")
    if not worked(token, nonce):
        raise Refused("no proof of work")
    return asked


# ── The inbox ─────────────────────────────────────────────────────────────────


def inbox(folder: Path, sid: str) -> Path:
    """A site's inbox in the forms folder."""
    if not COMPONENT.fullmatch(sid):
        raise ValueError(f"invalid site id {sid!r}")
    return folder / sid


def put(folder: Path, sid: str, submission: dict[str, Any]) -> str:
    """A submission left in the site's inbox, written whole before it's named, so the engine
    never reads half of one; its id. `Refused` while the inbox is full."""
    box = inbox(folder, sid)
    box.mkdir(parents=True, exist_ok=True)
    if sum(1 for _ in box.glob("*.json")) >= MOST_WAITING:
        raise Refused("the inbox is full")
    sub_id = f"v{submission['at_ns']:x}{secrets.token_hex(4)}"
    data = json.dumps({**submission, "id": sub_id}, ensure_ascii=False).encode()
    part = box / f".{sub_id}.part"
    with open(part, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(part, box / f"{sub_id}.json")
    return sub_id


def is_full(folder: Path, sid: str) -> bool:
    """Whether the engine marked the site's submissions full."""
    return (inbox(folder, sid) / FULL).exists()


def mark_full(folder: Path, sid: str, full: bool) -> bool:
    """Mark the site's submissions full or not; whether that changed anything."""
    marker = inbox(folder, sid) / FULL
    if full == marker.exists():
        return False
    if full:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("")
    else:
        marker.unlink(missing_ok=True)
    return True


def marked_full(folder: Path) -> list[str]:
    """The sites whose submissions are marked full."""
    if not folder.is_dir():
        return []
    return sorted(
        p.parent.name for p in folder.glob(f"*/{FULL}") if COMPONENT.fullmatch(p.parent.name)
    )


def waiting(folder: Path) -> list[tuple[str, Path]]:
    """Every submission waiting, by site id, the oldest first in each."""
    if not folder.is_dir():
        return []
    out: list[tuple[str, Path]] = []
    for box in sorted(p for p in folder.iterdir() if p.is_dir() and COMPONENT.fullmatch(p.name)):
        out += [(box.name, f) for f in sorted(box.glob("*.json"))]
    return out
