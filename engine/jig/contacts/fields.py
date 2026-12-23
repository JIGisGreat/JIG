"""A contact's fields to and from its vCard (docs/communication/contacts.md#contacts): `read`
gives what JIG shows, `written` puts changed fields over the copy last read or sent, each
property rewritten only when its field changed, so what JIG doesn't use (and how another app
wrote what it does) goes back as it came. vCard 3.0 and 4.0 are both read, and a contact is
written in its own version."""

from __future__ import annotations

import base64
import re
import time
import uuid
from datetime import date
from typing import Any

from .vcard import Card, CardError, Line, escaped, one, structured

PRODID = "-//JIG//Contacts//EN"
# The largest photo a contact shows, in bytes (QA-157): JIG's own are tens of kilobytes and Apple's
# and Google's a few hundred; 2 MB leaves room for a big one set elsewhere. A bigger one isn't
# shown or listed, and the vCard it came in is kept as it came.
PHOTO_MAX = 2 * 1024 * 1024
VERSIONS = ("3.0", "4.0")

# The labels JIG knows for each kind of entry; any other is the user's own, written as Apple's
# `X-ABLabel`, as Google and Apple read it.
LABELS: dict[str, tuple[str, ...]] = {
    "emails": ("home", "work", "other"),
    "phones": ("mobile", "home", "work", "fax", "pager", "other"),
    "addresses": ("home", "work", "other"),
}
# vCard's TYPE for each label JIG knows ("other" has none).
TYPE_OF = {"mobile": "cell", "home": "home", "work": "work", "fax": "fax", "pager": "pager"}
# Apple's own label words, `_$!<Mobile>!$_`, as JIG's.
APPLE = {"mobile": "mobile", "iphone": "mobile", "homefax": "fax", "workfax": "fax"}
# An address's parts in vCard's order after the PO box and extended address.
ADDRESS = ("street", "city", "region", "postcode", "country")
# What each field is written as: the properties it owns.
OWNS: dict[str, tuple[str, ...]] = {
    "name": ("FN",),
    "given": ("N",),
    "family": ("N",),
    "emails": ("EMAIL",),
    "phones": ("TEL",),
    "addresses": ("ADR",),
    "organization": ("ORG",),
    "title": ("TITLE",),
    "birthday": ("BDAY",),
    "anniversary": ("ANNIVERSARY", "X-ANNIVERSARY"),
    "websites": ("URL",),
    "notes": ("NOTE",),
    "photo": ("PHOTO",),
    "groups": ("CATEGORIES",),
}
FIELDS = tuple(OWNS)
LISTS = ("emails", "phones", "addresses", "websites", "groups")
DATE = re.compile(r"^(?:(\d{4})|--)-?(\d{2})-?(\d{2})")


# ── Reading ──────────────────────────────────────────────────────────────────


def _label(line: Line, labels: dict[str, str], kind: str) -> str:
    own = labels.get(line.group or "")
    if own:
        word = re.sub(r"^_\$!<(.*)>!\$_$", r"\1", own).strip()
        known = APPLE.get(word.lower(), word.lower())
        return known if known in LABELS[kind] else word
    types = line.types()
    for label, t in (("fax", "fax"), ("pager", "pager"), ("mobile", "cell")):
        if kind == "phones" and t in types:
            return label
    return next((x for x in ("home", "work") if x in types), "other")


def _date(line: Line | None) -> str:
    """A birthday or anniversary as `YYYY-MM-DD`, or `--MM-DD` without its year (Apple writes
    a year it leaves out as X-APPLE-OMIT-YEAR)."""
    if line is None:
        return ""
    m = DATE.match(line.value.strip())
    if m is None:
        return ""
    year, month, day = m.groups()
    if not _real(year, month, day):
        return ""
    omit = line.param("X-APPLE-OMIT-YEAR")
    if year and omit and omit[0] == year:
        year = None
    return f"{year}-{month}-{day}" if year else f"--{month}-{day}"


def _real(year: str | None, month: str, day: str) -> bool:
    """Whether a date is on the calendar: 29 February only in a leap year, or with no year."""
    try:
        date(int(year or 2000), int(month), int(day))
    except ValueError:
        return False
    return True


