"""Export, import and default content (docs/library/sharing/README.md). They call the same
operations as the File menu and Preferences › Defaults."""

import json

from ...node import Input, Node, Output, node
from ..common import RELATIVE
from .signers import release_inputs

WRITE = f"The file to write. {RELATIVE}"
READ = f"The file to read. {RELATIVE}"

# What carrying them means (docs/library/sharing/packages.md#background-pictures).
BACKGROUNDS = "Carry background pictures: agents' chats', dashboards', chats' and the window's"
# The secrets an export leaves out (docs/library/sharing/exporting.md#secrets).
LEFT_OUT = "The secrets typed on its nodes, left out for whoever imports it to type their own"


# The Python Scripts' files an export couldn't carry
# (docs/library/sharing/packages.md#scripts-carried).
NOT_CARRIED = "The Python Scripts whose files it couldn't carry: given by links, or not there"


# What a shared automation left of the sender's behind
# (docs/library/sharing/exporting.md#automations-in-a-shared-package).
LEFT_BEHIND = (
    "What each automation left behind, as this install's: its name, and accounts, calendars, "
    "sites, folder or project"
)


def told(done: dict) -> dict:
    """An export's result, with the secrets left out of it and the scripts not carried, none
    too."""
    left, uncarried = done.get("left_out") or [], done.get("not_carried") or []
    return {**done, "left_out": left, "not_carried": uncarried}


# Following tool entries' catalogues (docs/library/sharing/exporting.md#links-and-dependencies).
CATALOGUES = (
    "Carry every workflow asset in the catalogues agents' and skills' tool entries name, and "
    "what each uses; off, the entries find what's filed there on the install it's imported on"
)


@node(
    "workflows.export",
    label="Export Workflow",
    category="Sharing",
    side_effects="Writes a file",
)
class ExportWorkflow(Node):
    """Export a saved workflow to a .jig file: with the workflows it links, or with its links made
    local so it stands alone. Relative paths start in {files}; the name ends in .jig whatever it's
    given. The secrets typed on its nodes (a token, Secret Headers) are left out. Outputs the
    path written, the file's fingerprint (its SHA-256), the secrets left out and the Python
    Scripts whose files it couldn't carry. It's unsigned: only the user signs a package, from
    File › Export."""

    workflow = Input(
        str, suggest="workflows", description="The saved workflow's id, from List Workflows"
    )
    path = Input(str, subtype="file_path", default="exports/workflow.jig", description=WRITE)
    include_links = Input(bool, default=True, description="Add the workflows it links")
    make_local = Input(bool, default=False, description="Copy linked groups in instead")
    backgrounds = Input(bool, default=True, name="Background Pictures", description=BACKGROUNDS)
    tool_catalogues = Input(
        bool, default=False, name="Include Tools' Catalogues", description=CATALOGUES
    )
    version, package_id = release_inputs()
    written = Output(str, id="path", name="Path")
    fingerprint = Output(str)
    left_out = Output("json", name="Left Out", description=LEFT_OUT)
    not_carried = Output("json", name="Not Carried", description=NOT_CARRIED)

    def run(
        self,
        workflow: str,
        path: str,
        include_links: bool,
        make_local: bool,
        backgrounds: bool,
        tool_catalogues: bool,
        version: str,
        package_id: str,
    ) -> dict:
        ops = self.ctx.ops
        data = ops.export_package(
            [workflow],
            include_links=include_links,
            local=make_local,
            backgrounds=backgrounds,
            tool_catalogues=tool_catalogues,
            version=version,
            package_id=package_id,
        )
        return told(ops.export_file(self.ctx.path(path), data, self.ctx.cause))


@node(
    "prompts.export",
    label="Export Prompt",
    category="Sharing",
    side_effects="Writes a file",
)
class ExportPrompt(Node):
    """Export a prompt as its own Markdown file, with its id in its front matter, so importing
    it finds the prompt again wherever the file was renamed. Relative paths start in {files}.
    Outputs the path written and the file's fingerprint (its SHA-256)."""

    prompt = Input(
        str, suggest="prompts", description="A prompt's key (prompt:<id>) or id, from List Prompts"
    )
    path = Input(str, subtype="file_path", default="exports/prompt.md", description=WRITE)
    written = Output(str, id="path", name="Path")
    fingerprint = Output(str)

    def run(self, prompt: str, path: str) -> dict:
        return self.ctx.ops.export_prompt(prompt.strip(), self.ctx.path(path), self.ctx.cause)


