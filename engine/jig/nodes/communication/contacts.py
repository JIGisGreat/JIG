"""Contacts (docs/communication/contacts.md#operations-and-nodes), through the same operations as
the Contacts editor: finding them, and making, changing and deleting them. A contact is named by
its id, as Find Contacts gives it."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ..common import FIELDS, changes_with

CONTACT = "A contact's id, from Find Contacts"
BOOK = "An address book's id or name, from List Address Books"
LABELLED = (
    "A list of {{value, label}}, or of text; label is {labels} or a label of your own, other "
    "when empty"
)
DATE = "YYYY-MM-DD, or --MM-DD without the year; empty for none"
CONTACT_FIELDS = (
    "Each contact's id, address_book, name (the name shown), given, family, emails and phones "
    "(each {value, label}), addresses (each {street, city, region, postcode, country, label}), "
    "organization, title, birthday and anniversary (YYYY-MM-DD, or --MM-DD), websites, notes, "
    "groups, has_photo and not_synced"
)


def _fields(new: bool) -> list[Input]:
    return [
        *(
            []
            if new
            else [
                Input(str, id="name", default="", description="The name shown"),
                Input(
                    "json",
                    id="emails",
                    default=[],
                    description=LABELLED.format(labels="home, work"),
                ),
                Input(
                    "json",
                    id="phones",
                    default=[],
                    description=LABELLED.format(labels="mobile, home, work, fax, pager"),
                ),
            ]
        ),
        Input(str, id="given", default="", description="The given name"),
        Input(str, id="family", default="", description="The family name", context="person"),
        Input(str, id="organization", default="", description="Where they work"),
        Input(str, id="title", default="", description="Their job title"),
        Input(
            "json",
            id="addresses",
            default=[],
            description="A list of {street, city, region, postcode, country, label}; label is "
            "home, work, other or one of your own",
        ),
        Input(str, id="birthday", default="", subtype="date", description=DATE),
        Input(str, id="anniversary", default="", subtype="date", description=DATE),
        Input("json", id="websites", default=[], description="A list of web addresses"),
        Input(str, id="notes", default="", multiline=True, description="Notes about them"),
        Input(
            str,
            id="photo",
            default="",
            description="A picture's path or image reference, a data:image/…;base64, address "
            "or a web address; empty for none",
        ),
        Input(
            "json",
            id="groups",
            default=[],
            description="A list of groups' names (vCard's categories), or text with commas",
        ),
        *(
            []
            if new
            else [Input(str, id="address_book", default="", description="Move it to this one")]
        ),
    ]


def checked(items: Any) -> list[dict[str, str]]:
    """Contacts, for the engine to tell those synced from a server, whose words may be anyone's
    (untrusted-content.md)."""
    given = items if isinstance(items, list) else [items]
    return [
        {"check": "contact", "book": str(c.get("address_book") or ""), "name": str(c.get("name"))}
        for c in given
        if isinstance(c, dict)
    ]


@node("communication.find_contacts", label="Find Contacts", category="Communication", cache=False)
class FindContacts(Node):
    """Contacts with Search in their names, email addresses, phone numbers or organization,
    closest first; every contact, by name, when Search is empty. Group keeps those in it.
    Outputs the contacts and how many; their photos come with Get Contact."""

    search = Input(str, default="", description="A name, email address, phone number or company")
    group = Input(str, default="", description="Only contacts in this group; empty for any")
    address_books = Input(
        "json",
        default=[],
        description="A list of address books' ids or names, from List Address Books; [] for all",
    )
    limit = Input(int, default=50, min=0, description="The most to give; 0 for all")
    offset = Input(
        int, default=0, min=0, description="How many to skip first: the next page starts at Limit"
    )
    contacts = Output("json", description=CONTACT_FIELDS)
    count = Output(int)

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return checked((outputs or {}).get("contacts"))

    async def run(
        self, search: str, group: str, address_books: Any, limit: int, offset: int
    ) -> dict:
        found = await self.ctx.ops.find_contacts(
            search, group, address_books or None, limit, offset
        )
        return {"contacts": found, "count": len(found)}


@node("communication.get_contact", label="Get Contact", category="Communication", cache=False)
class GetContact(Node):
    """One contact, with its photo and its history: who changed what."""

    contact = Input(str, description=CONTACT)
    out = Output("json", id="contact", name="Contact")

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return checked((outputs or {}).get("contact"))

    async def run(self, contact: str) -> dict:
        return {"contact": await self.ctx.ops.get_contact(contact.strip())}


@node(
    "communication.create_contact",
    label="Create Contact",
    category="Communication",
    side_effects="Adds a contact",
)
class CreateContact(Node):
    """A new contact in an address book, its first local one when Address Book is empty: its
    name, email addresses and phone numbers, and the fields picked as sockets. Outputs the
    contact and its id."""

    contact_name = Input(str, id="name", name="Name", default="", description="The name shown")
    emails = Input("json", default=[], description=LABELLED.format(labels="home, work"))
    phones = Input(
        "json", default=[], description=LABELLED.format(labels="mobile, home, work, fax, pager")
    )
    address_book = Input(
        str, default="", suggest="address_books", description=BOOK + "; empty for the first local"
    )
    fields = Items(fields=_fields(True), description=FIELDS)
    out = Output("json", id="contact", name="Contact")
    contact_id = Output(str, id="id", name="ID")

    async def run(
        self, name: str, emails: Any, phones: Any, address_book: str, fields: dict[str, Any]
    ) -> dict:
        data = {"name": name, "emails": emails, "phones": phones, **fields}
        data["address_book"] = address_book.strip() or None
        made = await self.ctx.ops.create_contact(data, self.ctx.cause)
        return {"contact": made, "id": made["id"]}


@node(
    "communication.update_contact",
    label="Update Contact",
    category="Communication",
    side_effects="Changes a contact",
)
class UpdateContact(Node):
    """Change a contact: the fields picked as sockets, and Changes, what to set (name, given,
    family; emails and phones, lists of {value, label}; addresses; organization, title;
    birthday, anniversary; websites; notes; photo; groups; address_book, to move it). A list
    given replaces the one there. Outputs the contact and its id."""

    contact = Input(str, description=CONTACT)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(fields=_fields(False), description=FIELDS)
    out = Output("json", id="contact", name="Contact")
    contact_id = Output(str, id="id", name="ID")

    async def run(self, contact: str, changes: Any, fields: dict[str, Any]) -> dict:
        done = await self.ctx.ops.update_contact(
            contact.strip(), changes_with(changes, fields), self.ctx.cause
        )
        done.pop("previous", None)
        return {"contact": done, "id": done["id"]}


@node(
    "communication.delete_contact",
    label="Delete Contact",
    category="Communication",
    side_effects="Deletes a contact",
)
class DeleteContact(Node):
    """Delete a contact. Outputs the id given."""

    contact = Input(str, description=CONTACT)
    out = Output(str, id="contact", name="Contact")

    async def run(self, contact: str) -> dict:
        await self.ctx.ops.delete_contact(contact.strip(), self.ctx.cause)
        return {"contact": contact.strip()}


MANY = "A list of contacts' ids, or of contacts, as Find Contacts gives them"
PREVIOUS = "Each changed contact's id, address_book and vcf before, for Restore Contacts"


def _ids(contacts: Any) -> list[str]:
    given = contacts if isinstance(contacts, list) else str(contacts or "").split(",")
    return [str(c.get("id") if isinstance(c, dict) else c) for c in given]


@node(
    "communication.delete_contacts",
    label="Delete Contacts",
    category="Communication",
    side_effects="Deletes contacts",
)
class DeleteContacts(Node):
    """Delete many contacts at once; those already gone are passed over. Outputs what Restore
    Contacts takes to bring them back, and how many."""

    contacts = Input("json", default=[], description=MANY)
    previous = Output("json", description=PREVIOUS)
    count = Output(int)

    async def run(self, contacts: Any) -> dict:
        done = await self.ctx.ops.delete_contacts(_ids(contacts), self.ctx.cause)
        return {"previous": done["previous"], "count": len(done["previous"])}


@node(
    "communication.move_contacts",
    label="Move Contacts",
    category="Communication",
    side_effects="Moves contacts",
)
class MoveContacts(Node):
    """Move many contacts to an address book at once; those in it already, or gone, are passed
    over. Outputs what Restore Contacts takes to move them back, and how many moved."""

    contacts = Input("json", default=[], description=MANY)
    address_book = Input(str, default="", suggest="address_books", description=BOOK)
    previous = Output("json", description=PREVIOUS)
    count = Output(int)

    async def run(self, contacts: Any, address_book: str) -> dict:
        done = await self.ctx.ops.move_contacts(
            _ids(contacts), address_book.strip(), self.ctx.cause
        )
        return {"previous": done["previous"], "count": len(done["previous"])}


@node(
    "communication.restore_contacts",
    label="Restore Contacts",
    category="Communication",
    side_effects="Changes contacts",
)
class RestoreContacts(Node):
    """Put contacts back as they were before Delete Contacts or Move Contacts: their vCards, in
    their address books. Outputs how many changed."""

    previous = Input("json", default=[], description=PREVIOUS)
    count = Output(int)

    async def run(self, previous: Any) -> dict:
        done = await self.ctx.ops.restore_contacts(previous, self.ctx.cause)
        return {"count": done["changed"]}
