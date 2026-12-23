"""Address books (docs/communication/contacts.md#operations-and-nodes), through the same
operations as the Contacts editor: local and accounts' address books, syncing one, and vCard
files."""

from pathlib import Path
from typing import Any

from ...contacts import KINDS
from ...messages import Message
from ...node import Input, Items, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions
from ..common import FIELDS, FILE, FOLDER, changes_with, icon_field, if_exists_inputs, join, saved

BOOK = "An address book's id or name, from List Address Books"
ACCOUNT_URL = (
    "An account's address book's address on its server, as List Accounts' left_out or List "
    "Address Books gives it"
)


@suggestions("address_books")
async def address_book_ids(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [
        {"value": b["id"], "label": b["name"], "detail": Message(b["label"])}
        for b in await ops.list_address_books()
    ]


@node(
    "communication.list_address_books",
    label="List Address Books",
    category="Communication",
    cache=False,
)
class ListAddressBooks(Node):
    """Every address book: each one's id, name, colour, icon, kind (local, kept only in JIG; or
    account, one of an account's address books synced both ways over CardDAV every refresh
    minutes, with its account, account_name and unsent deletions), read_only, how many contacts
    it has, its groups (each name and how many contacts), and its last sync and error."""

    address_books = Output("json")
    ids = Output("json")

    async def run(self) -> dict:
        found = await self.ctx.ops.list_address_books()
        return {"address_books": found, "ids": [b["id"] for b in found]}


@node(
    "communication.create_address_book",
    label="Create Address Book",
    category="Communication",
    side_effects="Adds an address book",
)
class CreateAddressBook(Node):
    """A new address book: Local, its contacts kept only in JIG; or Account, one of an account's
    address books on its server, synced both ways (they're added when the account is ready, so
    this brings back one that was deleted, left out). Outputs its id."""

    kind = Input(
        "enum",
        options=list(KINDS.items()),
        default="local",
        description="local, or account for an account's address book",
    )
    book_name = Input(str, id="name", name="Name", default="Contacts", description="Its name")
    account = Input(
        str,
        suggest="accounts",
        description="The account whose address book it is, from List Accounts",
        usage_by_menu=("kind", ["account"]),
    )
    url = Input(str, name="URL", description=ACCOUNT_URL, usage_by_menu=("kind", ["account"]))
    address_book = Output(str)

    async def run(self, kind: str, name: str, account: str, url: str) -> dict:
        data = {
            "kind": kind,
            "name": name,
            "account": account.strip() if kind == "account" else None,
            "url": url.strip() if kind == "account" else None,
        }
        made = await self.ctx.ops.create_address_book(data, self.ctx.cause)
        return {"address_book": made["id"]}


@node(
    "communication.update_address_book",
    label="Update Address Book",
    category="Communication",
    side_effects="Changes an address book",
)
class UpdateAddressBook(Node):
    """Change an address book: the fields picked as sockets, and Changes, what to set (name;
    colour, primary, accent or #rrggbb; icon; refresh, minutes between an account's one's
    syncs). Its kind and address stay. Outputs its id."""

    address_book = Input(str, suggest="address_books", description=BOOK)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            Input(str, id="name", default="", description="The address book's name"),
            Input(str, id="colour", default="", description="primary, accent or #rrggbb"),
            icon_field(),
            Input(
                int,
                id="refresh",
                default=15,
                min=5,
                description="Minutes between an account's address book's syncs",
            ),
        ],
        description=FIELDS,
    )
    out = Output(str, id="address_book", name="Address Book")

    async def run(self, address_book: str, changes: Any, fields: dict[str, Any]) -> dict:
        done = await self.ctx.ops.update_address_book(
            address_book.strip(), changes_with(changes, fields), self.ctx.cause
        )
        return {"address_book": done["id"]}


