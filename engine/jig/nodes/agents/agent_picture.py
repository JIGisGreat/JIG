"""An agent's pictures as data (docs/ai/agents/agents.md): its avatar and the picture behind its
chats, through the same operation as the Agents editor."""

from ...node import Input, Node, Output, node
from ..common import AGENT, BLUR, DIM, PICTURE


@node(
    "agents.set_picture",
    label="Set Agent Picture",
    category="Agents",
    side_effects="Changes an agent's picture",
)
class SetAgentPicture(Node):
    """Copy a picture, a file or an image such as a resource, into the agent's folder and show it
    as its avatar or behind its chats, dimmed and blurred as given; an empty path removes it.
    Outputs its key."""

    agent = Input(str, suggest="agents", description=AGENT)
    slot = Input(
        "enum",
        name="Picture",
        options=["avatar", "background"],
        default="avatar",
        description="Its avatar, or the picture behind its chats",
    )
    path = Input(
        str,
        subtype="file_path",
        picture="shown",
        description=PICTURE,
    )
    dim = Input(
        int,
        default=50,
        min=0,
        max=100,
        subtype="percentage",
        name="Dim (%)",
        description=DIM,
        usage_by_menu=("slot", "background"),
    )
    blur = Input(
        int,
        default=0,
        min=0,
        max=40,
        subtype="pixel",
        name="Blur (px)",
        description=BLUR,
        usage_by_menu=("slot", "background"),
    )
    out = Output(str, id="agent", name="Agent")

    def run(self, agent: str, slot: str, path: str, dim: int, blur: int) -> dict:
        done = self.ctx.ops.set_agent_picture(
            agent.strip(), slot, path.strip() or None, self.ctx.cause, {"dim": dim, "blur": blur}
        )
        return {"agent": done["key"]}
