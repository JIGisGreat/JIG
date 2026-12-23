"""Default content's nodes (docs/library/sharing/defaults.md): the defaults JIG ships
and their states, and reverting one, as Preferences › Defaults does."""

from typing import Any

from ...messages import Message, msg
from ...node import Input, Node, Output, node
from ...suggest import suggestions


@suggestions("defaults")
async def shipped_defaults(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return [
        {"value": d["id"], "label": d["name"], "detail": Message(_STATES[d["status"]])}
        for d in ops.list_defaults()
    ]


# A default's state as Preferences' Defaults page says it.
_STATES = {
    "unchanged": msg("Unchanged"),
    "changed": msg("Changed"),
    "deleted": msg("Deleted"),
    "new": msg("New"),
}


@node("workflows.list_defaults", label="List Defaults", category="Sharing", cache=False)
class ListDefaults(Node):
    """The default content JIG ships, and each one's state: unchanged, changed, deleted or
    new."""

    defaults = Output("json")

    def run(self) -> dict:
        return {"defaults": self.ctx.ops.list_defaults()}


@node(
    "workflows.restore_default",
    label="Revert to Default",
    category="Sharing",
    side_effects="Replaces a workflow with its shipped copy",
)
class RestoreDefault(Node):
    """Put a default workflow or catalogue back as JIG ships it: changes to it are lost. A
    locked workflow is left alone. Outputs its name."""

    default = Input(str, suggest="defaults", description="The default's id, from List Defaults")
    name = Output(str)

    def run(self, default: str) -> dict:
        return {"name": self.ctx.ops.restore_default(default.strip(), self.ctx.cause)["name"]}