def photo_size(value: str) -> int:
    """About how many bytes a `data:` address's picture is, from its base64."""
    return (len(value) - value.find(",") - 1) * 3 // 4 if value.startswith("data:") else 0


def _photo(line: Line | None, limit: int | None = PHOTO_MAX) -> str:
    """A photo as a `data:` or web address; none when it's over `limit`, `PHOTO_MAX` unless None."""
    value = "".join(line.value.split()) if line else ""
    if not value or (limit is not None and len(value) * 3 // 4 > limit):
        return ""
    if line and [e for e in line.param("ENCODING") if e.lower() in ("b", "base64")]:
        kind = next((t for t in line.types() if t not in ("pref",)), "jpeg").removeprefix("image/")
        return f"data:image/{kind};base64,{value}"
    return value if re.match(r"^(data|https?):", value, re.IGNORECASE) else ""


def _anniversary(card: Card) -> Line | None:
    found = card.first("ANNIVERSARY") or card.first("X-ANNIVERSARY")
    if found is None:
        labels = card.labels()
        for x in card.all("X-ABDATE"):
            if "anniversary" in labels.get(x.group or "", "").lower():
                return x
    return found


def read(card: Card) -> dict[str, Any]:
    """What JIG shows of a vCard."""
    labels = card.labels()
    name_line = card.first("N")
    n = (name_line.parts() if name_line else []) + [""] * 5
    org = card.first("ORG")
    addresses = []
    for x in card.all("ADR"):
        parts = (x.parts() + [""] * 7)[2:7]
        entry: dict[str, str] = dict(zip(ADDRESS, parts, strict=True))
        addresses.append({**entry, "label": _label(x, labels, "addresses")})
    groups: list[str] = []
    for x in card.all("CATEGORIES"):
        groups += [g.strip() for g in x.items() if g.strip() and g.strip() not in groups]
    fn = card.first("FN")
    fields = {
        "name": fn.text().strip() if fn else "",
        "given": n[1].strip(),
        "family": n[0].strip(),
        "emails": [
            {"value": x.text().strip(), "label": _label(x, labels, "emails")}
            for x in card.all("EMAIL")
            if x.text().strip()
        ],
        "phones": [
            {"value": x.text().strip().removeprefix("tel:"), "label": _label(x, labels, "phones")}
            for x in card.all("TEL")
            if x.text().strip()
        ],
        "addresses": addresses,
        "organization": org.parts()[0].strip() if org else "",
        "title": title.text().strip() if (title := card.first("TITLE")) else "",
        "birthday": _date(card.first("BDAY")),
        "anniversary": _date(_anniversary(card)),
        "websites": [x.text().strip() for x in card.all("URL") if x.text().strip()],
        "notes": "\n\n".join(x.text() for x in card.all("NOTE")).strip(),
        "photo": _photo(card.first("PHOTO")),
        "groups": groups,
    }
    if not fields["name"]:
        fields["name"] = shown(fields)
    return fields


def shown(f: dict[str, Any]) -> str:
    """The name a contact without one shows: given and family, else its organization, else its
    first email address or phone number."""
    whole = " ".join(x for x in (f.get("given"), f.get("family")) if x)
    first = (f.get("emails") or f.get("phones") or [{}])[0].get("value", "")
    return whole or f.get("organization") or first or ""


def uid_of(card: Card) -> str:
    found = card.first("UID")
    return found.text().strip() if found else ""


# ── Writing ──────────────────────────────────────────────────────────────────


def _typed(label: str, kind: str, version: str, taken: set[str]) -> tuple[list, str | None]:
    """A labelled entry's TYPE parameters, or its group for a label of the user's own."""
    if label in LABELS[kind]:
        t = TYPE_OF.get(label)
        if t is None:
            return [], None
        return [("TYPE", [t.upper() if version == "3.0" else t])], None
    n = 1
    while f"item{n}" in taken:
        n += 1
    taken.add(f"item{n}")
    return [], f"item{n}"


def _date_value(text: str, version: str) -> str:
    m = DATE.match(text.strip())
    if m is None:
        raise CardError(
            "a date is YYYY-MM-DD, or --MM-DD without the year, not {text}", text=repr(text)
        )
    year, month, day = m.groups()
    if version == "3.0":
        return f"{year}-{month}-{day}" if year else f"--{month}-{day}"
    return f"{year}{month}{day}" if year else f"--{month}{day}"


def _photo_line(value: str, version: str) -> Line:
    m = re.match(r"^data:image/([\w.+-]+);base64,(.*)$", value, re.DOTALL)
    if version == "3.0" and m:
        base64.b64decode(m.group(2), validate=True)
        params = [("ENCODING", ["b"]), ("TYPE", [m.group(1).upper()])]
        return Line("PHOTO", m.group(2), params)
    if version == "3.0":
        return Line("PHOTO", value, [("VALUE", ["uri"])])
    return Line("PHOTO", value)


def _lines(card: Card, name: str, f: dict[str, Any], kept: dict[str, list[str]]) -> list[Line]:
    """The lines for one field (N for given and family), new."""
    v = card.version
    if name == "name":
        return [Line("FN", escaped(f["name"] or shown(f)))]
    if name in ("given", "family"):
        rest = (kept.get("N", []) + [""] * 5)[2:5]
        return [Line("N", structured([f["family"], f["given"], *rest]))]
    if name in ("emails", "phones", "addresses"):
        prop = {"emails": "EMAIL", "phones": "TEL", "addresses": "ADR"}[name]
        out: list[Line] = []
        taken = {x.group for x in card.lines if x.group}
        for e in f[name]:
            params, group = _typed(e.get("label") or "other", name, v, taken)
            if name == "addresses":
                value = structured(["", "", *(e.get(k, "") for k in ADDRESS)])
            else:
                value = escaped(e["value"])
            out.append(Line(prop, value, params, group))
            if group:
                out.append(Line("X-ABLABEL", escaped(e["label"]), [], group))
        return out
    if name == "organization":
        units = kept.get("ORG", [])[1:]
        return [Line("ORG", structured([f["organization"], *units]))] if f[name] else []
    if name in ("title", "notes"):
        prop = "TITLE" if name == "title" else "NOTE"
        return [Line(prop, escaped(f[name]))] if f[name] else []
    if name in ("birthday", "anniversary"):
        if not f[name]:
            return []
        prop = "BDAY" if name == "birthday" else ("ANNIVERSARY" if v == "4.0" else "X-ANNIVERSARY")
        return [Line(prop, _date_value(f[name], v))]
    if name == "websites":
        return [Line("URL", escaped(u)) for u in f[name]]
    if name == "photo":
        return [_photo_line(f[name], v)] if f[name] else []
    if name == "groups":
        return [Line("CATEGORIES", ",".join(escaped(g) for g in f[name]))] if f[name] else []
    raise KeyError(name)


def new_card(uid: str, version: str = "3.0") -> str:
    return f"BEGIN:VCARD\r\nVERSION:{version}\r\nPRODID:{PRODID}\r\nUID:{uid}\r\nEND:VCARD\r\n"


def written(fields: dict[str, Any], text: str | None, uid: str = "", version: str = "3.0") -> str:
    """`fields` over the vCard `text` (a new one with `uid` in `version` when None): each field
    that differs from what `text` reads as has its properties rewritten, in place of the first
    of them; the rest stay as they were. REV says when."""
    card = one(text or new_card(uid or uuid.uuid4().hex, version))
    before = read(card)
    changed = [k for k in FIELDS if k in fields and fields[k] != before[k]]
    if card.first("FN") is None and "name" not in changed:
        changed.insert(0, "name")  # vCard asks for one
    if card.version == "3.0" and card.first("N") is None and "given" not in changed:
        changed.append("given")  # and 3.0 for a name in parts too
    if not changed and text is not None:
        return text
    full = {**before, **fields}
    done: set[str] = set()
    for name in changed:
        props = OWNS[name]
        if props[0] in done:
            continue  # given and family are both N
        done.add(props[0])
        kept = {p: x.parts() for x in card.lines for p in props if x.name == p}
        gone = [x for x in card.lines if x.name in props]
        if name == "anniversary" and (old := _anniversary(card)) is not None and old not in gone:
            gone.append(old)
        at = card.lines.index(gone[0]) if gone else len(card.lines)
        new = _lines(card, name, full, kept)
        ids = {id(x) for x in gone}
        rest = [x for x in card.lines if id(x) not in ids]
        at -= sum(1 for x in card.lines[:at] if id(x) in ids)
        card.lines = rest[:at] + new + rest[at:]
    _drop_lone_labels(card)
    _stamp(card)
    return card.text()


def with_photo_of(old: str, text: str) -> str:
    """`text` with `old`'s PHOTO when it has none and `old`'s was too big to be a field."""
    was, card = one(old).first("PHOTO"), one(text)
    if was is None or card.first("PHOTO") or _photo(was) or not (value := _photo(was, None)):
        return text
    card.lines.append(_photo_line(value, card.version))
    return card.text()


def _drop_lone_labels(card: Card) -> None:
    """Labels whose group no other line has any more."""
    used = {x.group for x in card.lines if x.group and x.name != "X-ABLABEL"}
    card.lines = [x for x in card.lines if not (x.name == "X-ABLABEL" and x.group not in used)]


def _stamp(card: Card) -> None:
    rev = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    found = card.first("REV")
    if found is not None:
        found.value, found.params = rev, []
    else:
        card.lines.append(Line("REV", rev))


# ── What's given ─────────────────────────────────────────────────────────────


def _entries(kind: str, given: Any) -> list[dict[str, str]]:
    if given in (None, ""):
        return []
    if not isinstance(given, list):
        given = [given]
    out = []
    for e in given:
        if isinstance(e, str):
            e = {"street": e} if kind == "addresses" else {"value": e}
        if not isinstance(e, dict):
            raise CardError(
                "each of {kind} is text or an object, not {error}", kind=kind, error=repr(e)
            )
        label = str(e.get("label") or "other").strip()
        label = label.lower() if label.lower() in LABELS[kind] else label
        if kind == "addresses":
            entry = {k: str(e.get(k) or "").strip() for k in ADDRESS}
            if any(entry.values()):
                out.append({**entry, "label": label})
        elif value := str(e.get("value") or "").strip():
            out.append({"value": value, "label": label})
    return out


def _texts(given: Any, comma: bool) -> list[str]:
    if given in (None, ""):
        return []
    if isinstance(given, str):
        given = given.split(",") if comma else [given]
    if not isinstance(given, list):
        raise CardError("a list of text, not {given}", given=repr(given))
    return list(dict.fromkeys(str(x).strip() for x in given if str(x).strip()))


def taken(data: dict[str, Any]) -> dict[str, Any]:
    """A contact's fields as given to Create or Update Contact, checked: each list's entries as
    text or `{value, label}` (an address's parts), groups as a list or text with commas, dates
    as YYYY-MM-DD or --MM-DD, a photo as a `data:` or web address."""
    unknown = set(data) - set(FIELDS)
    if unknown:
        raise CardError("a contact has no {fields}", fields=", ".join(sorted(unknown)))
    out: dict[str, Any] = {}
    for k, v in data.items():
        if k in LABELS:
            out[k] = _entries(k, v)
        elif k in ("websites", "groups"):
            out[k] = _texts(v, comma=k == "groups")
            if k == "groups" and any("," in g for g in out[k]):
                raise CardError("a group's name has no commas, as vCard keeps them in a list")
        elif k in ("birthday", "anniversary"):
            text = str(v or "").strip()
            out[k] = _date(Line("BDAY", text)) if text else ""
            if text and not out[k]:
                raise CardError(
                    "a {field} is YYYY-MM-DD, or --MM-DD without the year, not {text}",
                    field=k,
                    text=repr(text),
                )
        elif k == "photo":
            text = re.sub(r"\s+", "", str(v or ""))
            if text and not re.match(r"^(data:image/[\w.+-]+;base64,|https?://)", text):
                raise CardError("a photo is a data:image/…;base64, address or a web address")
            out[k] = text
        else:
            out[k] = str(v or "").strip() if k != "notes" else str(v or "").strip("\n")
    return out
