"""Chat folder nodes (docs/ai/agents/chats.md): the folders the chat list files chats in, and
filing a chat in one, through the same operations as the chat list
(docs/architecture/operations/README.md)."""

from typing import Any

from ...node import Input, Node, Output, node
from .chats import CHAT, chat_for

FOLDER = "A chat folder's id or name, from List Chat Folders"


@node("chats.folders", label="List Chat Folders", category="Chats", cache=False)
class ListChatFolders(Node):
    """The folders chats are filed in, each with its id, name and parent's id (empty at the
    top)."""

    folders = Output("json")
    count = Output(int)

    async def run(self) -> dict:
        found = (await self.ctx.ops.list_chat_folders())["folders"]
        return {"folders": found, "count": len(found)}


@node(
    "chats.new_folder",
    label="New Chat Folder",
    category="Chats",
    side_effects="Makes a chat folder",
)
class NewChatFolder(Node):
    """Make a folder to file chats in, inside Parent if given. Outputs its id."""

    folder_name = Input(
        str, id="name", name="Name", default="New Folder", description="The folder's name"
    )
    parent = Input(str, description=f"{FOLDER}; empty for the top")
    folder = Output(str)

    async def run(self, name: str, parent: str) -> dict:
        made = await self.ctx.ops.create_chat_folder(name, parent, self.ctx.cause)
        return {"folder": made["id"]}


@node(
    "chats.update_folder",
    label="Update Chat Folder",
    category="Chats",
    side_effects="Changes a chat folder",
)
class UpdateChatFolder(Node):
    """Rename a chat folder, or move it inside another. Empty values change nothing; Move to
    Top takes it out of its parent."""

    folder = Input(str, description=FOLDER)
    folder_name = Input(str, id="name", name="Name", description="Empty keeps the name")
    parent = Input(str, description=f"{FOLDER} to move it into; empty leaves it")
    to_top = Input(
        bool, default=False, name="Move to Top", description="Take it out of its parent, to the top"
    )
    out = Output(str, id="folder", name="Folder")

    async def run(self, folder: str, name: str, parent: str, to_top: bool) -> dict:
        changes: dict[str, Any] = {}
        if name.strip():
            changes["name"] = name
        if to_top:
            changes["parent"] = None
        elif parent.strip():
            changes["parent"] = parent
        done = await self.ctx.ops.update_chat_folder(folder, changes, self.ctx.cause)
        return {"folder": done["id"]}


@node(
    "chats.delete_folder",
    label="Delete Chat Folder",
    category="Chats",
    side_effects="Deletes a chat folder",
)
class DeleteChatFolder(Node):
    """Delete a chat folder. Its chats and folders move to its parent; none are deleted.
    Outputs its id."""

    folder = Input(str, description=FOLDER)
    out = Output(str, id="folder", name="Folder")

    async def run(self, folder: str) -> dict:
        gone = await self.ctx.ops.delete_chat_folder(folder, self.ctx.cause)
        return {"folder": gone["id"]}


@node("chats.move", label="Move Chat to Folder", category="Chats", side_effects="Files a chat")
class MoveChat(Node):
    """File a chat in a folder, or take it out of its folder with Folder empty. Outputs the
    chat's id."""

    chat = Input(str, suggest="chats", description=CHAT)
    folder = Input(str, description=f"{FOLDER}; empty for none")
    out = Output(str, id="chat", name="Chat")

    async def run(self, chat: str, folder: str) -> dict:
        chat = chat_for(self.ctx, chat)
        await self.ctx.ops.update_chat(chat, {"folder": folder}, self.ctx.cause)
        return {"chat": chat}
