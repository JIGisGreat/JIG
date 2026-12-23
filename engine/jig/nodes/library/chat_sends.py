"""Send to Agent: an agent asked one message from a workflow, in a chat or on its own, through
the same operation as the Chat editor's turns (docs/ai/agents/chats.md)."""

from typing import Any

from ...node import Input, Node, Output, node
from ..common import AGENT


@node(
    "chats.send_to_agent",
    label="Send to Agent",
    category="Chats",
    icon="lucide:send",
    side_effects="Runs an agent",
    slow=True,
)
class SendToAgent(Node):
    """Send an agent one message and get its reply: in a chat (as a turn of it, saved there),
    or on its own. This run lends its turn in the queue while the agent works."""

    agent = Input(str, suggest="agents", description=f"{AGENT}; ignored in a chat")
    message = Input(str, multiline=True, description="The message to send")
    pictures = Input(
        "image",
        id="images",
        name="Images",
        default=[],
        hide_value=True,
        description="Pictures sent with the message: an image reference (image:<id>) or a "
        "file's path, or a list of them",
    )
    files = Input(
        "json",
        default=[],
        description="Files attached to the message, for the agent's tools to read: a list of "
        "paths, or text with one per line, relative to the files folder",
    )
    chat = Input(
        str,
        suggest="chats",
        description="A chat's id, from List Chats, to send it in as a turn of that chat; empty "
        "for none",
    )
    reply = Output(str)
    history = Output("messages")
    outputs = Output("json", description="Its behaviour's other outputs, by name")

    async def run(self, agent: str, message: str, images: Any, files: Any, chat: str) -> dict:
        ops = self.ctx.ops
        pictures = await ops.image_references(images, self.ctx.chat, self.ctx.cause)
        got = await ops.send_to_agent(
            agent.strip(),
            message,
            chat.strip(),
            self.ctx.cause,
            pictures,
            ops.attached_files(files, self.ctx.cause),
        )
        return {"reply": got["reply"], "history": got["history"], "outputs": got["outputs"]}
