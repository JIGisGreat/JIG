"""The image model loaders (docs/ai/models/generating-images.md): each gives a small description of
a file in its kind's folder, which the steps that compute send to PyTorch's worker, so nothing
heavy passes between nodes and a part not used isn't loaded. Load LoRA adds a LoRA to a diffusion
model's, applied when Sample runs it (docs/ai/models/generating-images.md#loras). Load Checkpoint
gives the three parts of one file, as Stable Diffusion's often come. Image Model Info says what a
file is, so a workflow can choose by it (docs/ai/models/image-runtime.md#image-model-info)."""

from typing import Any

from ...node import Input, Node, Output, node
from ...runtimes.pytorch.schedulers import WEIGHTS
from ...suggest import suggestions
from ..common import MODEL_FILE as FILE
from ..common import model_files as _files

# An empty File's, in the image loaders that have a default.
DEFAULT = ". Empty for the default {kind} (Preferences › AI › Default Models)"


@suggestions("diffusion_models")
async def diffusion_models(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await _files(ops, "diffusion_models")


@suggestions("text_encoders")
async def text_encoders(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await _files(ops, "text_encoders")


@suggestions("vae")
async def vaes(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await _files(ops, "vae")


@suggestions("checkpoints")
async def checkpoints(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await _files(ops, "checkpoints")


@suggestions("loras")
async def loras(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await _files(ops, "loras")


@suggestions("image_models")
async def image_models(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return [{"value": f["name"], "label": f["name"]} for f in ops.pytorch.files.listed()]


@node(
    "image.load_diffusion_model",
    label="Load Diffusion Model",
    category="Image",
    cache=False,
    icon="lucide:box",
    search=("unet", "z-image", "flux", "model", "generate"),
)
class LoadDiffusionModel(Node):
    """A diffusion model's file, the network that makes the picture, as a Diffusion Model for
    Basic Scheduler and the guiders. Weight Type fp8 loads a bf16 file in half the memory; Auto
    does when it fits on the GPU only that way. Loaded when a step first needs it."""

    file = Input(
        str,
        suggest="diffusion_models",
        uses_default="diffusion_models",
        description=FILE.format(folder="diffusion_models") + DEFAULT.format(kind="image model"),
    )
    weight_type = Input(
        "enum",
        options=WEIGHTS,
        default="auto",
        description="How its weights are loaded: Auto, As Stored, or fp8 (half a bf16 file)",
    )
    model = Output("diffusion_model")

    async def run(self, file: str, weight_type: str) -> dict:
        return {
            "model": await self.ctx.ops.image_part(
                "diffusion_models", file, weight_type, default=True
            )
        }


@node(
    "image.load_text_encoder",
    label="Load Text Encoder",
    category="Image",
    cache=False,
    icon="lucide:box",
    search=("clip", "qwen", "t5", "load clip"),
)
class LoadTextEncoder(Node):
    """A text encoder's file, which reads the prompt for the diffusion model (Qwen3 4B for
    Z-Image, CLIP-L for Stable Diffusion 1.5), as a Text Encoder for Encode Prompt."""

    file = Input(
        str,
        suggest="text_encoders",
        uses_default="text_encoders",
        description=FILE.format(folder="text_encoders") + DEFAULT.format(kind="text encoder"),
    )
    text_encoder = Output("text_encoder")

    async def run(self, file: str) -> dict:
        return {"text_encoder": await self.ctx.ops.image_part("text_encoders", file, default=True)}


@node(
    "image.load_vae",
    label="Load VAE",
    category="Image",
    cache=False,
    icon="lucide:box",
    search=("autoencoder", "ae"),
)
class LoadVAE(Node):
    """A VAE's file, which turns latents into pictures and back, as a VAE for VAE Decode and VAE
    Encode."""

    file = Input(
        str,
        suggest="vae",
        uses_default="vae",
        description=FILE.format(folder="vae") + DEFAULT.format(kind="VAE"),
    )
    vae = Output("vae")

    async def run(self, file: str) -> dict:
        return {"vae": await self.ctx.ops.image_part("vae", file, default=True)}


@node(
    "image.load_checkpoint",
    label="Load Checkpoint",
    category="Image",
    cache=False,
    icon="lucide:box",
    search=("checkpoint", "stable diffusion", "sdxl", "sd 1.5", "ckpt", "model"),
)
class LoadCheckpoint(Node):
    """A checkpoint's file, a diffusion model with its text encoder and VAE in one, as Stable
    Diffusion 1.5's and XL's often come: its Model, Text Encoder and VAE, each loaded when a
    step first needs it."""

    file = Input(
        str,
        suggest="checkpoints",
        uses_default="checkpoints",
        description=FILE.format(folder="checkpoints") + DEFAULT.format(kind="image model"),
    )
    model = Output("diffusion_model")
    text_encoder = Output("text_encoder")
    vae = Output("vae")

    async def run(self, file: str) -> dict:
        return await self.ctx.ops.image_checkpoint(file)


@node(
    "image.load_lora",
    label="Load LoRA",
    category="Image",
    cache=False,
    icon="lucide:layers",
    search=("lora", "lycoris", "adapter", "style", "fine-tune"),
)
class LoadLoRA(Node):
    """A LoRA's file added to a Diffusion Model, which changes what it draws (a style, a
    subject), at Strength: 1 as trained, 0 left out, below 0 the opposite. Chain them for more
    than one. It's applied when Sample runs, so changing it never reloads the model."""

    model = Input(
        "diffusion_model",
        description="The diffusion model, from Load Diffusion Model or Load Checkpoint",
    )
    file = Input(str, suggest="loras", description=FILE.format(folder="loras"))
    strength = Input(
        float, default=1.0, min=-10.0, max=10.0, description="How much it changes: 1 as trained"
    )
    out = Output("diffusion_model", id="model", name="Model")

    async def run(self, model: dict, file: str, strength: float) -> dict:
        return {"model": await self.ctx.ops.image_lora(model, file, strength)}


@node(
    "image.model_info",
    label="Image Model Info",
    category="Image",
    cache=False,
    icon="lucide:info",
    search=("model info", "family", "base model", "trigger words", "lora", "checkpoint"),
)
class ImageModelInfo(Node):
    """What an image model's file is, from its header and where it came from: its kind (its
    folder's name), family, whether JIG runs it and why not, parameters, precision, size, whether
    it's loaded, its card's base model, trigger words and licence, and your notes on it, so a
    workflow can choose by the file it's given (a LoRA's trigger words added to the prompt, a
    family's settings)."""

    file = Input(
        str,
        suggest="image_models",
        description="Its folder and file in JIG's models folder (loras/style.safetensors)",
    )
    info = Output("json")
    kind = Output(
        str,
        description="Its folder: diffusion_models, text_encoders, vae, loras, checkpoints, "
        "upscale_models, face_restorers, face_detectors, depth_models, background_models, "
        "segment_models, speech_models or controlnet",
    )
    family = Output(str, description="Empty for one JIG doesn't know")
    runs = Output(bool, description="Whether JIG runs it")
    why = Output(str, name="Why Not", description="Why JIG doesn't run it; empty when it does")
    loaded = Output(bool)
    base_model = Output(str, name="Base Model", description="Its card's; empty when it has none")
    trigger_words = Output("json", name="Trigger Words", description="Its card's, a LoRA's")
    licence = Output(str, description="Its card's; empty when it has none")
    notes = Output(str, description="Yours, from its card in Preferences; empty for none")

    async def run(self, file: str) -> dict:
        got = await self.ctx.ops.image_model_info(file)
        return {
            "info": got,
            "kind": got["kind"] or "",
            "family": got["family"],
            "runs": got["runs"],
            "why": got["why"] or "",
            "loaded": got["loaded"],
            "base_model": got["base_model"] or "",
            "trigger_words": got["trigger_words"],
            "licence": got["licence"] or "",
            "notes": got["notes"],
        }
