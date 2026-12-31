"""Contacts: finding, making, changing and deleting them, and the birthdays the agenda shows
(docs/communication/contacts.md#contacts). Their address books are `address_books.py`'s."""

from __future__ import annotations

import base64
import calendar
import time as clock
import uuid
from datetime import date, datetime, time, timedelta
from typing import Any

from .. import images
from ..change_history import changed, entry, then
from ..contacts import AddressBook, CardError, contact_json, fields
from ..contacts.records import HISTORY_KEPT, content
from ..messages import Message, msg
from .base import Cause, Invalid, NotFound, OperationsBase
from .errors import ForGood

# How a change reads in a contact's history.
FIELD_WORDS = {
    "name": msg("the name"),
    "given": msg("the name"),
    "family": msg("the name"),
    "emails": msg("the email addresses"),
    "phones": msg("the phone numbers"),
    "addresses": msg("the addresses"),
    "organization": msg("the organization"),
    "title": msg("the job title"),
    "birthday": msg("the birthday"),
    "anniversary": msg("the anniversary"),
    "websites": msg("the websites"),
    "notes": msg("the notes"),
    "photo": msg("the photo"),
    "groups": msg("the groups"),
}
# The most contacts Find Contacts gives unless told.
FOUND = 50
# The most contacts asked for by id at once: a page of the Contacts editor's.
MOST_BY_ID = 500


def change_text(old: dict[str, Any], new: dict[str, Any]) -> Message | None:
    """ "Changed the name and the phone numbers", from a contact's fields before and after."""
    return changed(FIELD_WORDS, old, new)


def _renamed(before: dict[str, Any], given: dict[str, Any]) -> dict[str, Any]:
    """A name in parts changed: the name shown follows when it was the parts joined, as a
    contacts app's does."""
    if "name" in given or not ({"given", "family"} & set(given)):
        return given
    whole = " ".join(x for x in (before["given"], before["family"]) if x)
    parts = (given.get("given", before["given"]), given.get("family", before["family"]))
    new = " ".join(x for x in parts if x)
    return {**given, "name": new} if new and before["name"] in (whole, "") else given