@node(
    "communication.delete_address_book",
    label="Delete Address Book",
    category="Communication",
    side_effects="Deletes an address book and its contacts",
)
class DeleteAddressBook(Node):
    """Delete an address book and every contact in it. An account's is only left out of JIG,
    kept on its server and not added again (Create Address Book brings it back); its changes are
    sent first, and it fails if they can't be, unless Discard Unsent. Outputs its id and how
    many contacts went."""

    address_book = Input(str, suggest="address_books", description=BOOK)
    discard = Input(
        bool,
        name="Discard Unsent",
        default=False,
        description="Delete an account's even if its changes not yet sent can't go now, "
        "losing them",
    )
    out = Output(str, id="address_book", name="Address Book")
    contacts = Output(int)

    async def run(self, address_book: str, discard: bool) -> dict:
        gone = await self.ctx.ops.delete_address_book(address_book.strip(), self.ctx.cause, discard)
        return {"address_book": gone["id"], "contacts": gone["contacts"]}


@node(
    "communication.sync_address_book",
    label="Sync Address Book",
    category="Communication",
    icon="lucide:refresh-cw",
    side_effects="Syncs an account's address book",
    slow=True,
)
class SyncAddressBook(Node):
    """Sync an account's address book both ways now rather than when it's due: JIG's changes
    sent, then the server's taken. Outputs how many contacts were added, changed and removed
    here, how many changes were sent and how many conflicts kept the server's copy."""

    address_book = Input(str, suggest="address_books", description=BOOK)
    added = Output(int)
    changed = Output(int)
    removed = Output(int)
    sent = Output(int)
    conflicts = Output(int)

    async def run(self, address_book: str) -> dict:
        got = await self.ctx.ops.sync_address_book(address_book.strip(), self.ctx.cause)
        keys = ("added", "changed", "removed", "sent", "conflicts")
        return {k: got.get(k, 0) for k in keys}


@node(
    "communication.import_contacts",
    label="Import Contacts",
    category="Communication",
    side_effects="Adds or changes contacts",
)
class ImportContacts(Node):
    """Read a vCard (.vcf) file, or vCard text, into an address book. Contacts already in it,
    by their UID, are updated rather than doubled, so importing again is safe. Outputs how many
    contacts were added and changed."""

    address_book = Input(str, suggest="address_books", description=BOOK)
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(str, default="", subtype="file_path", folder="folder", description=FILE)
    text = Input(
        str,
        default="",
        multiline=True,
        description="vCard text to import instead of a file; empty to read the file",
    )
    out = Output(str, id="address_book", name="Address Book")
    added = Output(int)
    changed = Output(int)

    async def run(self, address_book: str, folder: str, file: str, text: str) -> dict:
        path = join(self.ctx, folder, file) if file.strip() and not text.strip() else ""
        got = await self.ctx.ops.import_contacts(address_book.strip(), path, text, self.ctx.cause)
        return {
            "address_book": got["address_book"],
            "added": got["added"],
            "changed": got["changed"],
        }


@node(
    "communication.export_contacts",
    label="Export Contacts",
    category="Communication",
    side_effects="Writes a file",
)
class ExportContacts(Node):
    """Write an address book's contacts to a vCard (.vcf) file, which other contacts apps
    import; or only Contacts, wherever they are. If the file is there, If Exists overwrites it,
    saves under the next numbered name or stops with an error. Outputs the file written: its
    path, folder and name."""

    address_book = Input(
        str, default="", suggest="address_books", description=BOOK + "; empty with Contacts"
    )
    contacts = Input(
        "json",
        default=[],
        description="A list of contacts' ids, from Find Contacts, to write only those; [] for "
        "the address book's",
    )
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str, default="contacts.vcf", subtype="file_path", folder="folder", description=FILE
    )
    if_exists, delimiter, padding = if_exists_inputs()
    written = Output(str, id="path", name="Path")
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)

    async def run(
        self,
        address_book: str,
        contacts: Any,
        folder: str,
        file: str,
        if_exists: str,
        delimiter: str,
        padding: int,
    ) -> dict:
        path = await self.ctx.ops.export_contacts(
            address_book.strip(),
            join(self.ctx, folder, file),
            self.ctx.cause,
            if_exists,
            padding,
            delimiter,
            contacts or None,
        )
        return saved(Path(path))
