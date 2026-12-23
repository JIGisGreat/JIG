"""Load Material and Save Material (docs/nodes/materials.md#load-material-and-save-material)."""

from ...node import Input, Node, Output, node
from ..common import FILE, FOLDER, RELATIVE, if_exists_inputs, saved

MATERIAL = (
    "A material, as Surface Material or Load Material gives it (its material:<id>), or a .mtlx "
    "file's path"
)


@node(
    "material.load",
    label="Load Material",
    category="Material",
    cache=False,
    icon="lucide:palette",
    search=("materialx", "mtlx", "shader", "import", "open", "read"),
)
class LoadMaterial(Node):
    """A MaterialX file (.mtlx) as a Material, read and copied into the cache with the images it
    names beside it, so the run's results don't change when they do. Its nodes are checked
    against MaterialX's definitions; one that includes another file, or names images by tile or
    frame, can't be read yet."""

    path = Input(str, subtype="file_path", description=f"A .mtlx file. {RELATIVE}")
    material = Output("material")

    async def run(self, path: str) -> dict:
        return {"material": await self.ctx.ops.load_material(path, cause=self.ctx.cause)}


@node(
    "material.save",
    label="Save Material",
    category="Material",
    side_effects="Writes files",
    icon="lucide:save",
    search=("materialx", "mtlx", "shader", "export", "write"),
)
class SaveMaterial(Node):
    """Save a material as a MaterialX file (.mtlx), as the save nodes save, each image it names
    written beside it as the file's name and its node's (brick_image1.png), which the file names.
    Outputs the material, to go on from, and the file's path, folder and name."""

    material = Input("material", description=MATERIAL)
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str,
        default="material",
        subtype="file_path",
        folder="folder",
        description=f"{FILE}. Its extension is .mtlx",
    )
    if_exists, delimiter, padding = if_exists_inputs()
    out = Output("material", id="material", name="Material")
    path = Output(str)
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)

    async def run(
        self,
        material: object,
        folder: str,
        file: str,
        if_exists: str,
        delimiter: str,
        padding: int,
    ) -> dict:
        path, value = await self.ctx.ops.save_material(
            material,
            folder,
            file,
            if_exists=if_exists,
            padding=padding,
            delimiter=delimiter,
            cause=self.ctx.cause,
        )
        return {"material": value, **saved(path)}
