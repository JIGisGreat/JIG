"""Copying, moving and deleting files and folders, and making folders."""

from ...node import Input, Node, Output, node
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
    it. It doesn't go to the system's trash. Outputs the path deleted."""

    path = Input(str, subtype="file_path", description=f"The file or folder to delete. {RELATIVE}")
    contents = Input(
        bool,
        name="Folder Contents",
        description="Delete a folder that isn't empty, with everything in it",
    )
    deleted = Output(str, id="path", name="Path")

    def run(self, path: str, contents: bool) -> dict:
        return {"path": str(self.ctx.ops.delete_file(path, contents, self.ctx.cause))}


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
