"""Load 3D Model and Generate Geometry (docs/ai/models/sound-and-3d.md#generating-geometry):
TripoSG's three files described, and a shape made of a picture with them on PyTorch's worker, as
Geometry."""

from typing import Any

from ...messages import Message
from ...node import Input, Node, Output, node
from ...operations.shapes import FINEST, MOST_STEPS, RESOLUTION, ROUGHEST, STEPS
from ...suggest import suggestions
from ..common import MODEL_FILE, model_files, progress


@suggestions("3d_models")
async def models_3d(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await model_files(ops, "3d_models")


@suggestions("clip_vision")
async def image_encoders(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await model_files(ops, "clip_vision")


@node(
    "geometry.load_3d_model",
    label="Load 3D Model",
    category="Geometry",
    cache=False,
    icon="lucide:box",
    search=("triposg", "image to 3d", "3d generation", "dinov2"),
)
class Load3DModel(Node):
    """TripoSG's three files from VAST-AI/TripoSG as a 3D Model for Generate Geometry: its 3D
    model (the transformer folder's diffusion_pytorch_model.safetensors), its image encoder
    (DINOv2 Large, the image_encoder_dinov2 folder's model.safetensors) and its VAE (the vae
    folder's diffusion_pytorch_model.safetensors). Loaded when it first runs, one at a time."""

    model = Input(str, suggest="3d_models", description=MODEL_FILE.format(folder="3d_models"))
    image_encoder = Input(
        str, suggest="clip_vision", description=MODEL_FILE.format(folder="clip_vision")
    )
    vae = Input(
        str, id="vae", name="VAE", suggest="vae", description=MODEL_FILE.format(folder="vae")
    )
    model_3d = Output("model_3d", id="model_3d", name="3D Model")

    async def run(self, model: str, image_encoder: str, vae: str) -> dict:
        return {"model_3d": await self.ctx.ops.model_3d(model, image_encoder, vae)}


@node(
    "geometry.generate",
    label="Generate Geometry",
    category="Geometry",
    slow=True,
    icon="lucide:shapes",
    search=("triposg", "image to 3d", "3d generation", "mesh from image", "shape"),
)
class GenerateGeometry(Node):
    """A shape made by TripoSG of the object in a picture, as Geometry: one mesh, without
    colour or textures. Give it the object cut out (Remove Background's Image), as its alpha is
    what's kept; a picture without one is seen whole, its background too. The same Seed makes the
    same shape; 0 picks one at random, and the shape is still cached."""

    model_3d = Input("model_3d", id="model_3d", name="3D Model", description="From Load 3D Model")
    image = Input(
        "image",
        description="The object's picture, its reference (image:<id>) from the node or tool "
        "that made it, or a file's path",
    )
    seed = Input(int, default=0, min=0, description="The seed; 0 for a random one")
    steps = Input(
        int, default=STEPS, min=1, max=MOST_STEPS, description="How many steps it's made in"
    )
    guidance = Input(
        float,
        default=7.0,
        min=0.0,
        max=20.0,
        description="How closely it follows the picture; 1 or less for not at all",
    )
    resolution = Input(
        int,
        default=RESOLUTION,
        min=ROUGHEST,
        max=FINEST,
        description="The cells a side of the lattice the mesh is made on, rounded to 32: more is "
        "finer, slower and more triangles",
    )
    geometry = Output("geometry", id="geometry", name="Geometry")

    async def run(
        self,
        model_3d: dict,
        image: str,
        seed: int,
        steps: int,
        guidance: float,
        resolution: int,
    ) -> dict:
        show = progress(self)

        def step(i: int, n: int, doing: str) -> None:
            if doing == "making":
                show(i / n * 0.7 if n else None, Message("Step {i} of {n}", i=i, n=n))
            else:
                show(0.7 + i / n * 0.3 if n else None, Message("Decoding {i} of {n}", i=i, n=n))

        made = await self.ctx.ops.generate_geometry(
            model_3d, image, seed, steps, guidance, resolution, step, cause=self.ctx.cause
        )
        return {"geometry": made}
