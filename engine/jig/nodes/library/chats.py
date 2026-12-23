"""Chats as data, and Send to Agent, through the same operations as the Chat
editor (docs/ai/agents/chats.md)."""

from typing import Any

from ...event_values import jsonable
from ...messages import Message
from ...node import Input, Items, Node, Output, node
from ...operations.errors import Invalid
from ...settings import Settings
from ...suggest import suggestions
from ..common import AGENT, BLUR, DIM, PICTURE, project_field


@suggestions("chats")
async def chat_ids(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    found = (await ops.list_chats(limit=50))["chats"]
    return [{"value": c["id"], "label": c["title"] or Message("New chat")} for c in found]


CHAT = "The chat's id, from List Chats or New Chat, or “this” for the chat this turn is in"


def chat_for(ctx: Any, chat: str) -> str:
    """“this” as the chat the run is a turn of (`ctx.chat`)."""
    chat = chat.strip()
    if chat != "this":
        return chat
    if ctx.chat is None:
        raise Invalid("“this” is the chat a turn is in, and this run isn't a chat's turn")
    return ctx.chat


@node("chats.new", label="New Chat", category="Chats", side_effects="Starts a chat", cache=False)
class NewChat(Node):
    """A new, empty chat with an agent, for the user to find in Chats. Temporary chats aren't
    listed and are cleared after a day unused. Outputs its id."""

    agent = Input(str, suggest="agents", description=f"{AGENT}; empty for the first one")
    title = Input(str, description="Empty: it takes its first message's")
    temporary = Input(
        bool,
        default=False,
        description="A temporary chat isn't listed, and is deleted after a day unused",
    )
    chat = Output(str)

    async def run(self, agent: str, title: str, temporary: bool) -> dict:
        made = await self.ctx.ops.new_chat(agent.strip(), title, temporary, self.ctx.cause)
        return {"chat": made["id"]}


@node(
    "chats.append",
    label="Append to Chat",
    category="Chats",
    side_effects="Adds a message to a chat",
    version=2,
)
class AppendToChat(Node):
    """Add a message to a chat without its agent answering, such as a summary an automation
    leaves for later. Outputs the chat's id."""

    chat = Input(str, suggest="chats", description=CHAT)
    role = Input(
        "enum",
        options=[("assistant", "Agent"), ("user", "User")],
        description="Who it's from",
    )
    content = Input(str, multiline=True, description="The message, in Markdown")
    out = Output(str, id="chat", name="Chat")

    async def run(self, chat: str, role: str, content: str) -> dict:
        chat = chat_for(self.ctx, chat)
        await self.ctx.ops.append_to_chat(chat, role, content, self.ctx.cause)
        return {"chat": chat}


@node("chats.get", label="Get Chat", category="Chats", cache=False)
class GetChat(Node):
    """A chat's title, agent and messages. Messages is the conversation as an agent takes it;
    Markdown is the whole chat as Export as Markdown writes it, for Save Text."""

    chat = Input(str, suggest="chats", description=CHAT)
    title = Output(str)
    agent = Output(str)
    messages = Output("messages")
    markdown = Output(str, on_demand=True)
    details = Output("json")

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        # What the chat read from outside comes with its messages (untrusted-content.md).
        chat = ((outputs or {}).get("details") or {}).get("id") or str(values.get("chat") or "")
        return [{"check": "chat", "chat": str(chat).strip().removeprefix("chat:")}]

    async def run(self, chat: str) -> dict:
        chat = chat_for(self.ctx, chat)
        found = await self.ctx.ops.get_chat(chat, limit=5000)
        listed = found.pop("messages_list", [])
        markdown = ""
        if self.ctx.output_required("markdown"):
            markdown = await self.ctx.ops.chat_markdown(chat)
        return {
            "title": found["title"],
            "agent": found["agent"],
            "messages": self.ctx.ops._history(listed),
            "markdown": markdown,
            "details": jsonable({**found, "messages_list": listed}),
        }


@node("chats.list", label="List Chats", category="Chats", cache=False)
class ListChats(Node):
    """Chats, newest first: each one's id, title, agent and when it was last used. Search looks
    in titles and messages. Temporary chats are listed only when asked for."""

    search = Input(str, description="Text in titles and messages; empty for every chat")
    pinned = Input(bool, default=False, description="Only pinned chats")
    agent = Input(str, suggest="agents", description=f"{AGENT}: only chats with this agent")
    temporary = Input(bool, default=False, description="Temporary chats instead")
    limit = Input(int, default=50, min=1, max=1000, description="The most to list")
    chats = Output("json")
    count = Output(int)

    async def run(self, search: str, pinned: bool, agent: str, temporary: bool, limit: int) -> dict:
        found = await self.ctx.ops.list_chats(search, pinned, agent.strip(), temporary, limit)
        return {"chats": found["chats"], "count": found["total"]}


@node("chats.update", label="Update Chat", category="Chats", side_effects="Changes a chat")
class UpdateChat(Node):
    """Rename or pin a chat, keep a temporary one, show another branch of it, or run its turns in
    another project. Empty values change nothing, but Project, picked as a socket, as Update
    Automation's and Update Layout's: left empty, its turns run in none."""

    chat = Input(str, suggest="chats", description=CHAT)
    title = Input(str, description="Empty keeps the title")
    pinned = Input(
        "enum",
        options=[("same", "Unchanged"), ("yes", "Pinned"), ("no", "Not Pinned")],
        description="Pin it, unpin it, or leave it as it is",
    )
    keep = Input(bool, default=False, description="Keep a temporary chat")
    branch = Input(
        str,
        description="A branch to show, from a message's versions in Get Chat's Details; "
        "empty keeps the one shown",
    )
    fields = Items(
        fields=[project_field("its turns run")],
        description="Project, picked as a socket to change it; one left empty clears it",
    )
    out = Output(str, id="chat", name="Chat")

    async def run(
        self, chat: str, title: str, pinned: str, keep: bool, branch: str, fields: dict[str, Any]
    ) -> dict:
        chat = chat_for(self.ctx, chat)
        changes: dict[str, Any] = {}
        if title.strip():
            changes["title"] = title
        if pinned != "same":
            changes["pinned"] = pinned == "yes"
        if keep:
            changes["temporary"] = False
        if branch.strip():
            changes["branch"] = branch.strip()
        if "project" in fields:
            changes["project"] = str(fields["project"] or "").strip() or None
        if changes:
            await self.ctx.ops.update_chat(chat, changes, self.ctx.cause)
        return {"chat": chat}


@node("chats.delete", label="Delete Chat", category="Chats", side_effects="Deletes a chat")
class DeleteChat(Node):
    """Delete a chat and its messages. Outputs its id."""

    chat = Input(str, suggest="chats", description=CHAT)
    out = Output(str, id="chat", name="Chat")

    async def run(self, chat: str) -> dict:
        chat = chat_for(self.ctx, chat)
        gone = await self.ctx.ops.delete_chat(chat, self.ctx.cause)
        return {"chat": gone["id"]}


@node(
    "chats.set_picture",
    label="Set Chat Picture",
    category="Chats",
    side_effects="Changes a chat's background",
)
class SetChatPicture(Node):
    """Copy a picture, a file or an image such as a resource, into the chat's folder and show it
    behind the chat, over its agent's chat background, dimmed and blurred as given; an empty
    path removes it, and the agent's shows again. Outputs the chat's id."""

    chat = Input(str, suggest="chats", description=CHAT)
    path = Input(
        str,
        subtype="file_path",
        picture="shown",
        description=PICTURE,
    )
    dim = Input(
        int, default=50, min=0, max=100, subtype="percentage", name="Dim (%)", description=DIM
    )
    blur = Input(int, default=0, min=0, max=40, subtype="pixel", name="Blur (px)", description=BLUR)
    out = Output(str, id="chat", name="Chat")

    async def run(self, chat: str, path: str, dim: int, blur: int) -> dict:
        chat = chat_for(self.ctx, chat)
        done = await self.ctx.ops.set_chat_picture(
            chat, path.strip() or None, self.ctx.cause, {"dim": dim, "blur": blur}
        )
        return {"chat": done["id"]}


@node(
    "chats.clear_temporary",
    label="Clear Temporary Chats",
    category="Chats",
    side_effects="Deletes temporary chats",
)
class ClearTemporaryChats(Node):
    """Delete temporary chats unused for longer than Age, except any with a reply being
    written (docs/ai/agents/chats.md#temporary-chats). Outputs how many went."""

    age = Input(float, default=24.0, min=0.0, description="Hours unused")
    deleted = Output(int)

    async def run(self, age: float) -> dict:
        gone = await self.ctx.ops.clear_temporary_chats(age, self.ctx.cause)
        return {"deleted": len(gone)}


@node(
    "chats.clear_old_branches",
    label="Clear Old Branches",
    category="Chats",
    side_effects="Deletes chats' old versions",
)
class ClearOldBranches(Node):
    """Delete the versions of chats not shown for longer than Keep Old Branches in Preferences,
    with their messages; at 0 they're kept until the chat is deleted
    (docs/ai/context.md#branches). Outputs how many branches went."""

    deleted = Output(int)

    async def run(self) -> dict:
        return {"deleted": await self.ctx.ops.clear_old_branches(self.ctx.cause)}