@node(
    "sharing.share",
    label="Share Assets",
    category="Sharing",
    side_effects="Writes a file",
)
class ShareAssets(Node):
    """Export assets as a shared package, for someone else: each must have a description, an
    author and a licence, and what they use goes with them. Assets are given by key, one per
    line or as a JSON list, and automations as automation:<id>, which bring what they run. The
    secrets typed on their nodes are left out. Outputs the path written, the file's fingerprint,
    to publish beside it, the secrets left out, the Python Scripts whose files it couldn't
    carry, and what the automations left behind."""

    assets = Input(
        str,
        multiline=True,
        suggest="assets",
        description="Asset keys and automation:<id>, one per line or as JSON",
    )
    path = Input(str, subtype="file_path", default="exports/shared.jig", description=WRITE)
    name = Input(str, default="", description="The package's name")
    description = Input(
        str, multiline=True, default="", description="What's in the package, for whoever imports it"
    )
    backgrounds = Input(bool, default=True, name="Background Pictures", description=BACKGROUNDS)
    tool_catalogues = Input(
        bool, default=False, name="Include Tools' Catalogues", description=CATALOGUES
    )
    version, package_id = release_inputs()
    written = Output(str, id="path", name="Path")
    fingerprint = Output(str)
    left_out = Output("json", name="Left Out", description=LEFT_OUT)
    not_carried = Output("json", name="Not Carried", description=NOT_CARRIED)
    left_behind = Output("json", name="Left Behind", description=LEFT_BEHIND)

    def run(
        self,
        assets: str,
        path: str,
        name: str,
        description: str,
        backgrounds: bool,
        tool_catalogues: bool,
        version: str,
        package_id: str,
    ) -> dict:
        ops = self.ctx.ops
        data = ops.export_package(
            items=keys(assets),
            kind="share",
            name=name,
            description=description,
            backgrounds=backgrounds,
            tool_catalogues=tool_catalogues,
            version=version,
            package_id=package_id,
        )
        done = told(ops.export_file(self.ctx.path(path), data, self.ctx.cause))
        return {**done, "left_behind": done.get("left_behind") or []}


@node(
    "sharing.backup",
    label="Export Backup",
    category="Sharing",
    side_effects="Writes a file",
)
class ExportBackup(Node):
    """Write a backup of everything made in JIG to a file: workflows, agents, skills, prompts,
    dashboards, layouts, automations, task lists and catalogues, and (unless left out) chats, the
    database and the window's layout. Outputs the path written and its fingerprint."""

    path = Input(str, subtype="file_path", default="backups/jig-backup.jig", description=WRITE)
    chats = Input(bool, default=True, description="Include the chats and their messages")
    database = Input(bool, default=True, description="Include the user database")
    layout = Input(bool, default=True, description="The window's layout and its Preferences")
    backgrounds = Input(bool, default=True, name="Background Pictures", description=BACKGROUNDS)
    written = Output(str, id="path", name="Path")
    fingerprint = Output(str)

    async def run(
        self,
        path: str,
        chats: bool,
        database: bool,
        layout: bool,
        backgrounds: bool,
    ) -> dict:
        ops = self.ctx.ops
        data = await ops.export_backup(
            chats=chats, database_=database, layout=layout, backgrounds=backgrounds
        )
        return ops.export_file(self.ctx.path(path), data, self.ctx.cause)


@node("sharing.inspect", label="Inspect Package", category="Sharing", cache=False)
class InspectPackage(Node):
    """What a JIG file holds, without importing it: its kind, name and description, its
    fingerprint, what's in it with each thing's details, what in it can act, and what's here
    already. Given the fingerprint its sender published, Matches says whether this is the same
    file (the package's `compared` is `match`, `different`, or `invalid` for one that isn't a
    SHA-256); that doesn't make it safe. Signature is trusted (signed by a key JIG trusts),
    unknown (signed, by a key JIG doesn't trust), unsigned, or broken (changed since it was
    signed); Signer is who signed it: name (a trusted signer's), type, fingerprint and public."""

    path = Input(str, subtype="file_path", description=READ)
    expected = Input(
        str,
        default="",
        name="Expected Fingerprint",
        description="The SHA-256 its sender published, as pasted (any case, spaces, a sha256: "
        "prefix); empty to compare nothing",
    )
    package = Output("json")
    fingerprint = Output(str)
    kind = Output(str)
    matches = Output(bool, context="check")
    signature = Output(str)
    signer = Output("json")

    async def run(self, path: str, expected: str) -> dict:
        ops = self.ctx.ops
        with ops.open_package(self.ctx.path(path), self.ctx.cause) as pkg:
            info = await ops.inspect_package(pkg, expected)
        return {
            "package": info,
            "fingerprint": info["fingerprint"],
            "kind": info["kind"],
            "matches": info["compared"] == "match",
            "signature": info["signature"]["state"],
            "signer": info["signature"]["signer"] or {},
        }


def keys(text: str) -> list[str]:
    """Keys given one per line, or as a JSON list."""
    text = text.strip()
    if text.startswith("["):
        try:
            return [str(k) for k in json.loads(text)]
        except ValueError:
            pass
    return [k.strip() for k in text.splitlines() if k.strip()]
