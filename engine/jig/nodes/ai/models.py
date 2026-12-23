"""The models of any connection (docs/ai/models/nodes.md): those listed, those loaded,
one model's details and what it costs to run, the connection a model value is on, and loading
and unloading one."""

from ...node import Input, Node, Output, node
from ...types import MODEL_KINDS
from .connections import CONNECTION

KIND = "The kind of model: chat, embedding, vision or image. Empty for every kind"


@node("ai.list_models", label="List Models", category="AI", cache=False)
class ListModels(Node):
    """Every connection's models, as the model fields list them: each one's model value, name,
    connection, kinds, size on disk, parameter size, quantization, when it was changed and, for
    JIG's own, whether its llama.cpp loads it (`loads`) (null where its service doesn't say). A
    connection that can't be listed is left out, unless it's the one named."""

    connection = Input(
        str, suggest="connections", description=f"{CONNECTION}. Empty for every connection"
    )
    kind = Input(
        "enum",
        options=[
            ("", "Any"),
            ("chat", "Chat"),
            ("embedding", "Embedding"),
            ("vision", "Vision"),
            ("image", "Image"),
        ],
        default="",
        description=KIND,
    )
    models = Output("json")
    values = Output("json", description="Their model values, for a model input")

    async def run(self, connection: str, kind: str) -> dict:
        found = await self.ctx.ops.list_models(connection.strip(), kind)
        return {"models": found, "values": [m["value"] for m in found]}


@node("ai.loaded_models", label="Loaded Models", category="AI", cache=False)
class LoadedModels(Node):
    """The models loaded now by every connection that loads them (JIG's own, Ollama's), or by
    one: each one's model value, name, connection, memory in bytes (size, and how much of it is
    in VRAM), context length and when it'll be unloaded."""

    connection = Input(
        str,
        suggest="connections",
        description=f"{CONNECTION}. Empty for every one that loads models",
    )
    models = Output("json")
    values = Output("json", description="Their model values, for a model input")

    async def run(self, connection: str) -> dict:
        found = await self.ctx.ops.loaded_models(connection.strip())
        return {"models": found, "values": [m["value"] for m in found]}


MODEL = "The model; empty uses the default chat model (Preferences › AI)"


@node(
    "ai.load_model",
    label="Load Model",
    category="AI",
    slow=True,
    side_effects="Loads a model into memory",
)
class LoadModel(Node):
    """Load a model into memory now, so the run that needs it doesn't wait for it: JIG's own
    runtime starts a worker for it, and a server that loads its own, as Ollama does, loads it.
    Outputs its model value, once it's loaded."""

    model = Input("model", subtype="chat", description=MODEL)
    loaded = Output("model", description="Its model value")

    async def run(self, model: str) -> dict:
        return {"loaded": await self.ctx.ops.load_model(model, self.ctx.cause)}


@node(
    "ai.unload_model",
    label="Unload Model",
    category="AI",
    side_effects="Unloads a model from memory",
)
class UnloadModel(Node):
    """Unload a model, giving its memory back: JIG's own runtime stops its worker, and a server
    that loads its own, as Ollama does, unloads it. Outputs its model value."""

    model = Input("model", subtype="chat", description=MODEL)
    unloaded = Output("model", description="Its model value")

    async def run(self, model: str) -> dict:
        return {"unloaded": await self.ctx.ops.unload_model(model, self.ctx.cause)}


@node("ai.model_info", label="Model Info", category="AI", icon="lucide:cpu", cache=False)
class ModelInfo(Node):
    """A model's details and what it costs to run: size on disk, parameters, quantization,
    capabilities and trained context length; whether it's loaded and how much of it is in VRAM;
    the memory each token of context takes; and, when its connection runs on this machine, the
    largest context that fits in the GPU beside it (docs/editors/agents.md#sidebar-n), one of
    JIG's counted with its settings and with where it came from (`origin`: its source, link,
    day, files' checksums and its card's licence, base model and description), your `notes`,
    and whether its llama.cpp loads it (`loads`, and `image` for an image model's file, which it
    never does). A model on an online service has only what its list says."""

    model = Input("model", subtype="chat", description=MODEL)
    info = Output("json")
    loaded = Output(bool)
    context_length = Output(int, name="Context Length", description="0 when it isn't known")
    kv_per_token = Output(
        int,
        name="Memory per Token",
        description="Bytes of KV cache each token of context takes, at its type",
    )
    fits = Output(int, name="Context That Fits", description="0 when it can't be told")

    async def run(self, model: str) -> dict:
        got = await self.ctx.ops.model_info(model)
        return {
            "info": got,
            "loaded": got["loaded"] is not None,
            "context_length": got["context_length"] or 0,
            "kv_per_token": got["kv_per_token"] or 0,
            "fits": (got["fit"] or {}).get("context", 0),
        }


@node(
    "ai.model_connection",
    label="Model Connection",
    category="AI",
    cache=False,
    search=("which connection", "default model"),
)
class ModelConnection(Node):
    """The connection a model value is on, as a run finds it, without asking the model anything:
    a value naming its connection, a bare name as whichever connection has it, or an empty value
    as the default model of its Kind. Connection is its id, name, kind and kind's label, empty
    when no connection is found, which isn't an error. An image model is one a connection offers
    (OpenAI's); JIG's own image model files aren't model values, so Image Model Info covers
    them."""

    model = Input(
        "model",
        subtype_by_menu="kind",
        description="The model value; empty for the default model of its kind",
    )
    kind = Input(
        "enum",
        options=[(k, k.title()) for k in MODEL_KINDS],
        default="chat",
        description="The kind of model it's for, whose default an empty value is. Image is a "
        "connection's image models; JIG's own image files are Image Model Info's",
    )
    connection = Output("json")
    found = Output(bool)
    connection_id = Output(
        str, id="id", name="ID", description="Its id, for a Connection input; empty for none"
    )
    name = Output(str, description="Its name; empty for none")

    async def run(self, model: str, kind: str) -> dict:
        got = await self.ctx.ops.model_connection(model, kind)
        return {
            "connection": got or {},
            "found": got is not None,
            "id": (got or {}).get("id", ""),
            "name": (got or {}).get("name", ""),
        }


@node("ai.context_window", label="Context Window", category="AI", cache=False)
class ContextWindow(Node):
    """How many tokens a chat model sees at once, what compaction measures a history against
    (docs/ai/context.md#the-context-window): the Context Length when it's set; at 0, what fits on
    this machine for a connection that runs here, which the model is loaded with; else the window
    its runtime said it ran in last; else the context it was trained with. From says which."""

    model = Input("model", subtype="chat", description=MODEL)
    length = Input(
        int,
        id="context_length",
        name="Context Length",
        default=0,
        min=0,
        description="The window the model is given; 0 for what fits, as the Agent node's",
    )
    window = Output(int, description="0 when it can't be told")
    told = Output(
        str,
        id="from",
        name="From",
        description="Where the window came from: set, fits, runtime or trained",
    )

    async def run(self, model: str, context_length: int) -> dict:
        got = await self.ctx.ops.context_window(model, context_length)
        return {"window": got["window"], "from": got["from"]}
