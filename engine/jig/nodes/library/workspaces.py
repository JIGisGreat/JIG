"""Saved workspaces' nodes (docs/library/assets.md#kinds): copies of the window's workspaces,
tiled or canvases, kept as the `workspace` kind, through the same operations as the window's
Save Workspace… and the Resource Manager (docs/architecture/operations/README.md). A saved workspace
is data: nothing here changes the window's own workspaces, which no workflow drives
(docs/library/sharing/nodes-and-api.md#nodes). Their asset metadata and catalogue are set with the
asset nodes, by key."""

from typing import Any

from ...node import Input, Node, Output, node
from ...suggest import suggestions


@suggestions("saved_workspaces")
async def saved_workspace_keys(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return [{"value": w["key"], "label": w["name"]} for w in ops.list_saved_workspaces()]


@suggestions("window_workspaces")
async def window_workspace_names(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return [{"value": name, "label": name} for name in ops.window_workspace_names()]


SAVED = "A saved workspace's key (workspace:<id>), from List Saved Workspaces"
WINDOW = (
    "One of the window's workspaces, by its name as its tab shows it (or its id), from the "
    "layout as the window last saved it"
)


@node(
    "workspaces.list",
    label="List Saved Workspaces",
    category="Workspaces",
    cache=False,
)
class ListSavedWorkspaces(Node):
    """Every saved workspace, by name, asset or not: each one's key, name, icon, whether it's a
    canvas (`canvas`), its catalogue, description and whether it's an asset, and when it last
    changed. They're copies of the window's workspaces, which + adds to the window."""

    workspaces = Output("json")
    count = Output(int)

    def run(self) -> dict:
        found = self.ctx.ops.list_saved_workspaces()
        return {"workspaces": found, "count": len(found)}


@node(
    "workspaces.save",
    label="Save Workspace",
    category="Workspaces",
    side_effects="Saves a workspace",
)
class SaveWorkspace(Node):
    """Save a copy of one of the window's workspaces as a new saved workspace, without its
    editors' content view state (what's selected, zoomed or opened), as an export leaves it out.
    A name that's taken gets .001. The window's workspace stays as it is. Outputs the saved
    one's key and name."""

    workspace = Input(str, suggest="window_workspaces", description=WINDOW)
    key = Output(str)
    name = Output(str)

    def run(self, workspace: str) -> dict:
        done = self.ctx.ops.save_window_workspace(workspace, cause=self.ctx.cause)
        return {"key": done["key"], "name": done["name"]}


@node(
    "workspaces.update",
    label="Update Saved Workspace",
    category="Workspaces",
    side_effects="Changes a saved workspace",
)
class UpdateSavedWorkspace(Node):
    """Write a saved workspace again from one of the window's workspaces: its areas, or a
    canvas's windows, and its icon replace the saved one's; its name, description, catalogue
    and asset metadata are kept. Outputs its key."""

    saved = Input(str, suggest="saved_workspaces", description=SAVED)
    workspace = Input(str, suggest="window_workspaces", description=WINDOW)
    key = Output(str)

    def run(self, saved: str, workspace: str) -> dict:
        ops = self.ctx.ops
        return {"key": ops.save_window_workspace(workspace, saved, self.ctx.cause)["key"]}


@node(
    "workspaces.rename",
    label="Rename Saved Workspace",
    category="Workspaces",
    side_effects="Changes a saved workspace",
)
class RenameSavedWorkspace(Node):
    """Give a saved workspace another name; one another saved workspace has gets .001.
    Outputs its key and the name it got."""

    saved = Input(str, suggest="saved_workspaces", description=SAVED)
    name = Input(str, description="Its new name")
    key = Output(str)
    named = Output(str, name="Name")

    def run(self, saved: str, name: str) -> dict:
        done = self.ctx.ops.update_workspace(saved, {"name": name}, self.ctx.cause)
        return {"key": done["key"], "named": done["name"]}


@node(
    "workspaces.delete",
    label="Delete Saved Workspace",
    category="Workspaces",
    side_effects="Deletes a saved workspace",
)
class DeleteSavedWorkspace(Node):
    """Delete a saved workspace, so + no longer offers it. The window's workspaces stay as they
    are. Outputs its key."""

    saved = Input(str, suggest="saved_workspaces", description=SAVED)
    key = Output(str)

    def run(self, saved: str) -> dict:
        return {"key": self.ctx.ops.delete_workspace(saved, self.ctx.cause)}
