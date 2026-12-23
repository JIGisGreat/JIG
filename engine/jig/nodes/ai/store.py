"""The model store (docs/ai/models/model-store.md): what a repository or link offers, and
JIG's own models downloaded, converted, added from a file and deleted, through the same
operations as Preferences › AI › Models. List Models on JIG's connection lists those there. Image
model files (docs/ai/models/image-runtime.md#image-model-files) are offered, downloaded, added and
deleted by the same nodes; their settings and notes are `model_settings.py`'s."""

from collections.abc import Callable

from ...messages import Message
from ...node import Input, Node, Output, node
from ...runtimes import converting
from ..common import progress

SOURCE = (
    "A Hugging Face repository (hf.co/owner/name, or owner/name), one on another hub that "
    "answers Hugging Face's API, a Git repository with LFS (github.com/owner/name, GitLab's, "
    "Codeberg's, or an address ending in .git), a link to a GGUF or safetensors file, or a "
    "Civitai model's page"
)


# What converting says of each of its steps.
STEPS = {
    "convert": Message("Converting"),
    "quantize": Message("Quantizing"),
    "projector": Message("Converting its projector"),
}


def downloading(n: Node) -> Callable[[dict], None]:
    """A model download's progress, shown on the node `n`."""
    show = progress(n)

    def going(p: dict) -> None:
        if said := STEPS.get(p["step"]):  # thousandths, after downloading
            show(p["done"] / 1000, said)
        elif p.get("total"):
            done, total = f"{p['done'] / 1e9:.1f}", f"{p['total'] / 1e9:.1f}"
            said = (
                Message("Checking: {done} of {total} GB", done=done, total=total)
                if p["step"] == "check"
                else Message("Downloading: {done} of {total} GB", done=done, total=total)
            )
            show(p["done"] / p["total"], said)

    return going


@node("ai.model_files", label="Model Files", category="AI", cache=False, search=("hugging face",))
class ModelFiles(Node):
    """What a repository or link offers before anything is downloaded: each GGUF model in it (a
    quantization, its parts together when it's split) with its name, size, quantization, whether JIG
    has it (`have`, and `changed` when its file there isn't the one downloaded, so Pull Model
    downloads it again), and whether it runs on this machine (`place.where`: gpu, partly, cpu or
    none, with the largest context that fits on the GPU); and what the model is, from its file's
    header: family, parameters, what it's for, trained context, the memory each token of context
    takes, and whether JIG's llama.cpp loads it (`loads`, and `image` for an image model's file,
    which it never does). Image model files (safetensors, and a Civitai model's) are in Images, each
    with its kind, family, parameters, precision, `have` and `changed`, and whether it runs here
    (`place.where`: gpu, fp8, partly, cpu or none). A language model in safetensors is in
    Convert: its architecture, or why llama.cpp's converter can't convert it, its files' size,
    whether its tokenizer may need its own code, which Pull Model never runs, and the
    quantizations it can be made."""

    source = Input(str, description=SOURCE)
    models = Output("json")
    names = Output("json", description="The models' and image files' names, for Pull Model's File")
    model = Output("json", description="What the model is; null when its header can't be read")
    images = Output("json", description="The image model files")
    convert = Output(
        "json",
        description="A language model in safetensors to convert, for Pull Model; null for none",
    )

    async def run(self, source: str) -> dict:
        got = await self.ctx.ops.browse_models(source)
        return {
            "models": got["models"],
            "names": [m["name"] for m in [*got["models"], *got["images"]]],
            "model": got["model"],
            "images": got["images"],
            "convert": got.get("convert"),
        }


@node(
    "ai.pull_model",
    label="Pull Model",
    category="AI",
    slow=True,
    side_effects="Downloads a model",
    search=("download", "hugging face", "gguf", "civitai", "safetensors"),
)
class PullModel(Node):
    """Download a model into JIG from a repository or link, going on with one begun, and checked
    against the hub's or LFS's checksum (Git's own id for a file committed into a Git repository
    itself); one JIG has whose file there has changed is downloaded again in its place. Where it
    came from is kept beside it. A language model in safetensors is downloaded and converted, as
    Convert Model does, the download then deleted. Its own code is never run: a model whose
    tokenizer needs it is added from Add Model, in Preferences › AI, where it can be allowed.
    Outputs its model value once it's there. Stopped waiting, the download goes on."""

    source = Input(str, description=SOURCE)
    file = Input(
        str,
        description=(
            "Which of its models: a name or quantization (Q4_K_M), or an image file's name, from "
            "Model Files. Empty when there's only one. For a language model in safetensors, the "
            "quantization it's converted to, Q4_K_M when empty; for a LoRA adapter, F32, F16, "
            "BF16 or Q8_0, F16 when empty"
        ),
    )
    model = Output("model", description="Its model value (jig:<name>)")
    size = Output(int, description="Its size in bytes")

    async def run(self, source: str, file: str) -> dict:
        got = await self.ctx.ops.pull_model(source, file, downloading(self), self.ctx.cause)
        return {"model": got["value"], "size": got["size"]}


