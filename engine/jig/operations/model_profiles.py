"""Model profiles (docs/ai/models/nodes.md#model-profiles): listed (those for a model marked), made,
changed and deleted, as Preferences › AI › Model Profiles and the profile nodes do; and a
profile's options for a model as the Chat and Agent nodes send them, under their own."""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Any

from ..messages import Message
from ..model_profiles import FIELDS, InvalidProfile, ModelProfile, Profiles
from ..types import coerce
from .base import Cause, Invalid, NotFound, OperationsBase

if TYPE_CHECKING:
    from ..node import Items


@functools.cache
def _options() -> Items:
    """The Chat and Agent nodes' Options, the one list of what a profile can set. Imported here,
    not at the top, because the node pack imports the operations."""
    from ..nodes.ai.options import options_list

    return options_list()


class ModelProfileOps(OperationsBase):
    # ── Model profiles (docs/ai/models/nodes.md#model-profiles) ────────────────────

    @functools.cached_property
    def model_profiles(self) -> Profiles:
        """The profiles, saved in `settings.json` beside the connections and default models."""
        return Profiles(self.paths.settings)

    def model_profile_options(self) -> list[dict[str, Any]]:
        """What a profile can set: the Chat and Agent nodes' options as `/api/nodes` describes
        them, for Preferences' + to offer."""
        return self._node_types().fields_descriptor(_options())

    def _profile(self, id: str) -> ModelProfile:
        found = self.model_profiles.find(str(id or "").strip())
        if found is None:
            raise NotFound("There's no model profile {id}", id=repr(id))
        return found

    def _for_model(self, model: str) -> str:
        """A model value as a profile is matched with it: an empty one is the default chat
        model's."""
        return model.strip() or self.used_models().get("chat", "")

    def _profile_described(self, p: ModelProfile, model: str | None) -> dict[str, Any]:
        out = p.stored()
        if model is not None:
            ids = [c.id for c in self.connections.items]
            out["applies"] = p.applies(self._for_model(model), ids)
        return out

    def list_model_profiles(self, model: str | None = None) -> list[dict[str, Any]]:
        """Every profile, by name: its id, name, description, models and options. Given a model
        value (empty for the default chat model), each says whether it's for that model
        (`applies`)."""
        found = sorted(self.model_profiles.items, key=lambda p: p.name.casefold())
        return [self._profile_described(p, model) for p in found]

    def _checked_options(self, options: Any) -> dict[str, Any]:
        """Options as a profile keeps them: each one of the nodes' options by its id, its value
        made its type and held to its limits and choices."""
        if options is None:
            return {}
        if not isinstance(options, dict):
            raise Invalid("Options is an object of option ids and values")
        fields = {f["id"]: f for f in self.model_profile_options()}
        out: dict[str, Any] = {}
        for key, value in options.items():
            f = fields.get(key)
            if f is None:
                raise Invalid(
                    "{option} isn't an option a profile can set: they're {options}",
                    option=repr(key),
                    options=", ".join(fields),
                )
            value = coerce(value, f["type"])
            if f["type"] == "enum":
                values = [o["value"] for o in f.get("options") or []]
                if str(value) not in values:
                    raise Invalid(
                        "{option} is one of {values}", option=key, values=", ".join(values)
                    )
                value = str(value)
            elif f["type"] in ("float", "int"):
                if isinstance(value, bool) or not isinstance(value, int | float):
                    raise Invalid("{option} is a number", option=key)
                if f.get("min") is not None:
                    value = max(f["min"], value)
                if f.get("max") is not None:
                    value = min(f["max"], value)
            elif not isinstance(value, str):
                raise Invalid("{option} is text", option=key)
            out[key] = value
        return out

    def create_model_profile(
        self,
        name: str,
        description: str = "",
        models: list[str] | None = None,
        options: dict[str, Any] | None = None,
        cause: Cause | None = None,
        id: str = "",
    ) -> dict[str, Any]:
        """A new profile; `id` keeps one that's free (undoing a delete), else it's made from
        the name."""
        checked = self._checked_options(options)
        try:
            made = self.model_profiles.add(
                ModelProfile(id, name, description, tuple(models or ()), checked), keep_id=True
            )
        except InvalidProfile as e:
            raise Invalid(str(e)) from e
        self._done(f"Made the model profile “{made.name}”", cause, model_profile=made.id)
        self._changed("model_profiles", id=made.id)
        return made.stored()

    def update_model_profile(
        self, id: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Set its name, description, models or options (`options` replaces them all). Its id
        stays."""
        p = self._profile(id)
        if not isinstance(changes, dict):
            raise Invalid("Changes is an object of the fields to set")
        wrong = sorted(set(changes) - set(FIELDS))
        if wrong:
            raise Invalid(
                "a model profile has no field {wrong}: it has {fields}",
                wrong=repr(wrong[0]),
                fields=", ".join(FIELDS),
            )
        changes = dict(changes)
        if "options" in changes:
            changes["options"] = self._checked_options(changes["options"])
        try:
            now = self.model_profiles.change(p.id, changes)
        except InvalidProfile as e:
            raise Invalid(str(e)) from e
        self._done(f"Changed the model profile “{now.name}”", cause, model_profile=now.id)
        self._changed("model_profiles", id=now.id)
        return now.stored()

    def delete_model_profile(self, id: str, cause: Cause | None = None) -> dict[str, Any]:
        """Delete it. What names it (a node's Profile, an agent's) is left as it is, and runs
        without it, saying so."""
        gone = self.model_profiles.remove(self._profile(id).id)
        self._done(f"Deleted the model profile “{gone.name}”", cause, model_profile=gone.id)
        self._changed("model_profiles", id=gone.id)
        return gone.stored()

    def profile_options(self, id: str, model: str) -> tuple[dict[str, Any], Message | None]:
        """A profile's options for the model value a node runs with, by option id, and why it
        isn't used, if it isn't: none named, it's gone, or it isn't for that model. A node's own
        options are laid over them."""
        id = str(id or "").strip()
        if not id:
            return {}, None
        p = self.model_profiles.find(id)
        if p is None:
            return {}, Message(
                "The model profile {id} is gone, so the model's own settings are used",
                id=repr(id),
            )
        if not p.applies(model, [c.id for c in self.connections.items]):
            return (
                {},
                Message(
                    "The model profile “{name}” isn't for {model}, so the model's own settings "
                    "are used",
                    name=p.name,
                    model=model,
                ),
            )
        return dict(p.options), None

    def model_profile_held(self, id: str) -> dict[str, Any] | None:
        """What a profile holds now, for a cached result's key: a reply made with it can't stand
        in once it's changed."""
        p = self.model_profiles.find(str(id or "").strip())
        return p.stored() if p else None
