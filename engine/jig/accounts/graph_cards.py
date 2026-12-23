"""Outlook's contacts as vCard, and back (docs/communication/accounts.md#microsoft-graph): a Graph
contact becomes the fields JIG shows (`contacts/fields.py`), written as a vCard 3.0, and a vCard
read the same way becomes the Graph fields JIG sends. Both copies of a contact, JIG's and the
server's, are turned into Graph's fields the same way, so what's sent is only what differs, and
what Outlook has that JIG doesn't use (a middle name, a nickname, a spouse) is left alone.

Outlook has fewer places than vCard: three email addresses, one mobile number and any number of
home and business ones, a home, business and other address, one website, and no anniversary.
What has no place is named in `Outgoing.dropped`, kept in JIG and not sent. A birthday without
its year is kept in year 1604, as Outlook and Apple keep one; Graph gives a birthday as a time
in UTC, read as the day nearest it."""

from __future__ import annotations

import base64
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from ..contacts import fields as card_fields
from ..contacts import vcard

# The fields JIG reads of a contact, and asks Graph for.
SELECT = (
    "id,changeKey,displayName,givenName,surname,emailAddresses,mobilePhone,homePhones,"
    "businessPhones,homeAddress,businessAddress,otherAddress,companyName,jobTitle,birthday,"
    "personalNotes,businessHomePage,categories"
)
EMAILS = 3
NO_YEAR = "1604"
# Outlook's addresses by JIG's label, and a physicalAddress's parts by JIG's.
ADDRESSES = {"home": "homeAddress", "work": "businessAddress", "other": "otherAddress"}
PARTS = {
    "street": "street",
    "city": "city",
    "region": "state",
    "postcode": "postalCode",
    "country": "countryOrRegion",
}
PHONES = {"home": "homePhones", "work": "businessPhones"}
# Contacts' UIDs, made from their Graph ids, which can have characters a UID shouldn't.
SPACE = uuid.UUID("5c6f0a39-27a8-4f57-9f5e-2f3ad4b6f6a1")


@dataclass
class Outgoing:
    """A contact as Graph's fields, its photo (a `data:` address, or empty for none) and what has
    no place in Outlook, in words."""

    fields: dict[str, Any]
    photo: str = ""
    dropped: list[str] = field(default_factory=list)


def uid_of(id: str) -> str:
    return uuid.uuid5(SPACE, id).hex


def _birthday(value: Any) -> str:
    """Graph's birthday, a time in UTC, as the day nearest it: `YYYY-MM-DD`, or `--MM-DD`."""
    text = str(value or "").strip()
    if not text:
        return ""
    try:
        at = datetime.fromisoformat(text.replace("Z", "+00:00")[:25])
    except ValueError:
        return ""
    day = (at + timedelta(hours=12)).date() if at.tzinfo else at.date()
    shown = day.isoformat()
    return f"--{shown[5:]}" if shown.startswith(NO_YEAR) else shown


def to_fields(c: dict[str, Any], photo: str = "") -> dict[str, Any]:
    """What JIG shows of a Graph contact."""
    emails = [
        {"value": str(e.get("address") or "").strip(), "label": "other"}
        for e in c.get("emailAddresses") or []
        if isinstance(e, dict) and str(e.get("address") or "").strip()
    ]
    phones = [{"value": str(c["mobilePhone"]), "label": "mobile"}] if c.get("mobilePhone") else []
    for label, name in PHONES.items():
        phones += [{"value": str(p), "label": label} for p in c.get(name) or [] if p]
    addresses = []
    for label, name in ADDRESSES.items():
        there = c.get(name) or {}
        entry = {k: str(there.get(g) or "") for k, g in PARTS.items()}
        if any(entry.values()):
            addresses.append({**entry, "label": label})
    out = {
        "name": str(c.get("displayName") or ""),
        "given": str(c.get("givenName") or ""),
        "family": str(c.get("surname") or ""),
        "emails": emails,
        "phones": phones,
        "addresses": addresses,
        "organization": str(c.get("companyName") or ""),
        "title": str(c.get("jobTitle") or ""),
        "birthday": _birthday(c.get("birthday")),
        "websites": [str(c["businessHomePage"])] if c.get("businessHomePage") else [],
        "notes": str(c.get("personalNotes") or "").replace("\r\n", "\n"),
        "photo": photo,
        "groups": [str(g) for g in c.get("categories") or [] if g],
    }
    if not out["name"]:
        out["name"] = card_fields.shown(out)
    return out


