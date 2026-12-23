"""Known hosts (docs/architecture/ssh-keys/hosts.md#known-hosts), through the same operations as
Preferences › Connections › SSH Keys. Nothing is trusted on first sight: Scan SSH Host only shows
a host's keys, and Add Known Host keeps only those whose fingerprints it's given."""

from typing import Any

from ...node import Input, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions
from ..common import timeout

HOST = (
    "An SSH server's name or address, such as github.com, or [host]:port as known_hosts writes it"
)
PORT = "Its SSH port, 22 unless it uses another"
FINGERPRINT = "SHA256:…, as Scan SSH Host and ssh-keygen -l give it"


@suggestions("known_hosts")
async def known_host_names(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    seen: dict[str, dict[str, Any]] = {}
    for k in ops.list_known_hosts():
        seen.setdefault(k["name"], {"value": k["name"], "label": k["name"], "detail": k["type"]})
    return list(seen.values())


def _port() -> Input:
    return Input(int, default=22, min=1, max=65535, description=PORT)


def _timeout() -> Input:
    return timeout(
        "ssh-keyscan",
        10.0,
        soft_max=60.0,
        step=1.0,
        description="Seconds to wait for the host; 0 is ssh-keyscan's own wait",
    )


@node("system.list_known_hosts", label="List Known Hosts", category="System", cache=False)
class ListKnownHosts(Node):
    """The SSH host keys JIG trusts: each one's host, port, name (as known_hosts writes it,
    [host]:port for a port other than 22), type (such as ssh-ed25519), fingerprint (SHA256:…),
    key (its public line) and added, when. Names lists each host once."""

    hosts = Output("json")
    names = Output("json")

    def run(self) -> dict:
        found = self.ctx.ops.list_known_hosts()
        return {"hosts": found, "names": list(dict.fromkeys(k["name"] for k in found))}


@node(
    "system.scan_ssh_host",
    label="Scan SSH Host",
    category="System",
    cache=False,
    slow=True,
    search=("ssh-keyscan", "host key", "fingerprint"),
)
class ScanSshHost(Node):
    """Fetch an SSH server's host keys with ssh-keyscan, without trusting any: Keys has each
    one's type, fingerprint, key and status: new (not trusted yet), kept (trusted) or
    changed (it differs from the key of its type JIG trusts, with kept_fingerprint: the host
    was set up again, or someone is in the way). Check the fingerprints with the host's owner,
    then give them to Add Known Host. Changed is true when any key changed."""

    host = Input(str, description=HOST)
    port = _port()
    timeout = _timeout()
    keys = Output("json")
    fingerprints = Output("json")
    changed = Output(bool)

    async def run(self, host: str, port: int, timeout: float) -> dict:
        found = await self.ctx.ops.scan_ssh_host(host, port, timeout)
        return {
            "keys": found["keys"],
            "fingerprints": [k["fingerprint"] for k in found["keys"]],
            "changed": found["changed"],
        }


@node(
    "system.add_known_host",
    label="Add Known Host",
    category="System",
    side_effects="Trusts an SSH host's keys",
    slow=True,
    search=("trust host", "known_hosts", "fingerprint"),
)
class AddKnownHost(Node):
    """Trust an SSH server's keys: it's scanned, and the keys with the Fingerprints given are
    kept, for Git and SSH to check it by. Fails, trusting nothing, when the host doesn't offer
    one of them, or offers a different key of a type JIG trusts for it (remove that first, once
    you know why it changed). Outputs the host's name, as known_hosts writes it."""

    host = Input(str, description=HOST)
    port = _port()
    fingerprints = Input(
        "json",
        default=[],
        description="The fingerprints of the keys to trust, a list or one, "
        + FINGERPRINT
        + ", checked with the host's owner",
    )
    timeout = _timeout()
    out = Output(str, id="host", name="Host")

    async def run(self, host: str, port: int, fingerprints: Any, timeout: float) -> dict:
        done = await self.ctx.ops.add_known_host(host, port, fingerprints, timeout, self.ctx.cause)
        return {"host": done["name"]}


@node(
    "system.import_known_hosts",
    label="Import Known Hosts",
    category="System",
    side_effects="Trusts SSH host keys",
    search=("known_hosts", "paste host key"),
)
class ImportKnownHosts(Node):
    """Trust the SSH host keys in known_hosts lines, as ssh-keyscan writes them or a server's
    owner gives them: a host (several with commas, [host]:port for another port), a key type
    and the key. Fails, trusting nothing, for a hashed name, a pattern or a key that differs
    from one JIG trusts for that host. Outputs the names of the hosts added."""

    text = Input(str, multiline=True, description="known_hosts lines, one key to a line")
    hosts = Output("json")

    def run(self, text: str) -> dict:
        done = self.ctx.ops.import_known_hosts(text, self.ctx.cause)
        return {"hosts": list(dict.fromkeys(k["name"] for k in done["added"]))}


@node(
    "system.remove_known_host",
    label="Remove Known Host",
    category="System",
    side_effects="Stops trusting an SSH host",
)
class RemoveKnownHost(Node):
    """Stop trusting an SSH server: all its keys, or the one with Fingerprint. Git and SSH then
    refuse it until it's added again. Outputs the host's name."""

    host = Input(str, suggest="known_hosts", description=HOST)
    port = _port()
    fingerprint = Input(
        str, description="One key's fingerprint, " + FINGERPRINT + "; empty for all its keys"
    )
    out = Output(str, id="host", name="Host")

    def run(self, host: str, port: int, fingerprint: str) -> dict:
        done = self.ctx.ops.remove_known_host(host, port, fingerprint, self.ctx.cause)
        return {"host": done["name"]}
