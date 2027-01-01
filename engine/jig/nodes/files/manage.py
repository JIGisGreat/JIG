"""Copying, moving and deleting files and folders, and making folders."""

from pathlib import Path
from typing import Any

from ...node import Input, Node, Output, node
from ...operations.errors import Invalid
from ..common import RELATIVE


@node(
    "file.copy",
    label="Copy File or Folder",
    category="File",
    side_effects="Copies a file",
    icon="lucide:copy",
    search=("duplicate",),
)
class CopyFile(Node):
    """Copy a file or folder into another folder, under a new name, or both. Outputs the copy's
    path."""

    path = Input(str, subtype="file_path", description=f"The file or folder to copy. {RELATIVE}")
    to_folder = Input(
        str,
        subtype="dir_path",
        description=f"Where to put the copy. Empty: the same folder. {RELATIVE}",
    )
    name = Input(str, description="The copy's name. Empty: the same name")
    overwrite = Input(bool, description="Replace what's there with that name; off, that's an error")
    copied = Output(str, id="path", name="Path")

    def run(self, path: str, to_folder: str, name: str, overwrite: bool) -> dict:
        target = self.ctx.ops.copy_file(path, to_folder, name, overwrite, self.ctx.cause)
        return {"path": str(target)}


@node(
    "file.move",
    label="Move File or Folder",
    category="File",
    side_effects="Moves a file",
    icon="lucide:move",
    search=("rename",),
)
class MoveFile(Node):
    """Move a file or folder to another folder, rename it, or both. Outputs its new path."""

    path = Input(
        str, subtype="file_path", description=f"The file or folder to move or rename. {RELATIVE}"
    )
    to_folder = Input(
        str,
        subtype="dir_path",
        description=f"Where to move it. Empty: stay in the same folder. {RELATIVE}",
    )
    name = Input(str, description="Its new name. Empty: keep the name")
    overwrite = Input(bool, description="Replace what's there with that name; off, that's an error")
    moved = Output(str, id="path", name="Path")

    def run(self, path: str, to_folder: str, name: str, overwrite: bool) -> dict:
        target = self.ctx.ops.move_file(path, to_folder, name, overwrite, self.ctx.cause)
        return {"path": str(target)}


@node(
    "file.delete",
    label="Delete File or Folder",
    category="File",
    side_effects="Deletes a file",
    icon="lucide:trash-2",
    search=("remove",),
)
class DeleteFile(Node):
    """Delete a file, or a folder: an empty one, or with Folder Contents one with everything in
    it, and any more given. It goes to JIG's trash, kept 30 days and restored with Restore from
    Trash, unless Permanently is on; workflows made before JIG had a trash delete into it too.
    Outputs the path deleted, and its Trash Item's id."""

    path = Input(str, subtype="file_path", description=f"The file or folder to delete. {RELATIVE}")
    contents = Input(
        bool,
        name="Folder Contents",
        description="Delete a folder that isn't empty, with everything in it",
    )
    more = Input(
        "json",
        default=[],
        description="More files or folders to delete with it, a list of paths; [] for none. One "
        "that can't be deleted stops the run once the others are",
    )
    permanently = Input(
        bool,
        description="Delete it for good rather than into JIG's trash, which can't be undone. "
        "Something in the trash already, or holding it, can only be deleted so",
    )
    deleted = Output(str, id="path", name="Path")
    item = Output(
        str,
        name="Trash Item",
        description="Its id in the trash, for Restore from Trash; empty when deleted for good",
    )

    def run(self, path: str, contents: bool, more: Any = None, permanently: bool = False) -> dict:
        ops, cause = self.ctx.ops, self.ctx.cause
        if more:
            if not isinstance(more, list) or not all(isinstance(x, str) for x in more):
                raise Invalid("More is a list of paths")
            done = ops.delete_files([path, *more], contents, cause, permanently)
            if refused := done["for_good"] + done["failed"]:
                raise Invalid(
                    "Deleted {done} of {count}. Couldn't delete {names}: {reason}",
                    done=len(done["deleted"]),
                    count=len(done["deleted"]) + len(refused),
                    names=", ".join(Path(x["path"]).name for x in refused[:3])
                    + ("…" if len(refused) > 3 else ""),
                    reason=refused[0].get("error") or "",
                )
            # The first's, as it was given alone.
            item = done["items"][0] if done["items"] else None
            return {"path": done["deleted"][0], "item": item["id"] if item else ""}
        if permanently:
            return {"path": str(ops.delete_file(path, contents, cause, True)), "item": ""}
        item = ops.trash_file(path, contents, cause)
        return {"path": item["from"], "item": item["id"]}


@node(
    "file.make_folder",
    label="Make Folder",
    category="File",
    side_effects="Makes a folder",
    icon="lucide:folder-plus",
    search=("create", "new", "directory", "mkdir"),
)
class MakeFolder(Node):
    """Make a folder, and the folders above it. One that's already there is fine. Outputs its
    path."""

    path = Input(
        str,
        default="new folder",
        subtype="dir_path",
        description=RELATIVE,
    )
    made = Output(str, id="path", name="Path")

    def run(self, path: str) -> dict:
        return {"path": str(self.ctx.ops.make_folder(path, self.ctx.cause))}
