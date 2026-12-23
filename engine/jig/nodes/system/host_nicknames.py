"""Host nicknames (docs/architecture/ssh-keys/hosts.md#host-nicknames), through the same operations
as Preferences › Connections › SSH Keys: a short name for a known host, so `ssh nickname` reaches
`user@host` in the programs JIG starts."""

from typing import Any

from ...node import Input, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions
from .known_hosts import HOST, PORT

NICKNAME = "What to type after ssh, such as work: letters, digits, dots, _ and -"


@suggestions("host_nicknames")
async def host_nickname_names(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [
        {"value": n["nickname"], "label": n["nickname"], "detail": n["target"]}
        for n in ops.list_host_nicknames()
    ]


@node("system.list_host_nicknames", label="List Host Nicknames", category="System", cache=False)
class ListHostNicknames(Node):
    """JIG's SSH host nicknames: each one's nickname, the host, port and user it stands for,
    target (user@host), added, when, and known, whether its host is still a known host. Names
    lists the nicknames alone."""

    nicknames = Output("json")
    names = Output("json")

    def run(self) -> dict:
        found = self.ctx.ops.list_host_nicknames()
        return {"nicknames": found, "names": [n["nickname"] for n in found]}


@node(
    "system.add_host_nickname",
    label="Add Host Nickname",
    category="System",
    side_effects="Adds an SSH host nickname",
    search=("ssh config", "host alias", "ssh nickname"),
)
class AddHostNickname(Node):
    """Give a known SSH host a nickname, so ssh nickname works as ssh user@host does in the
    Terminal, Run Command, Python Script and Git. The host must be a known host already. The
    same nickname again changes nothing; one that's another host's fails. Outputs the
    nickname."""

    nickname = Input(str, description=NICKNAME)
    host = Input(str, suggest="known_hosts", description=HOST)
    port = Input(int, default=22, min=1, max=65535, description=PORT)
    user = Input(str, description="The user to sign in as; empty for ssh's own")
    out = Output(str, id="nickname", name="Nickname")

    def run(self, nickname: str, host: str, port: int, user: str) -> dict:
        done = self.ctx.ops.add_host_nickname(nickname, host, port, user, self.ctx.cause)
        return {"nickname": done["nickname"]}


@node(
    "system.remove_host_nickname",
    label="Remove Host Nickname",
    category="System",
    side_effects="Removes an SSH host nickname",
)
class RemoveHostNickname(Node):
    """Remove an SSH host nickname; the host stays a known host. Outputs what it stood for,
    user@host."""

    nickname = Input(str, suggest="host_nicknames", description=NICKNAME)
    out = Output(str, id="target", name="Target")

    def run(self, nickname: str) -> dict:
        return {"target": self.ctx.ops.remove_host_nickname(nickname, self.ctx.cause)["target"]}
