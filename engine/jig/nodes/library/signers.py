"""Signing packages (docs/library/sharing/signing.md#signing): the export nodes' Version and Package
Id, and the Trusted Signers listed and removed, through the same operations as Preferences. There's
no node for signing a package or trusting a signer: those are the user's alone
(docs/architecture/operations/how-it-works.md#the-exceptions), so the export nodes write unsigned
packages."""

from ...node import Input, Node, Output, node

FINGERPRINT = "The key's fingerprint, SHA256:…, from List Trusted Signers"


def release_inputs() -> tuple[Input, Input]:
    """The export nodes' Version and Package Id (docs/library/sharing/versions.md)."""
    version = Input(
        str, default="",
        description="Its version, as 1.2.0, so importing a later one updates what this one "
        "brought; empty for none",
    )  # fmt: skip
    package_id = Input(
        str, default="", name="Package Id",
        description="What a later version is known by: ada.tools, say; empty for its name. "
        "Needs a Version",
    )  # fmt: skip
    return version, package_id


@node(
    "sharing.list_trusted_signers",
    label="List Trusted Signers",
    category="Sharing",
    cache=False,
    search=("signers", "allowed_signers", "signature"),
)
class ListTrustedSigners(Node):
    """The keys whose packages JIG trusts: each one's name, type, fingerprint (SHA256:…),
    public_key and added, when. A package one of them signed shows as trusted on Inspect
    Package; only the user adds one, in Preferences. Fingerprints lists each one's."""

    signers = Output("json")
    fingerprints = Output("json")

    def run(self) -> dict:
        found = self.ctx.ops.list_trusted_signers()
        return {"signers": found, "fingerprints": [s["fingerprint"] for s in found]}


@node(
    "sharing.remove_trusted_signer",
    label="Remove Trusted Signer",
    category="Sharing",
    side_effects="Stops trusting a key to sign packages",
)
class RemoveTrustedSigner(Node):
    """Stop trusting a key to sign packages: what it signs then shows as from an unknown signer.
    Outputs its name."""

    fingerprint = Input(str, description=FINGERPRINT)
    name = Output(str)

    def run(self, fingerprint: str) -> dict:
        return {"name": self.ctx.ops.remove_trusted_signer(fingerprint, self.ctx.cause)["name"]}
