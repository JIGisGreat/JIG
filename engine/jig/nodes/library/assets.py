"""Asset nodes (docs/library/assets.md): what the Resource Manager does to assets, through the same
operations (docs/architecture/operations/README.md); the catalogues' are in catalogues.py.

An asset is named by its key, `lib:<workflow>:<group>`; a saved workflow's id alone means its
root, the whole workflow. Catalogues are named by path ("Text/Summaries") or id."""

from typing import Any

from ...document import Asset
from ...node import Input, Node, Output, node
from ...suggest import suggestions
from ..common import PICTURE
from .catalogues import CATALOGUE, catalogue_id


@suggestions("assets")
async def asset_keys(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return [
        {"value": a["key"], "label": a["name"], "detail": a["workflow"]["name"]}
        for a in ops.list_assets()
        if a["type"] == "workflow"
    ]


ASSET = (
    "An asset key (lib:<workflow>:<group>) from List Assets, or a saved workflow's id for the "
    "whole workflow"
)
# Any kind's asset: what reads or changes them all.
ANY_ASSET = (
    f"{ASSET}; or an agent:, layout:, dashboard:, workspace:, theme:, font:, skill: or prompt: key"
)


@node("assets.list", label="List Assets", category="Assets", cache=False)
class ListAssets(Node):
    """Assets in the library, by name: each one's key, name, catalogue path, description, tags and
    interface. With a catalogue, only the assets in it (and in the catalogues inside it, unless Sub
    Catalogues is off)."""

    catalogue = Input(str, suggest="catalogues", description=f"{CATALOGUE}; empty for every asset")
    sub_catalogues = Input(bool, default=True, description="Include the catalogues inside it too")
    assets = Output("json")
    count = Output(int)

    def run(self, catalogue: str, sub_catalogues: bool) -> dict:
        ops = self.ctx.ops
        paths = {c["id"]: c["path"] for c in ops.list_catalogues()}
        want = catalogue.strip().strip("/")
        found = []
        for a in ops.list_assets():
            path = paths.get(a.get("catalogue") or "")
            if want and not (
                path == want or (sub_catalogues and path and path.startswith(f"{want}/"))
            ):
                continue
            found.append({**a, "catalogue_path": path})
        return {"assets": found, "count": len(found)}


@node("assets.list_resources", label="List Resources", category="Assets", cache=False)
class ListResources(Node):
    """Everything made in JIG, asset or not: workflows, groups that are assets, agents,
    dashboards, layouts, saved workspaces (`canvas` on a canvas), themes, fonts, skills, prompts
    and images. Each has its key, type, name,
    catalogue path, description, whether it's an asset, when it last changed (`updated`) and its
    users (what names it: kind, key and name), as the Resource Manager lists them. Type narrows
    it to one kind; Assets Only leaves out the rest."""

    type = Input(
        "enum",
        options=[
            "any",
            "workflow",
            "agent",
            "dashboard",
            "layout",
            "workspace",
            "theme",
            "font",
            "skill",
            "prompt",
            "image",
        ],
        default="any",
        description="Only this kind; any for every kind",
    )
    assets_only = Input(bool, default=False, description="Only those that are assets")
    resources = Output("json")
    count = Output(int)

    def run(self, type: str, assets_only: bool) -> dict:
        ops = self.ctx.ops
        paths = {c["id"]: c["path"] for c in ops.list_catalogues()}
        found = [
            {**r, "catalogue_path": paths.get(r.get("catalogue") or "")}
            for r in ops.list_resources()
            if (type == "any" or r["type"] == type) and (r["asset"] or not assets_only)
        ]
        return {"resources": found, "count": len(found)}


@node(
    "assets.move_to_catalogue",
    label="Move to Catalogue",
    category="Assets",
    side_effects="Changes a resource",
)
class MoveToCatalogue(Node):
    """File any resource in a catalogue, asset or not: a workflow, an agent, a layout, a saved
    workspace, a skill or an image. A catalogue that doesn't exist
    is made; empty moves it to Unassigned. Outputs its key."""

    resource = Input(
        str,
        suggest="assets",
        description="A workflow (its id or key), or an agent's, a layout's, a saved workspace's, a "
        "skill's or an image's key, from List Resources",
    )
    catalogue = Input(str, suggest="catalogues", description=f"{CATALOGUE}; empty for Unassigned")
    key = Output(str)

    def run(self, resource: str, catalogue: str) -> dict:
        ops = self.ctx.ops
        return {"key": ops.set_catalogue(resource, catalogue_id(ops, catalogue), self.ctx.cause)}


@node("assets.mark", label="Mark as Asset", category="Assets", side_effects="Changes a resource")
class MarkAsAsset(Node):
    """Offer a saved workflow, a group in one, or another resource (an
    agent, a dashboard, a layout, a saved workspace) for reuse. Outputs its asset key. Its
    metadata is kept if it's an asset already."""

    asset = Input(str, suggest="workflows", description=ANY_ASSET)
    key = Output(str)

    def run(self, asset: str) -> dict:
        ops = self.ctx.ops
        meta = ops.asset_meta(asset) or Asset()
        return {"key": ops.set_asset(asset, meta, self.ctx.cause)}


@node("assets.clear", label="Clear Asset", category="Assets", side_effects="Changes a resource")
class ClearAsset(Node):
    """It's no longer offered for reuse. Links to it keep working."""

    asset = Input(str, suggest="assets", description=ANY_ASSET)
    key = Output(str)

    def run(self, asset: str) -> dict:
        return {"key": self.ctx.ops.set_asset(asset, None, self.ctx.cause)}


@node(
    "assets.set_metadata",
    label="Set Asset Metadata",
    category="Assets",
    side_effects="Changes a resource",
)
class SetAssetMetadata(Node):
    """Change an asset's metadata, marking it as an asset if it isn't one. Fields left empty
    are left as they are. A catalogue that doesn't exist is made. Tags are separated by commas."""

    asset = Input(str, suggest="assets", description=ANY_ASSET)
    description = Input(str, multiline=True, description="What it does. Empty leaves it as it is")
    catalogue = Input(str, suggest="catalogues", description=CATALOGUE)
    tags = Input(str, description="Comma-separated, replacing the asset's tags")
    author = Input(str, description="Who made it. Empty leaves it as it is")
    licence = Input(
        str, description="Its licence, such as MIT or CC-BY-4.0. Empty leaves it as it is"
    )
    copyright = Input(str, description="Its copyright notice. Empty leaves it as it is")
    key = Output(str)

    def run(self, asset: str, catalogue: str, tags: str, **text: str) -> dict:
        ops = self.ctx.ops
        meta = ops.asset_meta(asset) or Asset()
        change: dict[str, Any] = {k: v for k, v in text.items() if v.strip()}
        if catalogue.strip():
            change["catalogue"] = catalogue_id(ops, catalogue)
        if tags.strip():
            change["tags"] = [t.strip() for t in tags.split(",") if t.strip()]
        return {"key": ops.set_asset(asset, meta.model_copy(update=change), self.ctx.cause)}


@node(
    "assets.set_preview",
    label="Set Asset Preview",
    category="Assets",
    side_effects="Changes an asset",
)
class SetAssetPreview(Node):
    """Give an asset a preview picture, shown on its tile in the Resource Manager and its
    sidebar (docs/library/assets.md#previews), kept small; an empty path takes it away, so it
    shows its kind's icon. It must be an asset already. Outputs its key."""

    asset = Input(str, suggest="assets", description=ANY_ASSET)
    path = Input(str, name="Picture", subtype="file_path", picture="shown", description=PICTURE)
    key = Output(str)

    async def run(self, asset: str, path: str) -> dict:
        done = await self.ctx.ops.set_asset_preview(asset, path, self.ctx.cause)
        return {"key": done["key"]}


@node("assets.get_content", label="Get Asset Content", category="Assets", cache=False)
class GetAssetContent(Node):
    """What a model reads about an asset to describe it
    (docs/library/assets.md#drafting-a-description): its kind, name and description, and its
    content as text. A workflow's is its inputs, outputs, nodes and links; an agent's its
    behaviour, system prompt, tools and skills; a skill's or prompt's its text; a layout's or
    dashboard's what it shows. Link it to Describe Asset, then Set Asset Metadata, to describe
    assets in a workflow."""

    asset = Input(str, suggest="assets", description=ANY_ASSET)
    kind = Output(str)
    name = Output(str)
    description = Output(str)
    content = Output(str)

    def run(self, asset: str) -> dict:
        return self.ctx.ops.asset_content(asset)
