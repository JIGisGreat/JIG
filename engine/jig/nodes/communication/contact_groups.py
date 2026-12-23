"""Contacts' groups (docs/communication/contacts.md#contacts), through the same operations as
the Contacts editor: contacts added to a group or taken out, and a group renamed or deleted. A
group is vCard's CATEGORIES, kept by the contacts in it."""

from typing import Any

from ...node import Input, Node, Output, node

BOOKS = "A list of address books' ids or names, from List Address Books; [] for all"


@node(
    "communication.group_contacts",
    label="Group Contacts",
    category="Communication",
    side_effects="Changes contacts",
)
class GroupContacts(Node):
    """Add contacts to a group, take them out of one, or both at once (moving them from one to
    the other). Outputs how many changed."""

    contacts = Input("json", default=[], description="A list of contacts' ids, from Find Contacts")
    add = Input(str, default="", description="The group to add them to; empty for none")
    remove = Input(str, default="", description="The group to take them out of; empty for none")
    changed = Output(int)

    async def run(self, contacts: Any, add: str, remove: str) -> dict:
        done = await self.ctx.ops.group_contacts(contacts, add, remove, None, self.ctx.cause)
        return {"changed": done["changed"]}


@node(
    "communication.rename_group",
    label="Rename Group",
    category="Communication",
    side_effects="Changes contacts",
)
class RenameGroup(Node):
    """Rename a group in every contact that's in it, in Address Books; into a group of that name
    already, they join it. Outputs how many contacts changed."""

    group = Input(str, description="The group's name")
    new_name = Input(str, id="name", name="New Name", description="What to call it")
    address_books = Input("json", default=[], description=BOOKS)
    changed = Output(int)

    async def run(self, group: str, name: str, address_books: Any) -> dict:
        done = await self.ctx.ops.rename_group(group, name, address_books or None, self.ctx.cause)
        return {"changed": done["changed"]}


@node(
    "communication.delete_group",
    label="Delete Group",
    category="Communication",
    side_effects="Changes contacts",
)
class DeleteGroup(Node):
    """Take every contact in Address Books out of a group, which goes with them; the contacts
    stay. Outputs how many changed."""

    group = Input(str, description="The group's name")
    address_books = Input("json", default=[], description=BOOKS)
    changed = Output(int)

    async def run(self, group: str, address_books: Any) -> dict:
        done = await self.ctx.ops.delete_group(group, address_books or None, self.ctx.cause)
        return {"changed": done["changed"]}