def to_vcard(c: dict[str, Any], photo: str = "") -> str:
    """A Graph contact as a vCard 3.0, its UID made from its id."""
    return card_fields.written(to_fields(c, photo), None, uid_of(str(c.get("id") or "")))


def from_fields(f: dict[str, Any]) -> Outgoing:
    """JIG's fields as Graph's, every one there so a field taken away is cleared; what has no
    place in `dropped`."""
    dropped: list[str] = []
    emails = [e["value"] for e in f.get("emails") or []]
    if len(emails) > EMAILS:
        dropped.append(f"{len(emails) - EMAILS} email address(es) past the third")
    mobile = ""
    phones: dict[str, list[str]] = {name: [] for name in PHONES.values()}
    for p in f.get("phones") or []:
        label = p.get("label") or "other"
        if label == "mobile" and not mobile:
            mobile = p["value"]
        elif label in PHONES:
            phones[PHONES[label]].append(p["value"])
        else:
            dropped.append(f"a phone number labelled “{label}”")
    places: dict[str, dict[str, str]] = {name: {} for name in ADDRESSES.values()}
    for a in f.get("addresses") or []:
        name = ADDRESSES.get(a.get("label") or "other")
        if name is None or places[name]:
            dropped.append(f"an address labelled “{a.get('label') or 'other'}”")
            continue
        places[name] = {g: a.get(k) or "" for k, g in PARTS.items()}
    websites = list(f.get("websites") or [])
    if len(websites) > 1:
        dropped.append(f"{len(websites) - 1} website(s) past the first")
    if f.get("anniversary"):
        dropped.append("the anniversary")
    photo = str(f.get("photo") or "")
    if photo and not photo.startswith("data:"):
        dropped.append("a photo at a web address")
        photo = ""
    birthday = str(f.get("birthday") or "")
    if birthday.startswith("--"):
        birthday = f"{NO_YEAR}-{birthday[2:]}"
    out = {
        "displayName": f.get("name") or "",
        "givenName": f.get("given") or "",
        "surname": f.get("family") or "",
        "emailAddresses": [{"address": e, "name": e} for e in emails[:EMAILS]],
        "mobilePhone": mobile,
        **phones,
        **{name: {g: there.get(g, "") for g in PARTS.values()} for name, there in places.items()},
        "companyName": f.get("organization") or "",
        "jobTitle": f.get("title") or "",
        "birthday": f"{birthday}T11:59:00Z" if birthday else None,
        "personalNotes": f.get("notes") or "",
        "businessHomePage": websites[0] if websites else "",
        "categories": list(f.get("groups") or []),
    }
    return Outgoing(out, photo, dropped)


def from_vcard(text: str) -> Outgoing:
    """A vCard as Graph's fields. Raises `CardError` for one that can't be read."""
    return from_fields(card_fields.read(vcard.one(text)))


def photo_of(data: bytes, kind: str) -> str:
    """A photo's bytes as a `data:` address."""
    kind = kind.split(";")[0].strip().lower() or "image/jpeg"
    return f"data:{kind};base64,{base64.b64encode(data).decode()}"


def photo_bytes(photo: str) -> tuple[bytes, str]:
    """A `data:` photo's bytes and type."""
    m = re.match(r"^data:(image/[\w.+-]+);base64,(.*)$", photo, re.DOTALL)
    if m is None:
        raise ValueError("a photo sent to Outlook is a data:image/…;base64, address")
    return base64.b64decode(re.sub(r"\s+", "", m.group(2))), m.group(1)
