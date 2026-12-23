"""Model profiles (docs/ai/models/nodes.md#model-profiles), through the same operations as
Preferences › AI › Model Profiles, and the Profile menus' suggestions."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions
from ..common import FIELDS, changes_with

PROFILE = "A model profile's id, from List Model Profiles"
MODELS = (
    "The models it's for, a list of model values (ollama:qwen3:8b, or a bare name); an empty "
    "list is every model"
)
OPTIONS = (
    "Its options, an object of option ids and values, as Chat's Options name them: "
    '{"temperature": 0.6, "top_p": 0.95, "top_k": 20}. List Model Profiles gives the ids it takes'
)


@suggestions("model_profiles", by=True)
async def model_profile_ids(
    settings: Settings, ops: Any, model: str | None = None
) -> list[dict[str, Any]]:
    """The profiles for the model (its value, empty for the default chat model), or every one
    while that isn't known (None: Model is linked)."""
    return [
        {
            "value": p["id"],
            "label": p["name"],
            **({"detail": p["description"]} if p["description"] else {}),
        }
        for p in ops.list_model_profiles(model)
        if p.get("applies", True)
    ]


@node("ai.list_model_profiles", label="List Model Profiles", category="AI", cache=False)
class ListModelProfiles(Node):
    """The model profiles, by name: each one's id, name, description, the models it's for (model
    values; an empty list is every model) and its options by id, which a Chat or Agent node's
    Profile lays under its own. Given a Model, only those for it. Options lists the ids a profile
    can set, with each one's type and default."""

    model = Input(
        "model",
        subtype="chat",
        description="Only the profiles for this model; empty lists them all",
    )
    profiles = Output("json")
    ids = Output("json")
    options = Output("json", description="The option ids a profile can set, with their types")

    def run(self, model: str) -> dict:
        ops = self.ctx.ops
        found = ops.list_model_profiles(model.strip() or None)
        if model.strip():
            found = [p for p in found if p.pop("applies")]
        options = [
            {k: f[k] for k in ("id", "name", "type", "default", "options") if k in f}
            for f in ops.model_profile_options()
        ]
        return {"profiles": found, "ids": [p["id"] for p in found], "options": options}


@node(
    "ai.create_model_profile",
    label="Create Model Profile",
    category="AI",
    side_effects="Makes a model profile",
)
class CreateModelProfile(Node):
    """A new model profile, as Preferences › AI › Model Profiles makes one: options kept for a
    model and a use (thinking, coding, writing), which a Chat or Agent node, or an agent, picks
    as its Profile. An option set on the node wins over the profile's. Outputs its id."""

    profile_name = Input(str, id="name", name="Name", description="Its name")
    description = Input(str, default="", description="What it's for; empty for nothing")
    models = Input("json", default=[], description=MODELS)
    options = Input("json", default={}, description=OPTIONS)
    out = Output(str, id="profile", name="Profile")

    def run(self, name: str, description: str, models: Any, options: Any) -> dict:
        made = self.ctx.ops.create_model_profile(
            name, description, _models(models), options or {}, self.ctx.cause
        )
        return {"profile": made["id"]}


@node(
    "ai.update_model_profile",
    label="Update Model Profile",
    category="AI",
    side_effects="Changes a model profile",
)
class UpdateModelProfile(Node):
    """Change a model profile: Changes is an object of the fields to set (name, description,
    models, a list of model values, and options, an object of option ids and values, which
    replaces those it had), or pick them as sockets with Add Field. Outputs its id."""

    profile = Input(str, suggest="model_profiles", description=PROFILE)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            Input(str, id="name", default="", description="Its name"),
            Input(str, id="description", default="", description="What it's for"),
            Input("json", id="models", default=[], description=MODELS),
            Input("json", id="options", default={}, description=OPTIONS),
        ],
        description=FIELDS,
    )
    out = Output(str, id="profile", name="Profile")

    def run(self, profile: str, changes: Any, fields: dict[str, Any]) -> dict:
        given = changes_with(changes, fields)
        if "models" in given:
            given["models"] = _models(given["models"])
        done = self.ctx.ops.update_model_profile(profile.strip(), given, self.ctx.cause)
        return {"profile": done["id"]}


@node(
    "ai.delete_model_profile",
    label="Delete Model Profile",
    category="AI",
    side_effects="Deletes a model profile",
)
class DeleteModelProfile(Node):
    """Delete a model profile. A node or an agent that names it runs without it, with the
    model's own settings and its own options, and says so. Outputs its id."""

    profile = Input(str, suggest="model_profiles", description=PROFILE)
    out = Output(str, id="profile", name="Profile")

    def run(self, profile: str) -> dict:
        gone = self.ctx.ops.delete_model_profile(profile.strip(), self.ctx.cause)
        return {"profile": gone["id"]}


def _models(value: Any) -> list[str]:
    """Models as a list of model values: one value as text is a list of it."""
    if isinstance(value, str):
        return [value] if value.strip() else []
    return [str(m) for m in value or []]
