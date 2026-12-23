"""Changing mail (docs/communication/mail/changing-and-sending.md#changing-mail), through the same
operations as the Mail editor: messages marked read or flagged, moved, deleted, and their
attachments saved; folders made, renamed and deleted. Each is a side effect, asked about when an
agent calls it."""

from pathlib import Path
from typing import Any

from ...node import Input, Node, Output, node
from ..common import FOLDER as SAVE_FOLDER
from ..common import if_exists_inputs, join
from .mail import ACCOUNT, FOLDER, MESSAGE

MESSAGES = "A list of messages' ids, from Find Messages"
CHANGE = [("same", "Unchanged"), ("yes", "Yes"), ("no", "No")]
PREVIOUS = (
    "Each message's id, folder (its id), read and flagged before, which Update Messages' "
    "Previous takes back"
)


def _choice(value: str) -> bool | None:
    return None if value == "same" else value == "yes"


@node(
    "communication.update_messages",
    label="Update Messages",
    category="Communication",
    side_effects="Changes mail",
    search=("mark read", "archive", "move mail", "junk", "flag"),
)
class UpdateMessages(Node):
    """Mark messages read or unread, flagged or not, or move them to a folder: archive for the
    Archive folder (Gmail's All Mail when there's none), junk for Junk. Previous, as this
    outputs it, puts them back as they were. Outputs how many changed, the messages as they
    are now, and Previous."""

    messages = Input("json", default=[], description=MESSAGES)
    read = Input(
        "enum", options=CHANGE, description="Mark them read (Yes), unread (No), or leave it"
    )
    flagged = Input(
        "enum", options=CHANGE, description="Flag them (Yes), unflag them (No), or leave it"
    )
    folder = Input(str, default="", description=FOLDER + ", to move them to; empty leaves them")
    previous = Input(
        "json",
        default=[],
        description="Previous, from an earlier Update or Delete Messages, to put them back as "
        "they were (the rest is then not used); [] for none",
    )
    changed = Output(int)
    out = Output("json", id="messages", name="Messages")
    before = Output("json", id="previous", name="Previous", description=PREVIOUS)

    async def run(self, messages: Any, read: str, flagged: str, folder: str, previous: Any) -> dict:
        done = await self.ctx.ops.update_messages(
            messages,
            _choice(read),
            _choice(flagged),
            folder.strip(),
            previous or None,
            self.ctx.cause,
        )
        return {
            "changed": done["changed"],
            "messages": done["messages"],
            "previous": done["previous"],
        }


@node(
    "communication.delete_messages",
    label="Delete Messages",
    category="Communication",
    side_effects="Deletes mail",
)
class DeleteMessages(Node):
    """Move messages to the Trash, or delete them for good when they're in it already (or the
    account has no Trash), which can't be undone. Outputs how many were moved and deleted, and
    Previous for those moved, which Update Messages puts back."""

    messages = Input("json", default=[], description=MESSAGES)
    moved = Output(int)
    deleted = Output(int)
    before = Output("json", id="previous", name="Previous", description=PREVIOUS)

    async def run(self, messages: Any) -> dict:
        return await self.ctx.ops.delete_messages(messages, self.ctx.cause)


@node(
    "communication.save_attachments",
    label="Save Attachments",
    category="Communication",
    side_effects="Writes files",
    slow=True,
)
class SaveAttachments(Node):
    """Write a message's attachments, or those named, into a folder, each under its own name.
    If a file is there, If Exists overwrites it, saves under the next numbered name or stops
    with an error. Outputs the files written and the folder."""

    message = Input(str, description=MESSAGE)
    names = Input(
        "json",
        default=[],
        description="A list of attachments' names, from Get Message; [] for all",
    )
    folder = Input(str, subtype="dir_path", description=SAVE_FOLDER)
    if_exists, delimiter, padding = if_exists_inputs()
    paths = Output("json")
    folder_out = Output(str, id="folder", name="Folder")

    async def run(
        self, message: str, names: Any, folder: str, if_exists: str, delimiter: str, padding: int
    ) -> dict:
        where = join(self.ctx, folder, "")
        written = await self.ctx.ops.save_attachments(
            message.strip(), where, names, if_exists, padding, delimiter, self.ctx.cause
        )
        return {"paths": written, "folder": str(Path(where))}


@node(
    "communication.create_folder",
    label="Create Mail Folder",
    category="Communication",
    side_effects="Changes mail folders",
)
class CreateFolder(Node):
    """Make a mail folder in an account, inside Parent or at the top. Outputs the folder, as
    List Mail Folders gives it, and its id."""

    account = Input(str, suggest="accounts", description=ACCOUNT)
    name = Input(str, description="The folder's name")
    parent = Input(str, default="", description=FOLDER + ", to make it in; empty for the top")
    out = Output("json", id="folder", name="Folder")
    folder_id = Output(str, id="id", name="ID")

    async def run(self, account: str, name: str, parent: str) -> dict:
        f = await self.ctx.ops.create_folder(account.strip(), name, parent.strip(), self.ctx.cause)
        return {"folder": f, "id": f["id"]}


@node(
    "communication.rename_folder",
    label="Rename Mail Folder",
    category="Communication",
    side_effects="Changes mail folders",
)
class RenameFolder(Node):
    """Rename a mail folder, keeping where it is, with its messages and the folders in it; the
    Inbox can't be. Outputs the folder, as List Mail Folders gives it, and its new id."""

    account = Input(str, suggest="accounts", description=ACCOUNT)
    folder = Input(str, description=FOLDER)
    name = Input(str, description="Its new name")
    out = Output("json", id="folder", name="Folder")
    folder_id = Output(str, id="id", name="ID")

    async def run(self, account: str, folder: str, name: str) -> dict:
        f = await self.ctx.ops.rename_folder(account.strip(), folder.strip(), name, self.ctx.cause)
        return {"folder": f, "id": f["id"]}


@node(
    "communication.delete_folder",
    label="Delete Mail Folder",
    category="Communication",
    side_effects="Deletes a mail folder",
)
class DeleteFolder(Node):
    """Delete a mail folder and the messages in it, on the server, which can't be undone; the
    Inbox can't be. Outputs its name and how many messages it had."""

    account = Input(str, suggest="accounts", description=ACCOUNT)
    folder = Input(str, description=FOLDER)
    deleted = Output(str)
    messages = Output(int)

    async def run(self, account: str, folder: str) -> dict:
        return await self.ctx.ops.delete_folder(account.strip(), folder.strip(), self.ctx.cause)
