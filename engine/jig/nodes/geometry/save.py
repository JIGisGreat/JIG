"""Save Geometry."""

from ...geometry import SAVE_FORMATS
from ...node import Input, Node, Output, node
from ..common import FILE, FOLDER, if_exists_inputs, saved
from .read import GEOMETRY


@node(
    "geometry.save",
    label="Save Geometry",
    category="Geometry",
    side_effects="Writes a file",
    icon="lucide:save",
    search=("3d", "mesh", "model", "export", "write", "gltf", "glb", "usd", "usdz"),
)
class SaveGeometry(Node):
    """Save a geometry as a file, as the save nodes save: GLB, glTF with its data inside it, or
    USD (USDZ, USDC, USDA or USD), which Format gives File as its extension. Each part is named
    as its instance; glTF's faces are made triangles, its materials and textures going with it,
    and USD's are kept as they are, without materials yet. Outputs the geometry, to go on
    from, and the file's path, folder and name."""

    geometry = Input("geometry", description=GEOMETRY)
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str,
        default="geometry",
        subtype="file_path",
        folder="folder",
        description=f"{FILE}. Its extension is Format's, which replaces a 3D file's",
    )
    format = Input(
        "enum",
        options=SAVE_FORMATS,
        default="glb",
        description="The kind of file, which gives File its extension",
    )
    if_exists, delimiter, padding = if_exists_inputs()
    out = Output("geometry", id="geometry", name="Geometry")
    path = Output(str)
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)

    async def run(
        self,
        geometry: object,
        folder: str,
        file: str,
        format: str,
        if_exists: str,
        delimiter: str,
        padding: int,
    ) -> dict:
        ops = self.ctx.ops
        path, value = await ops.save_geometry(
            geometry,
            folder,
            file,
            format=format,
            if_exists=if_exists,
            padding=padding,
            delimiter=delimiter,
            cause=self.ctx.cause,
        )
        return {"geometry": value, **saved(path)}
