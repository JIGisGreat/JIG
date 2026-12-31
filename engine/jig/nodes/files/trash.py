"""JIG's trash (docs/editors/file-browser/trash.md): what Delete File or Folder and the File
Browser delete, listed, restored and deleted for good. Delete File or Folder (`manage.py`) puts
things in it."""

from ...node import Input, Node, Output, node

ITEM = "An item's id in the trash, from List Trash's Items or Delete File or Folder's Trash Item"


@node(
    "file.list_trash",
    label="List Trash",
    category="File",
    cache=False,
    icon="lucide:trash",
    search=("deleted", "recycle bin"),
)
class ListTrash(Node):
    """What's in JIG's trash, the latest deleted first: each item's id, name, where it came from
    (from, and its folder), when it was deleted, its kind (file, folder or link) and size. Items
    are kept 30 days, then deleted for good."""

    items = Output("json", description="Each item: id, name, from, folder, deleted, kind, size")
    count = Output(int, description="How many items are in the trash")

    def run(self) -> dict:
        items = self.ctx.ops.list_trash()
        return {"items": items, "count": len(items)}


@node(
    "file.restore",
    label="Restore from Trash",
    category="File",
    side_effects="Restores a file",
    icon="lucide:undo-2",
    search=("undelete", "recover"),
)
class RestoreFromTrash(Node):
    """Put an item in JIG's trash back where it came from, making the folders it was in. If
    something has its name there now, both are kept, the restored one numbered (notes.001.txt).
    Outputs where it went."""

    item = Input(str, description=ITEM)
    restored = Output(str, id="path", name="Path")

    def run(self, item: str) -> dict:
        return {"path": str(self.ctx.ops.restore_from_trash(item, self.ctx.cause)[0])}


@node(
    "file.delete_from_trash",
    label="Delete from Trash",
    category="File",
    side_effects="Deletes a file for good",
    icon="lucide:trash-2",
    search=("permanently", "for good"),
)
class DeleteFromTrash(Node):
    """Delete an item in JIG's trash for good, which can't be undone. Outputs its id."""

    item = Input(str, description=ITEM)
    deleted = Output(str, id="item", name="Item")

    def run(self, item: str) -> dict:
        self.ctx.ops.delete_from_trash(item, self.ctx.cause)
        return {"item": item}


@node(
    "file.empty_trash",
    label="Empty Trash",
    category="File",
    side_effects="Deletes files for good",
    icon="lucide:trash",
    search=("clear",),
)
class EmptyTrash(Node):
    """Delete everything in JIG's trash for good, which can't be undone. Outputs how many items
    went."""

    count = Output(int, description="How many items were deleted")

    def run(self) -> dict:
        return {"count": self.ctx.ops.empty_trash(self.ctx.cause)}
