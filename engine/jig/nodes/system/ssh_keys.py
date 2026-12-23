"""SSH keys (docs/architecture/ssh-keys/keys.md#operations-and-nodes), through the same operations
as Preferences › Connections › SSH Keys. No node gives a key's private half: a key wanted elsewhere
too is made there and imported here."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions
from ..common import FIELDS, RELATIVE, changes_with

KEY = "An SSH key's id, from List SSH Keys"
NAME = "Its name, as JIG lists it"
COMMENT = "The comment at the end of its public half, such as you@laptop; empty for none"
HOSTS = (
    "The hosts it's for, a list of host patterns such as github.com or *.example.org; empty is "
    "any host"
)
ROTATE_AFTER = "Days after it's made that it's due to be rotated; 0 is never"


@suggestions("ssh_keys")
async def ssh_key_ids(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [
        {"value": k["id"], "label": k["name"], "detail": k["fingerprint"]}
        for k in ops.list_ssh_keys()
    ]


@node("system.list_ssh_keys", label="List SSH Keys", category="System", cache=False)
class ListSshKeys(Node):
    """The SSH keys JIG keeps: each one's id, name, type (ed25519, rsa or ecdsa), bits,
    fingerprint (SHA256:…, as ssh-keygen -l prints it), public_key (its authorized_keys line),
    comment, created, hosts (empty is any host), rotate_after (days, or null for never), state
    (active, or replaced: kept and still lent after Rotate SSH Key made a new one), replaced_by
    (the key that replaced it, or empty), due_at (when it's due to be rotated, or null), due
    (whether that's come), and locked, whether its private half is locked until someone signs
    in. Never a private half."""

    keys = Output("json")
    ids = Output("json")

    def run(self) -> dict:
        found = self.ctx.ops.list_ssh_keys()
        return {"keys": found, "ids": [k["id"] for k in found]}


@node("system.get_public_key", label="Get Public Key", category="System", cache=False)
class GetPublicKey(Node):
    """An SSH key's public half, as a line to add to a server's authorized_keys or a Git host's
    keys, and its fingerprint."""

    key = Input(str, suggest="ssh_keys", description=KEY)
    public_key = Output(str)
    fingerprint = Output(str)

    def run(self, key: str) -> dict:
        got = self.ctx.ops.ssh_public_key(key)
        return {"public_key": got["public_key"], "fingerprint": got["fingerprint"]}


@node(
    "system.create_ssh_key",
    label="Create SSH Key",
    category="System",
    side_effects="Makes an SSH key",
    search=("ssh-keygen", "new key"),
)
class CreateSshKey(Node):
    """Make a new SSH key pair and keep it, its private half sealed with JIG's secrets: Ed25519,
    or RSA 4096 for servers without Ed25519. Fails while the secrets are locked, until someone
    signs in. Outputs its id, public half and fingerprint."""

    key_type = Input(
        "enum",
        id="type",
        name="Type",
        options=[("ed25519", "Ed25519"), ("rsa", "RSA 4096")],
        default="ed25519",
        description="ed25519, or rsa (4096 bits) for servers without Ed25519",
    )
    key_name = Input(
        str, id="name", name="Name", description=NAME + "; empty names it for its type"
    )
    comment = Input(str, description=COMMENT)
    hosts = Input("json", default=[], description=HOSTS)
    rotate_after = Input(int, default=0, min=0, description=ROTATE_AFTER)
    key = Output(str)
    public_key = Output(str)
    fingerprint = Output(str)

    def run(self, type: str, name: str, comment: str, hosts: Any, rotate_after: int) -> dict:
        made = self.ctx.ops.create_ssh_key(
            name, type, comment, hosts, rotate_after or None, self.ctx.cause
        )
        return {
            "key": made["id"],
            "public_key": made["public_key"],
            "fingerprint": made["fingerprint"],
        }


@node(
    "system.import_ssh_key",
    label="Import SSH Key",
    category="System",
    side_effects="Keeps an SSH key",
)
class ImportSshKey(Node):
    """Keep an SSH private key, from its text (OpenSSH's or PEM) or its file, its private half
    sealed with JIG's secrets. Passphrase opens a protected key once and isn't kept. A key JIG
    keeps already is refused. Fails while the secrets are locked, until someone signs in. Outputs
    its id, public half and fingerprint."""

    text = Input(str, multiline=True, secret=True)
    path = Input(
        str,
        subtype="file_path",
        description=f"The private key's file, when Text is empty. {RELATIVE}",
    )
    passphrase = Input(str, secret=True)
    key_name = Input(
        str, id="name", name="Name", description=NAME + "; empty names it for its comment or file"
    )
    comment = Input(str, description=COMMENT)
    hosts = Input("json", default=[], description=HOSTS)
    rotate_after = Input(int, default=0, min=0, description=ROTATE_AFTER)
    key = Output(str)
    public_key = Output(str)
    fingerprint = Output(str)

    def run(
        self,
        text: str,
        path: str,
        passphrase: str,
        name: str,
        comment: str,
        hosts: Any,
        rotate_after: int,
    ) -> dict:
        made = self.ctx.ops.import_ssh_key(
            text, path, passphrase, name, comment, hosts, rotate_after or None, self.ctx.cause
        )
        return {
            "key": made["id"],
            "public_key": made["public_key"],
            "fingerprint": made["fingerprint"],
        }


@node(
    "system.edit_ssh_key",
    label="Edit SSH Key",
    category="System",
    side_effects="Changes an SSH key",
)
class EditSshKey(Node):
    """Change an SSH key: the fields picked as sockets, and Changes, what to set (name; comment;
    hosts, a list of host patterns, empty for any host; rotate_after, days, or null for never).
    Its halves, type and fingerprint stay. Outputs its id."""

    key = Input(str, suggest="ssh_keys", description=KEY)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            Input(str, id="name", default="", description=NAME),
            Input(str, id="comment", default="", description=COMMENT),
            Input("json", id="hosts", default=[], description=HOSTS),
            Input(int, id="rotate_after", default=0, min=0, description=ROTATE_AFTER),
        ],
        description=FIELDS,
    )
    out = Output(str, id="key", name="Key")

    def run(self, key: str, changes: Any, fields: dict[str, Any]) -> dict:
        done = self.ctx.ops.edit_ssh_key(key, changes_with(changes, fields), self.ctx.cause)
        return {"key": done["id"]}


@node(
    "system.delete_ssh_key",
    label="Delete SSH Key",
    category="System",
    side_effects="Deletes an SSH key",
)
class DeleteSshKey(Node):
    """Delete an SSH key, both halves. Servers given its public half keep it until it's removed
    there. Outputs its id."""

    key = Input(str, suggest="ssh_keys", description=KEY)
    out = Output(str, id="key", name="Key")

    def run(self, key: str) -> dict:
        return {"key": self.ctx.ops.delete_ssh_key(key, self.ctx.cause)["id"]}