class ContactOps(OperationsBase):
    def _book_ids(self, books: Any) -> list[str]:
        if isinstance(books, str):
            books = [x for x in books.split(",") if x.strip()]
        if not books:
            return list(self.address_books.items)
        return [self._address_book(str(b)).id for b in books]

    def _writable_book(self, b: AddressBook) -> AddressBook:
        if b.read_only:
            raise Invalid(
                "“{name}”'s server lets it only be read, so its contacts can't change", name=b.name
            )
        return b

    async def _contact_row(self, ref: str) -> dict[str, Any]:
        with self._db():
            row = await self.contacts.get(str(ref or "").strip())
        if row is None:
            raise NotFound("no contact {ref}", ref=repr(ref))
        return row

    def _contact_done(self, row: dict[str, Any], text: str, cause: Cause | None, action: str):
        name = row["data"]["name"] or "a contact"
        self._done(text.replace("{name}", name), cause, contact={"id": row["ref"], "name": name})
        self._contacts_changed(row["book"], cause, action, id=row["ref"])

    # ── Reading ──────────────────────────────────────────────────────────────

    async def find_contacts(
        self,
        search: str = "",
        group: str = "",
        address_books: Any = None,
        limit: int = FOUND,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Contacts with `search` in their names, email addresses, phone numbers or
        organization, closest first; every contact by name when it's empty. `group` keeps those
        in it, `address_books` those in them (all when empty). At most `limit` (0 for all), from
        `offset` on, the next page's start."""
        ids = self._book_ids(address_books)
        text = search.strip().lower()
        with self._db():
            rows = await self.contacts.listed(
                ids, group.strip(), text, max(0, limit), max(0, offset)
            )
        return [contact_json(r) for r in rows or []]

    async def contact_order(
        self, search: str = "", group: str = "", address_books: Any = None
    ) -> list[list[str]]:
        """What Find Contacts gives with no limit, in its order, as `[id, name, organization,
        address book]` each: what the Contacts editor lists, asking for the contacts themselves
        (`contacts_by_id`) as it shows them."""
        ids = self._book_ids(address_books)
        with self._db():
            return await self.contacts.order(ids, group.strip(), search.strip().lower()) or []

    async def contacts_by_id(self, ids: list[str]) -> list[dict[str, Any]]:
        """These contacts, as Find Contacts gives them, in this order; those not found left
        out."""
        refs = [str(x).strip() for x in ids if str(x).strip()][:MOST_BY_ID]
        with self._db():
            rows = await self.contacts.of_ids(refs)
        return [contact_json(r) for r in rows]

    async def contact_addresses(self) -> list[list[str]]:
        """Every contact's email addresses, as `[address, id, name]` each, lowercase: who Mail
        names as senders and recipients."""
        with self._db():
            rows = await self.contacts.addressed()
        out = []
        for r in rows or []:
            for a in r.get("emails") or []:
                if isinstance(a, str) and a.strip():
                    out.append([a.strip().lower(), r["ref"], r.get("name") or ""])
        return out

    async def get_contact(self, ref: str) -> dict[str, Any]:
        """A contact, with its photo (a `data:` or web address, or empty)."""
        return contact_json(await self._contact_row(ref), photo=True)

    async def contact_photo(self, ref: str) -> str:
        return (await self._contact_row(ref)).get("photo") or ""

    # ── Changing ─────────────────────────────────────────────────────────────

    def _given(self, data: dict[str, Any], cause: Cause | None) -> dict[str, Any]:
        photo = str(data.get("photo") or "").strip()
        if photo and not photo.startswith(("data:", "https://", "http://")):
            # A picture's path or image reference, made small and carried in the vCard.
            path = self.image_file(photo, cause=cause)
            try:
                data = {**data, "photo": images.for_contact(path.read_bytes(), path.name)}
            except images.NotAnImage as e:
                raise Invalid(str(e)) from e
        elif fields.photo_size(photo) > fields.PHOTO_MAX:
            # Too big to show: made small, as a picture's path is.
            try:
                _, comma, body = photo.partition(",")
                if not comma:
                    raise ValueError("it has no data after its type")
                picture = base64.b64decode(body)
                data = {**data, "photo": images.for_contact(picture, "The photo")}
            except (ValueError, images.NotAnImage) as e:
                raise Invalid("the photo can't be read: {why}", why=str(e)) from e
        try:
            return fields.taken(data)
        except CardError as e:
            raise Invalid(str(e)) from e

    async def create_contact(self, data: dict[str, Any], cause: Cause | None = None) -> dict:
        """A new contact in an address book (the first local one when none is named): its name,
        email addresses, phone numbers and the rest. An `id` brings one back with it, and `vcf`
        as it was (undo)."""
        data = dict(data)
        book = data.pop("address_book", None)
        b = self._writable_book(
            self._address_book(book) if book else self._default_address_book(cause)
        )
        ref = str(data.pop("id", None) or "").strip() or uuid.uuid4().hex
        put_back = str(data.pop("vcf", None) or "").strip()
        given = {} if put_back else self._given(data, cause)
        by = self._by(cause)
        with self._db():
            if await self.contacts.get(ref) is not None:
                raise ForGood("there's already a contact {ref}", ref=repr(ref))
            try:
                text = put_back or fields.written(given, None, ref, b.version)
                row = content(text, ref, b.id, by=by)
            except CardError as e:
                raise Invalid(str(e)) from e
            word = "Put back" if put_back else "Created"
            said = Message(msg("Put back") if put_back else msg("Created"))
            row["history"] = [entry(clock.time(), by, said)]
            if put_back:
                self._put_back_contact_on_server(b, row)
            row = await self.contacts.put(self._contact_outgoing(b, row, None))
        self._contact_done(row, f"{word} the contact “{{name}}” in “{b.name}”", cause, "created")
        return contact_json(row, photo=True)

    async def update_contact(
        self, ref: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Change a contact's fields, or move it to another address book (`address_book`).
        `vcf` puts its vCard back as it was (undo). Returns the contact with `previous`: its id,
        address book and vCard before, which `vcf` takes back."""
        row = await self._contact_row(ref)
        b = self._writable_book(self._address_book(row["book"]))
        changes = dict(changes)
        dest = b
        if book := changes.pop("address_book", None):
            dest = self._writable_book(self._address_book(book))
        new = self._rewritten(row, b, dest, changes, cause)
        new = self._contact_outgoing(dest, new, row)
        with self._db():
            saved = await self.contacts.put(new)
        if dest.id != b.id:
            self._contacts_changed(b.id, cause, "deleted", id=row["ref"])
        self._contact_done(saved, "Changed the contact “{name}”", cause, "updated")
        was = {"id": row["ref"], "address_book": row["book"], "vcf": row["vcf"]}
        return {**contact_json(saved, photo=True), "previous": was}

    def _rewritten(
        self,
        row: dict[str, Any],
        b: AddressBook,
        dest: AddressBook,
        changes: dict[str, Any],
        cause: Cause | None,
    ) -> dict[str, Any]:
        """The record of `row`, in `b`, with `changes` made and in `dest`, its history saying
        so; not written."""
        before = contact_json(row, photo=True)
        try:
            if put_back := str(changes.pop("vcf", None) or "").strip():
                if changes:
                    raise Invalid("vcf puts a contact back whole: give only its address book")
                text, words = put_back, Message("Put back as it was")
            else:
                given = _renamed(before, self._given(changes, cause))
                old = row["vcf"]
                if dest.id != b.id and row.get("version") != dest.version:
                    old = None  # written again in its new address book's version
                    given = {k: before[k] for k in fields.FIELDS} | given
                text = fields.written(given, old, row["uid"], dest.version)
                if old is None and "photo" not in changes:
                    text = fields.with_photo_of(row["vcf"], text)  # one too big to show
                words = change_text(before, {**before, **given})
            new = content(
                text,
                row["ref"],
                dest.id,
                history=row.get("history"),
                by=row.get("by"),
                created=row.get("created"),
            )
        except CardError as e:
            raise Invalid(str(e)) from e
        if new["uid"] != row["uid"]:
            raise Invalid("vcf is another contact's: a contact is put back with its own")
        if dest.id != b.id:
            words = then(Message("Moved to “{book}”", book=dest.name), words)
        if words:
            change = entry(clock.time(), self._by(cause), words)
            new["history"] = [change, *new["history"]][:HISTORY_KEPT]
        return new

    async def delete_contact(self, ref: str, cause: Cause | None = None) -> dict[str, Any]:
        """Delete a contact. Returns it with its `vcf`, so Create Contact can put it back."""
        row = await self._contact_row(ref)
        self._writable_book(self._address_book(row["book"]))
        with self._db():
            await self.contacts.delete(row["ref"])
        self._delete_contact_on_server(row)
        self._contact_done(row, "Deleted the contact “{name}”", cause, "deleted")
        return {**contact_json(row, photo=True), "vcf": row["vcf"]}

    # ── Birthdays (docs/communication/contacts.md#contacts) ──────────────────

    async def birthdays(self, lo: datetime, hi: datetime) -> list[dict[str, Any]]:
        """Contacts' birthdays in a range, as all-day agenda items: worked out from the contacts,
        never stored. A birthday on 29 February is the 28th in other years."""
        first, last = lo.date(), hi.date()
        with self._db():
            rows = await self.contacts.with_birthdays(
                list(self.address_books.items), _days(first, last)
            )
        out = []
        for r in rows or []:
            when = r["birthday"]
            month, day = int(when[-5:-3]), int(when[-2:])
            for year in range(first.year, last.year + 1):
                d = min(day, calendar.monthrange(year, month)[1])
                on = date(year, month, d)
                starts = datetime.combine(on, time(), tzinfo=lo.tzinfo)
                if not (starts < hi and starts + timedelta(days=1) > lo):
                    continue
                item = {
                    "kind": "birthday",
                    "id": r["ref"],
                    "title": r["name"],
                    "start": on.isoformat(),
                    "end": on.isoformat(),
                    "all_day": True,
                    "address_book": r["book"],
                }
                if not when.startswith("--"):
                    item["age"] = year - int(when[:4])
                out.append(item)
        return out


def _days(first: date, last: date) -> list[str] | None:
    """The birthdays (`MM-DD`) that fall from `first` to `last`, so only theirs are read; 29
    February's too when the 28th of a year without one is among them. None for a year or more:
    every day."""
    if (last - first).days >= 365:
        return None
    out: set[str] = set()
    on = first
    while on <= last:
        out.add(on.strftime("%m-%d"))
        if (on.month, on.day) == (2, 28) and not calendar.isleap(on.year):
            out.add("02-29")
        on += timedelta(days=1)
    return sorted(out)
