"""Image resource nodes (docs/graph/images/image-values.md#images-as-resources): what the Resource
Manager does to images, through the same operations (docs/architecture/operations/README.md). An
image resource is named by its key, the same `image:<id>` reference an Image socket takes."""

from typing import Any

from ...node import Input, Node, Output, node

IMAGE = "An image resource's key (image:<id>), from List Resources or Import Image"
NAME = "What the Resource Manager calls it"


def _catalogue_id(ops: Any, path: str) -> str | None:
    """The id of the catalogue at `path`, made (with its parents) if it doesn't exist."""
    return ops.add_catalogue(path)["id"] if path.strip() else None


@node(
    "library.import_image",
    label="Import Image",
    category="Assets",
    icon="lucide:image-plus",
    side_effects="Keeps an image as a resource",
    search=("picture", "photo", "resource", "keep", "webp"),
)
class ImportImage(Node):
    """Keep an image as a resource, cleaned up: turned the way its EXIF says, its metadata
    dropped, in sRGB, its longer side at most 2,048 pixels, as WebP. Importing the same picture
    again finds the one there (renamed when Name is given). Outputs it as an Image, which is
    its key."""

    image = Input(
        "image",
        description="An image's reference (image:<id>), from the node or tool that made it, or a "
        "file's path",
    )
    name = Input(str, description=f"{NAME}; empty for the file's name, or Image")
    catalogue = Input(
        str,
        suggest="catalogues",
        description="A catalogue's path, such as Pictures/Avatars; empty for Unassigned",
    )
    kept = Output("image")

    async def run(self, image: str, name: str, catalogue: str) -> dict:
        ops = self.ctx.ops
        cat = _catalogue_id(ops, catalogue)
        found = await ops.import_image(image, name, cat, cause=self.ctx.cause)
        return {"kept": found["key"]}


@node(
    "library.update_image",
    label="Update Image",
    category="Assets",
    icon="lucide:image",
    side_effects="Changes an image resource",
)
class UpdateImage(Node):
    """Rename an image resource or change its description; empty leaves either as it is.
    Outputs its key. Move to Catalogue files it."""

    image = Input("image", description=IMAGE)
    name = Input(str, description=f"{NAME}; empty leaves it")
    description = Input(str, multiline=True, description="What it is; empty leaves it")
    key = Output(str)

    def run(self, image: str, name: str, description: str) -> dict:
        change = {k: v for k, v in (("name", name), ("description", description)) if v.strip()}
        found = self.ctx.ops.update_image(image, change, self.ctx.cause)
        return {"key": found["key"]}


@node(
    "library.delete_image",
    label="Delete Image",
    category="Assets",
    icon="lucide:image-minus",
    side_effects="Deletes an image resource",
)
class DeleteImage(Node):
    """Delete an image resource. What copied it (an agent's picture) keeps its copy, and its
    reference still works for an hour. Outputs its key."""

    image = Input("image", description=IMAGE)
    key = Output(str)

    def run(self, image: str) -> dict:
        return {"key": self.ctx.ops.delete_image(image, self.ctx.cause)}
