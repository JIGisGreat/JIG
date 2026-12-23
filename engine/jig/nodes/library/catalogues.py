"""Catalogue nodes (docs/library/assets.md#catalogues): what the Resource Manager does to
catalogues, through the same operations (docs/architecture/operations/README.md). A catalogue is
named by its path ("Text/Summaries") or id."""

from typing import Any

from ...node import Input, Node, Output, node
from ...suggest import suggestions

CATALOGUE = "A catalogue's path, such as Text/Summaries (List Catalogues has them)"


def catalogue_id(ops: Any, path: str) -> str | None:
    """The id of the catalogue at `path`, made (with its parents) if it doesn't exist."""
    return ops.add_catalogue(path)["id"] if path.strip() else None


@suggestions("catalogues")
async def catalogue_paths(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return [{"value": c["path"], "label": c["path"]} for c in ops.list_catalogues()]


@node("assets.list_catalogues", label="List Catalogues", category="Assets", cache=False)
class ListCatalogues(Node):
    """Every catalogue, with its id and path, in path order."""

    catalogues = Output("json")
    paths = Output("json", description="Just the paths")

    def run(self) -> dict:
        cats = sorted(self.ctx.ops.list_catalogues(), key=lambda c: c["path"].lower())
        return {"catalogues": cats, "paths": [c["path"] for c in cats]}


@node(
    "assets.add_catalogue",
    label="Add Catalogue",
    category="Assets",
    side_effects="Changes the catalogues",
)
class AddCatalogue(Node):
    """A catalogue at a path, with its parents. One that exists already is left as it is."""

    path = Input(str, suggest="catalogues", description=CATALOGUE)
    catalogue = Output(str, id="path", name="Path")
    id = Output(str, name="ID")

    def run(self, path: str) -> dict:
        cat = self.ctx.ops.add_catalogue(path, cause=self.ctx.cause)
        return {"path": cat["path"], "id": cat["id"]}


@node(
    "assets.rename_catalogue",
    label="Rename Catalogue",
    category="Assets",
    side_effects="Changes the catalogues",
)
class RenameCatalogue(Node):
    """Rename a catalogue; what's inside it moves with it. Outputs its new path."""

    catalogue = Input(str, suggest="catalogues", description=CATALOGUE)
    name = Input(str, description="The new name (the last part of the path)")
    path = Output(str)

    def run(self, catalogue: str, name: str) -> dict:
        return {"path": self.ctx.ops.rename_catalogue(catalogue, name, self.ctx.cause)["path"]}


@node(
    "assets.move_catalogue",
    label="Move Catalogue",
    category="Assets",
    side_effects="Changes the catalogues",
)
class MoveCatalogue(Node):
    """Put a catalogue, with what's inside it, into another, or at the top when Into is empty.
    Outputs its new path."""

    catalogue = Input(str, suggest="catalogues", description=CATALOGUE)
    into = Input(str, suggest="catalogues", description=f"{CATALOGUE}; empty for the top")
    path = Output(str)

    def run(self, catalogue: str, into: str) -> dict:
        cat = self.ctx.ops.move_catalogue(catalogue, into.strip() or None, self.ctx.cause)
        return {"path": cat["path"]}


@node(
    "assets.delete_catalogue",
    label="Delete Catalogue",
    category="Assets",
    side_effects="Changes the catalogues",
)
class DeleteCatalogue(Node):
    """Delete a catalogue and those inside it. Their assets become Unassigned.
    Outputs the paths deleted."""

    catalogue = Input(str, suggest="catalogues", description=CATALOGUE)
    deleted = Output("json")

    def run(self, catalogue: str) -> dict:
        gone = self.ctx.ops.delete_catalogue(catalogue, self.ctx.cause)
        return {"deleted": [c["path"] for c in gone]}
