"""JIG's own models' settings and notes (docs/ai/models/model-settings.md,
docs/ai/models/model-store.md#notes), through the same operations as their cards in Preferences › AI
› Models."""

from ...node import Input, Node, Output, node
from ...operations.errors import Invalid


@node("ai.model_settings", label="Model Settings", category="AI", cache=False)
class ModelSettings(Node):
    """One of JIG's chat models' settings, what llama.cpp loads it with
    (docs/ai/models/model-settings.md), as an object by setting id: each one's value, or its
    default when it hasn't been changed (null for Auto). Those that don't apply to the model or
    this machine are left out; an embedding model has none."""

    model = Input("model", description="The model: one of JIG's (jig:<name>)")
    settings = Output("json")
    changed = Output("json", description="Only the settings changed from their defaults")

    async def run(self, model: str) -> dict:
        got = await self.ctx.ops.model_settings(_jig(model))
        every = got["settings"]
        return {
            "settings": {
                s["id"]: s["default"] if s["value"] is None else s["value"] for s in every
            },
            "changed": {s["id"]: s["value"] for s in every if s["value"] is not None},
        }


@node(
    "ai.set_model_settings",
    label="Set Model Settings",
    category="AI",
    side_effects="Changes a model's settings",
)
class SetModelSettings(Node):
    """Change one of JIG's chat models' settings, as its details in Preferences › AI › Models do.
    A loaded model restarts with them once the calls in flight on it are done. Outputs its
    settings changed from the defaults."""

    model = Input("model", description="The model: one of JIG's (jig:<name>)")
    settings = Input(
        "json",
        description=(
            "The settings to change, by id, as Model Settings outputs them: "
            '{"gpu_layers": 20, "cache_type": "q8_0"}. Null puts one back to its default'
        ),
    )
    changed = Output("json", description="Its settings changed from the defaults")

    async def run(self, model: str, settings: dict | None) -> dict:
        if not isinstance(settings, dict):
            raise Invalid("Settings is an object of the settings to change, by id")
        got = await self.ctx.ops.set_model_settings(_jig(model), settings, self.ctx.cause)
        return {"changed": got["settings"]}


@node(
    "ai.set_model_notes",
    label="Set Model Notes",
    category="AI",
    side_effects="Changes the notes on a model",
    search=("note",),
)
class SetModelNotes(Node):
    """Write your notes on one of JIG's models or image model files, kept with its record of
    where it came from (docs/ai/models/model-store.md#notes) and shown on its card in Preferences ›
    AI › Models; empty takes them out. They replace those it had. Model Info and Image Model Info
    read them. Outputs the notes kept."""

    model = Input(
        str,
        description=(
            "The model: one of JIG's (jig:<name>), or an image model file by its folder and "
            "file (loras/style.safetensors)"
        ),
    )
    notes = Input(
        str, multiline=True, description="Your notes, replacing those it had; empty takes them out"
    )
    kept = Output(str, description="The notes kept, trimmed")

    async def run(self, model: str, notes: str) -> dict:
        got = self.ctx.ops.set_model_notes(_jig(model), notes or "", self.ctx.cause)
        return {"kept": got["notes"]}


def _jig(model: str) -> str:
    if ":" in model and not model.startswith("jig:"):
        raise Invalid(
            "{model} isn't one of JIG's models: only theirs have settings here", model=model
        )
    return model
