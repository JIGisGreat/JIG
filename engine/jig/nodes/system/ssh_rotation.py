"""Rotating SSH keys (docs/architecture/ssh-keys/keys.md#rotation), through the same operations as
Preferences › Connections › SSH Keys: Rotate SSH Key, and Install and Remove Public Key, which
change a host's authorized_keys, signing in with JIG's keys through its agent."""

from ...node import Input, Node, Output, node
from ..common import timeout

KEY = "An SSH key's id, from List SSH Keys"
HOST = (
    "The SSH server's name or address, such as server.example.org, in the known hosts already "
    "(Add Known Host)"
)
USER = "The user on the host whose ~/.ssh/authorized_keys is changed, such as deploy"
SIGN_WITH = (
    "The id of the SSH key to sign in with, one the host trusts already, from List SSH Keys; "
    "empty for any key JIG lends"
)


def _port() -> Input:
    return Input(
        int, default=22, min=1, max=65535, description="Its SSH port, 22 unless it uses another"
    )


def _timeout() -> Input:
    return timeout(
        "ssh",
        30.0,
        soft_max=300.0,
        step=5.0,
        description="Seconds to wait for the host to answer; 0 to wait as long as it takes",
    )


@node(
    "system.rotate_ssh_key",
    label="Rotate SSH Key",
    category="System",
    side_effects="Replaces an SSH key",
    search=("renew key", "replace key"),
)
class RotateSshKey(Node):
    """Make a new SSH key in place of one: of the same type (an imported ECDSA key's is
    Ed25519), with its name, comment, hosts and Rotate After. The old key is kept as replaced,
    and still lent, until it's deleted: install the new one where the old is trusted (Install
    Public Key), then remove the old one there (Remove Public Key) and delete it. Fails while
    the secrets are locked. Outputs the new key's id, public half and fingerprint, and Replaced,
    the old key's id."""

    key = Input(str, suggest="ssh_keys", description=KEY + ", an active one")
    out = Output(str, id="key", name="Key")
    public_key = Output(str)
    fingerprint = Output(str)
    replaced = Output(str)

    def run(self, key: str) -> dict:
        done = self.ctx.ops.rotate_ssh_key(key, self.ctx.cause)
        made = done["key"]
        return {
            "key": made["id"],
            "public_key": made["public_key"],
            "fingerprint": made["fingerprint"],
            "replaced": done["replaced"]["id"],
        }


@node(
    "system.install_public_key",
    label="Install Public Key",
    category="System",
    side_effects="Changes a host's authorized_keys",
    slow=True,
    search=("ssh-copy-id", "authorized_keys", "deploy key"),
)
class InstallPublicKey(Node):
    """Add an SSH key's public half to a user's ~/.ssh/authorized_keys on a host, as
    ssh-copy-id does, so the host takes that key; nothing is changed when it's there already.
    Signs in with Sign With, a key the host trusts already, through JIG's agent; the host must
    be in the known hosts. Outputs the key's id, and Added, false when it was there already."""

    key = Input(str, suggest="ssh_keys", description=KEY + ", the one to install")
    host = Input(str, suggest="known_hosts", description=HOST)
    port = _port()
    user = Input(str, description=USER)
    sign_with = Input(str, suggest="ssh_keys", description=SIGN_WITH)
    timeout = _timeout()
    out = Output(str, id="key", name="Key")
    added = Output(bool)

    async def run(
        self, key: str, host: str, port: int, user: str, sign_with: str, timeout: float
    ) -> dict:
        done = await self.ctx.ops.install_public_key(
            key, host, port, user, sign_with, timeout, self.ctx.cause
        )
        return {"key": done["key"], "added": done["added"]}


@node(
    "system.remove_public_key",
    label="Remove Public Key",
    category="System",
    side_effects="Changes a host's authorized_keys",
    slow=True,
    search=("authorized_keys", "revoke key"),
)
class RemovePublicKey(Node):
    """Take an SSH key's public half out of a user's ~/.ssh/authorized_keys on a host, so the
    host stops taking it: each line with that key, whatever its comment, the file's other lines
    and permissions kept. Signs in with Sign With through JIG's agent, as Install Public Key
    does. Outputs the key's id, and Removed, false when it wasn't there."""

    key = Input(str, suggest="ssh_keys", description=KEY + ", the one to remove")
    host = Input(str, suggest="known_hosts", description=HOST)
    port = _port()
    user = Input(str, description=USER)
    sign_with = Input(str, suggest="ssh_keys", description=SIGN_WITH)
    timeout = _timeout()
    out = Output(str, id="key", name="Key")
    removed = Output(bool)

    async def run(
        self, key: str, host: str, port: int, user: str, sign_with: str, timeout: float
    ) -> dict:
        done = await self.ctx.ops.remove_public_key(
            key, host, port, user, sign_with, timeout, self.ctx.cause
        )
        return {"key": done["key"], "removed": done["removed"]}
