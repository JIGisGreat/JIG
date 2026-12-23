"""Load Geometry and Geometry Info."""

from ...node import Input, Node, Output, node
from ..common import RELATIVE

PATH = (
    "A glTF (.gltf, .glb), OBJ or USD (.usd, .usda, .usdc, .usdz) file, with what it names "
    f"beside it. {RELATIVE}"
)
# A Geometry input's value, as a model gives it.
GEOMETRY = (
    "Geometry, as the node or tool that made it gives it (its geometry:<id>), or a 3D file's path"
)
COUNT = "As Realize Instances would make them: every instance's counted"


@node(
    "geometry.load",
    label="Load Geometry",
    category="Geometry",
    cache=False,
    icon="lucide:box",
    search=(
        "3d",
        "mesh",
        "model",
        "import",
        "open",
        "gltf",
        "glb",
        "obj",
        "wavefront",
        "usd",
        "usdz",
    ),
)
class LoadGeometry(Node):
    """A 3D file as Geometry, read and copied into the cache, so the run's results don't change
    when the file does: glTF 2.0 (.gltf with its buffers and pictures, or .glb), OBJ with its
    .mtl, or USD (.usd, .usda, .usdc, .usdz), its stage composed. Each of its parts (a glTF
    node's mesh, an OBJ object, a USD mesh) is an instance, named as the file names it; glTF's
    and OBJ's materials and textures are kept, USD's not yet. A file compressed by Draco or
    meshopt can't be read yet."""

    path = Input(str, subtype="file_path", description=PATH)
    geometry = Output("geometry")

    async def run(self, path: str) -> dict:
        return {"geometry": await self.ctx.ops.load_geometry(path, cause=self.ctx.cause)}


@node(
    "geometry.info",
    label="Geometry Info",
    category="Geometry",
    cache=False,
    icon="lucide:box",
    search=("3d", "mesh", "count", "vertices", "triangles", "bounds", "size", "attributes"),
)
class GeometryInfo(Node):
    """What a geometry is: how many points, edges, faces and corners it has, as Realize
    Instances would make them, and its own instances; the box around it (Min and Max, Z up);
    its attributes (each one's name, domain and type); and its parts' names."""

    geometry = Input("geometry", description=GEOMETRY)
    points = Output(int, description=COUNT)
    edges = Output(int, description=COUNT)
    faces = Output(int, description=COUNT)
    corners = Output(int, description=COUNT)
    instances = Output(int, description="Its own instances, as Domain Size counts them")
    min = Output("vector3", description="The box's lowest corner")
    max = Output("vector3", description="The box's highest corner")
    attributes = Output("json", description="Each attribute's name, domain and type")
    parts = Output("json", description="Each instance's name, as its file named it")

    async def run(self, geometry: object) -> dict:
        return await self.ctx.ops.geometry_info(geometry, cause=self.ctx.cause)
