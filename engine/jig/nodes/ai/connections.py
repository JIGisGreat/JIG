"""Connections (docs/ai/models/connections.md), through the same operations as Preferences › AI."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ...providers import KINDS
from ...settings import Settings
from ...suggest import suggestions
from ...types import DEFAULT_KINDS, DEFAULT_LABELS
from ..common import FIELDS, changes_with

CONNECTION = "A connection's id, from List Connections"
URL = "Its address; empty for its kind's own (for Ollama, OLLAMA_HOST)"
KEY = (
    "The name of the environment variable holding its key, such as ANTHROPIC_API_KEY; empty for "
    "none. The key itself is set as that variable, in Preferences › Environment or with Set "
    "Variable"
)
LOCAL = "Whether it runs on this machine, for what fits its GPU"


@suggestions("connections")
async def connection_ids(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [
        {"value": c["id"], "label": c["name"], "detail": c["label"]} for c in ops.list_connections()
    ]


@node("ai.list_connections", label="List Connections", category="AI", cache=False)
class ListConnections(Node):
    """The connections models are reached through: each one's id, name, kind, address (as set,
    and the one it comes to), its key's variable and whether that's set, and whether it runs on
    this machine. Keys' values are never given."""

    connections = Output("json")
    ids = Output("json")

    def run(self) -> dict:
        found = self.ctx.ops.list_connections()
        return {"connections": found, "ids": [c["id"] for c in found]}


@node(
    "ai.add_connection",
    label="Add Connection",
    category="AI",
    side_effects="Adds a connection",
)
class AddConnection(Node):
    """A new connection to a service models run on. Outputs its id, made from its name, which
    model values name it by."""

    kind = Input(
        "enum",
        options=[(k, p.label) for k, p in KINDS.items() if p.addable],
        default="ollama",
        description="What kind of service it connects to",
    )
    connection_name = Input(
        str, id="name", name="Name", description="Its name; empty names it for its kind"
    )
    url = Input(str, name="URL", description=URL)
    key = Input(str, description=KEY + ". Empty uses the kind's usual one")
    connection = Output(str)

    def run(self, kind: str, name: str, url: str, key: str) -> dict:
        made = self.ctx.ops.add_connection(
            kind.strip(), name, url, key.strip() or None, None, self.ctx.cause
        )
        return {"connection": made["id"]}


@node(
    "ai.change_connection",
    label="Change Connection",
    category="AI",
    side_effects="Changes a connection",
)
class ChangeConnection(Node):
    """Change a connection: the fields picked as sockets, and Changes, what to set (name; url,
    empty for its kind's own address; key, its key's variable's name, empty for none; local,
    whether it runs on this machine, null to tell from its address). Its id and kind stay.
    Outputs its id."""

    connection = Input(str, suggest="connections", description=CONNECTION)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            Input(str, id="name", default="", description="The connection's name"),
            Input(str, id="url", default="", description=URL),
            Input(str, id="key", default="", description=KEY),
            Input(bool, id="local", default=False, description=LOCAL),
        ],
        description=FIELDS,
    )
    out = Output(str, id="connection", name="Connection")

    def run(self, connection: str, changes: Any, fields: dict[str, Any]) -> dict:
        done = self.ctx.ops.change_connection(
            connection.strip(), changes_with(changes, fields), self.ctx.cause
        )
        return {"connection": done["id"]}


@node(
    "ai.remove_connection",
    label="Remove Connection",
    category="AI",
    side_effects="Removes a connection",
)
class RemoveConnection(Node):
    """Remove a connection. Its key's variable stays. Outputs its id."""

    connection = Input(str, suggest="connections", description=CONNECTION)
    out = Output(str, id="connection", name="Connection")

    def run(self, connection: str) -> dict:
        gone = self.ctx.ops.remove_connection(connection.strip(), self.ctx.cause)
        return {"connection": gone["id"]}


@node(
    "ai.test_connection",
    label="Test Connection",
    category="AI",
    icon="lucide:plug-zap",
    cache=False,
)
class TestConnection(Node):
    """Whether a connection answers: OK, and Message, how many models it has or what went
    wrong."""

    connection = Input(str, suggest="connections", description=CONNECTION)
    ok = Output(bool, name="OK")
    message = Output(str)

    async def run(self, connection: str) -> dict:
        got = await self.ctx.ops.test_connection(connection.strip())
        return {"ok": got["ok"], "message": got["message"]}


@node("ai.default_models", label="Default Models", category="AI", cache=False)
class DefaultModels(Node):
    """The default model of each kind, which a model field left empty uses (Preferences › AI), the
    run's project's where it sets one: Defaults is an object of chat, embedding, vision and image,
    each a model value such as jig:qwen3-8b-Q4_K_M (JIG's image models a file, as
    jig:diffusion_models/z_image_turbo.safetensors), speech and voice, files in speech_models/,
    and text_encoder and vae, files in their folders; each empty for none. Needs lists the kinds
    the image model needs set beside it: text_encoder and vae for a diffusion model."""

    defaults = Output("json")
    chat = Output("model")
    embedding = Output("model")
    image = Output("model", description="For Load Diffusion Model or Load Checkpoint's File")
    text_encoder = Output(str, description="For Load Text Encoder's File")
    vae = Output(str, name="VAE", description="For Load VAE's File")
    needs = Output("json", description="The kinds the image model needs beside it")

    def run(self) -> dict:
        found = self.ctx.ops.default_models()
        return {
            "defaults": found,
            "chat": found["chat"],
            "embedding": found["embedding"],
            "image": found["image"],
            "text_encoder": found["text_encoder"],
            "vae": found["vae"],
            "needs": self.ctx.ops.image_parts_needed(),
        }


@node(
    "ai.set_default_model",
    label="Set Default Model",
    category="AI",
    side_effects="Changes a default model",
)
class SetDefaultModel(Node):
    """Make a model the default of its kind, which a model field left empty uses: in a project,
    the project's, leaving Preferences' as it is, and empty uses Preferences' again. Outputs the
    defaults, as Default Models gives them."""

    kind = Input(
        "enum",
        options=[(k, DEFAULT_LABELS.get(k, k.title())) for k in DEFAULT_KINDS],
        default="chat",
        description="The kind of model it's the default for",
    )
    model = Input(
        "model",
        description="A model value, a connection's id and the model's name "
        "(jig:qwen3-8b-Q4_K_M), "
        "from List Models; for image, one of JIG's as its folder and file "
        "(jig:diffusion_models/z_image_turbo.safetensors); for speech, a Whisper file in "
        "speech_models/ (whisper-large-v3-turbo.safetensors); for a text encoder or VAE, a "
        "file in its folder; empty clears the default",
    )
    defaults = Output("json")

    def run(self, kind: str, model: str) -> dict:
        return {"defaults": self.ctx.ops.set_default_model(kind, model, self.ctx.cause)}
