"""Asset library nodes (docs/library/assets.md#asset-libraries): what Preferences › Save & Load's
Asset Libraries and the Resource Manager's Append do, through the same operations."""

from typing import Any

from ...node import Input, Node, Output, node
from ...suggest import suggestions

LIBRARY = "An asset library's id, from List Asset Libraries"
PATH = "The folder its assets are in, laid out as JIG's data folder, or a shared package (.jig)"


@suggestions("asset_libraries")
async def library_ids(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return [
        {"value": x["id"], "label": x["name"], "detail": x["path"]}
        for x in ops.list_asset_libraries()
    ]


@node("assets.list_libraries", label="List Asset Libraries", category="Assets", cache=False)
class ListAssetLibraries(Node):
    """The asset libraries, Essentials first: each one's id, name, path, whether it's there, and
    how many assets it has; and their assets, each with its key there (lib@<library>:… and the
    like), name, kind, library and catalogue path. With a library, only its assets."""

    library = Input(str, suggest="asset_libraries", description=f"{LIBRARY}; empty for all")
    libraries = Output("json")
    assets = Output("json")

    def run(self, library: str) -> dict:
        ops = self.ctx.ops
        return {
            "libraries": ops.list_asset_libraries(),
            "assets": ops.library_assets(library.strip()),
        }


@node(
    "assets.add_library",
    label="Add Asset Library",
    category="Assets",
    side_effects="Adds an asset library",
)
class AddAssetLibrary(Node):
    """Offer the assets in a folder, or a package, as a library: browsed and linked or appended
    from, never changed. Outputs its id, made from its name."""

    library_name = Input(
        str, id="name", name="Name", description="Its name; empty for its folder's"
    )
    path = Input(str, subtype="dir_path", description=PATH)
    library = Output(str)

    def run(self, name: str, path: str) -> dict:
        return {"library": self.ctx.ops.add_asset_library(name, path, self.ctx.cause)["id"]}


@node(
    "assets.change_library",
    label="Change Asset Library",
    category="Assets",
    side_effects="Changes an asset library",
)
class ChangeAssetLibrary(Node):
    """Rename an asset library, or point it at another folder; what's empty stays. Its id stays,
    so links into it keep working. Outputs its id."""

    library = Input(str, suggest="asset_libraries", description=LIBRARY)
    library_name = Input(str, id="name", name="Name", description="Its new name")
    path = Input(str, subtype="dir_path", description=PATH)
    out = Output(str, id="library_out", name="Library")

    def run(self, library: str, name: str, path: str) -> dict:
        done = self.ctx.ops.change_asset_library(
            library.strip(), name.strip() or None, path.strip() or None, self.ctx.cause
        )
        return {"library_out": done["id"]}


@node(
    "assets.remove_library",
    label="Remove Asset Library",
    category="Assets",
    side_effects="Removes an asset library",
)
class RemoveAssetLibrary(Node):
    """Stop offering an asset library; its folder stays as it is. Outputs its id."""

    library = Input(str, suggest="asset_libraries", description=LIBRARY)
    out = Output(str, id="library_out", name="Library")

    def run(self, library: str) -> dict:
        gone = self.ctx.ops.remove_asset_library(library.strip(), self.ctx.cause)
        return {"library_out": gone["id"]}


@node(
    "assets.append",
    label="Append Asset",
    category="Assets",
    side_effects="Copies an asset into this install",
)
class AppendAsset(Node):
    """Copy an asset from a library into this install, with what it uses there:
    something here already as it is is used as it is, and one whose id is taken here is
    kept as well, under a new id and a .001 name. Outputs its key here."""

    asset = Input(str, description="Its key in the library, from List Asset Libraries")
    key = Output(str)

    async def run(self, asset: str) -> dict:
        return {"key": (await self.ctx.ops.append_asset(asset, self.ctx.cause))["key"]}