@node(
    "ai.import_model",
    label="Import Model",
    category="AI",
    slow=True,
    side_effects="Adds a model",
    search=("gguf", "add model", "safetensors"),
)
class ImportModel(Node):
    """Add a GGUF file as one of JIG's models, or an image model's safetensors file into its
    kind's folder: linked where it's on the same drive as JIG's data, so it takes no more room,
    else copied. Outputs its model value."""

    path = Input(
        str,
        subtype="file_path",
        description="The GGUF or safetensors file, relative to the files folder",
    )
    model = Output("model", description="Its model value (jig:<name>)")

    async def run(self, path: str) -> dict:
        got = await self.ctx.ops.import_model(str(self.ctx.path(path)), self.ctx.cause)
        return {"model": got["value"]}


@node(
    "ai.convert_model",
    label="Convert Model",
    category="AI",
    slow=True,
    side_effects="Adds a model",
    search=("safetensors", "gguf", "quantize", "llama.cpp"),
)
class ConvertModel(Node):
    """Make a language model in safetensors one of JIG's models: its folder, with its config,
    tokenizer and safetensors files, made a GGUF file by llama.cpp's converter and quantized by
    its llama-quantize, a vision model's projector beside it. A PEFT LoRA adapter's folder
    (adapter_config.json and adapter_model.safetensors) is made an adapter, for a model's
    Adapters setting, against its base model's config. Needs llama.cpp and PyTorch, in whose
    Python the converter runs. Outputs its model value."""

    path = Input(
        str,
        subtype="dir_path",
        description="The model's folder, relative to the files folder",
    )
    quantization = Input(
        "enum",
        options=[("", "Auto"), *((q, q) for q in converting.QUANTIZATIONS)],
        default="",
        description=(
            "Its quantization: Auto is Q4_K_M for a model and F16 for an adapter, which is made "
            "F32, F16, BF16 or Q8_0. BF16, F16 and F32 as the converter makes them. IQ1, IQ2, "
            "IQ3_XXS and Q2_K_S need an importance matrix, which JIG doesn't make yet"
        ),
    )
    model_name = Input(
        str,
        id="name",
        name="Name",
        description="Its name; empty: the folder's, with its quantization",
    )
    base = Input(
        str,
        subtype="dir_path",
        description=(
            "For a LoRA adapter, a folder with its base model's config.json, relative to the "
            "files folder; empty: the base its adapter_config.json names, its config read from "
            "the hub. Not used for a model"
        ),
    )
    model = Output("model", description="Its model value (jig:<name>)")
    size = Output(int, description="Its size in bytes")

    async def run(self, path: str, quantization: str, name: str, base: str) -> dict:
        show = progress(self)

        def going(p: dict) -> None:
            show(p["done"], STEPS[p["step"]])

        based = str(self.ctx.path(base)) if base.strip() else ""
        got = await self.ctx.ops.convert_model(
            str(self.ctx.path(path)), quantization, name, going, self.ctx.cause, based
        )
        return {"model": got["value"], "size": got["size"]}


@node(
    "ai.delete_model",
    label="Delete Model",
    category="AI",
    side_effects="Deletes a model's files",
)
class DeleteModel(Node):
    """Delete one of JIG's own models, or an image model's file, unloading it first. Outputs its
    name. Another connection's models are deleted where they run."""

    model = Input(
        "model", description="The model: one of JIG's (jig:<name>, jig:vae/<file> for an image's)"
    )
    deleted = Output(str, description="Its name")

    async def run(self, model: str) -> dict:
        got = await self.ctx.ops.delete_model(model, self.ctx.cause)
        return {"deleted": got["name"]}


@node(
    "ai.discard_download",
    label="Discard Download",
    category="AI",
    side_effects="Deletes a download's files",
)
class DiscardDownload(Node):
    """Stop a model's download if it's going, and delete what it downloaded, as Discard does in
    Preferences › AI › Models. Outputs its name."""

    name = Input(str, description="The model downloading: its name, as Model Files lists it")
    discarded = Output(str, description="Its name")

    async def run(self, name: str) -> dict:
        got = await self.ctx.ops.discard_model_download(name.removeprefix("jig:"), self.ctx.cause)
        return {"discarded": got["name"]}
