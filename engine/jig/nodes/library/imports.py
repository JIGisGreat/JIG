"""Importing a file, and the Imports list (docs/library/sharing/importing.md#the-imports-list): the
same operations as File › Import and Preferences › Imports."""

from datetime import datetime
from typing import Any

from ...messages import Dated, Message
from ...node import Input, Node, Output, node
from ...suggest import suggestions
from .sharing import READ, keys

IMPORT = "An import's id, from List Imports"


@node(
    "workflows.import",
    label="Import File",
    category="Sharing",
    side_effects="Adds or replaces what's in the file",
)
class ImportFile(Node):
    """Import a JIG file signed by a trusted signer: a package or a backup (.jig). One unsigned
    (a .jig.json from before, a workflow, a workspace or a prompt's Markdown file too) or signed
    by a key JIG doesn't trust is refused, and imported only by the user, from File › Import;
    a broken signature is always refused. Ids are kept where they're free; for one that's
    taken, Conflict decides; one here already as it is isn't written again. Automations arrive
    off and every Never Ask approval becomes Default, always. A backup's window layout isn't put
    back (that's the user's, from File › Import). Given a fingerprint, Inspect Package's or the
    sender's, a file that isn't that one is refused. With Update, a newer version of a package
    imported before, signed by the key that signed that one, replaces what it brought instead.
    Outputs the workflows imported (id and name), everything imported by kind, its Signer, and
    with Update, what it updated."""

    path = Input(str, subtype="file_path", description=READ)
    conflict = Input(
        "enum",
        options=[
            ("keep_both", "Keep Both"),
            ("replace", "Replace"),
            ("skip", "Skip"),
        ],
        description="For an id that's here already: give the import new ids, replace what's "
        "here, or leave it",
    )
    backgrounds = Input(
        bool,
        default=True,
        name="Background Pictures",
        description="Take the background pictures it carries; off, what names one shows none",
    )
    fingerprint = Input(
        str, default="",
        description="Import it only if it's the file with this fingerprint (SHA-256): Inspect "
        "Package's, or the one its sender published; empty for any",
    )  # fmt: skip
    update = Input(
        bool, default=False,
        description="Update what an earlier version of this package brought, which must be "
        "older and signed by the same key; fails when there's none",
    )  # fmt: skip
    workflows = Output("json")
    count = Output(int)
    imported = Output("json")
    signer = Output("json", description="Who signed it: name, type, fingerprint and public")
    updated = Output(
        "json",
        description="With Update, what it updated: the import, the package's name, the version "
        "it updated from and the one it updated to; empty without",
    )

    async def run(
        self, path: str, conflict: str, backgrounds: bool, fingerprint: str, update: bool
    ) -> dict:
        result = await self.ctx.ops.import_file(
            self.ctx.path(path), conflict, self.ctx.cause,
            backgrounds=backgrounds, fingerprint=fingerprint, update=update,
        )  # fmt: skip
        return {
            "workflows": result["workflows"],
            "count": len(result["workflows"]),
            "imported": result["imported"],
            "signer": result["signature"]["signer"] or {},
            "updated": updated(result),
        }


def updated(result: dict) -> dict:
    """What an import updated (docs/library/sharing/versions.md#updating): its record's id, the
    package's name, and the version before and after; empty when it didn't update."""
    offer = result.get("update")
    if not offer or result.get("conflicts"):
        return {}
    return {
        "import": result.get("import") or offer.get("import"),
        "name": offer.get("name"),
        "updated_from": offer.get("installed"),
        "version": offer.get("version"),
    }


@suggestions("imports")
async def recorded_imports(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return [
        {"value": i["id"], "label": i["name"], "detail": imported(i["when"])}
        for i in ops.list_imports()
    ]


def imported(when: str) -> Message | str:
    """When an import was made, on this machine's clock, as its suggestion's detail."""
    try:
        at = datetime.fromisoformat(when.replace("Z", "+00:00")).astimezone()
    except ValueError:
        return when
    return Message("Imported {date}", date=Dated(at.replace(tzinfo=None)))


@node("sharing.list_imports", label="List Imports", category="Sharing", cache=False)
class ListImports(Node):
    """The Imports list, newest first: each import but a backup, with when, the file's name and
    fingerprint, the conflict rule and Keep ticks, and each thing it added or replaced (`ref`,
    `kind`, `id`, `name`, `replaced`) with its state: unchanged since it arrived, changed, or
    removed. Given an import, only that one, with what else uses each thing (`used_by`)."""

    import_id = Input(
        str, name="Import", default="", suggest="imports",
        description=f"{IMPORT}; empty for every import",
    )  # fmt: skip
    imports = Output("json")
    count = Output(int)

    def run(self, import_id: str) -> dict:
        ops = self.ctx.ops
        found = [ops.get_import(import_id.strip())] if import_id.strip() else ops.list_imports()
        return {"imports": found, "count": len(found)}


@node(
    "sharing.reset_import",
    label="Reset Import",
    category="Sharing",
    side_effects="Replaces documents with their imported copies",
)
class ResetImport(Node):
    """Bring an import's things back as they arrived, losing changes made since: automations
    off and Never Ask reset unless the import kept them; a removed one comes back. A locked
    workflow is left. Outputs what was reset, and what was skipped and why."""

    import_id = Input(str, name="Import", suggest="imports", description=IMPORT)
    things = Input(
        str, multiline=True, default="",
        description="Things' refs (<kind>/<id>, from List Imports), one per line or as a JSON "
        "list; empty for all of them",
    )  # fmt: skip
    reset = Output("json")
    skipped = Output("json")

    async def run(self, import_id: str, things: str) -> dict:
        done = await self.ctx.ops.reset_import(import_id.strip(), keys(things), self.ctx.cause)
        return {"reset": done["reset"], "skipped": done["skipped"]}


@node(
    "sharing.remove_import",
    label="Remove Import",
    category="Sharing",
    side_effects="Deletes what an import added and puts back what it replaced",
)
class RemoveImport(Node):
    """Undo an import: delete what it added (changes since too), put back what it replaced as it
    was, and delete the catalogues it added that are left empty; then drop it from the list. A
    locked workflow it added is kept. Outputs what was removed, put back and kept."""

    import_id = Input(str, name="Import", suggest="imports", description=IMPORT)
    removed = Output("json")
    put_back = Output("json")
    kept = Output("json")

    async def run(self, import_id: str) -> dict:
        done = await self.ctx.ops.remove_import(import_id.strip(), self.ctx.cause)
        return {"removed": done["removed"], "put_back": done["put_back"], "kept": done["kept"]}


@node(
    "sharing.forget_import",
    label="Forget Import",
    category="Sharing",
    side_effects="Deletes an import's record",
)
class ForgetImport(Node):
    """Drop an import from the Imports list, with the copies it kept; its things stay, as
    ordinary saved documents. Outputs the import's id."""

    import_id = Input(str, name="Import", suggest="imports", description=IMPORT)
    forgotten = Output(str, id="import_id", name="Import")

    def run(self, import_id: str) -> dict:
        return {"import_id": self.ctx.ops.forget_import(import_id.strip(), self.ctx.cause)}
