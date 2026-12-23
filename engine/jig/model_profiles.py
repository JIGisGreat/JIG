"""Model profiles (docs/ai/models/nodes.md#model-profiles): options kept per model and use, saved in
`settings.json` under `model_profiles`, beside the connections and the default models they're
about. A profile has a name, a description, the models it's for (model values; none is every
model) and options by the Chat and Agent nodes' option ids, each set to a value. Its id is made
once from its first name and kept through renames, so what names it (a node's Profile, an
agent's) follows it. The options are checked against the nodes' own list by the operations
(`operations/model_profiles.py`); here only their shape."""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from .messages import Said
from .providers.ollama_answers import same_model
from .storage import read_json, write_json

KEY = "model_profiles"
FIELDS = ("name", "description", "models", "options")


class InvalidProfile(Said, ValueError):
    pass


@dataclass(frozen=True)
class ModelProfile:
    id: str
    name: str
    description: str = ""
    # Model values (`ollama:qwen3:8b`, or a bare name for whichever connection has it); none is
    # every model.
    models: tuple[str, ...] = ()
    # Option ids to values, as Chat's and Agent's Options take them.
    options: dict[str, Any] = field(default_factory=dict)

    def stored(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "models": list(self.models),
            "options": dict(self.options),
        }

    def applies(self, model: str, connections: Collection[str]) -> bool:
        """Whether it's for a model value: one of its models names the same model, on the same
        connection where both name one (`connections`, the connections' ids). With none, it's
        for every model."""
        if not self.models:
            return True
        conn, name = _split(model, connections)
        for m in self.models:
            c, n = _split(m, connections)
            if same_model(n, name) and (not c or not conn or c == conn):
                return True
        return False


def _split(value: str, connections: Collection[str]) -> tuple[str, str]:
    """A model value's connection and name: `ollama:qwen3:8b` is ollama's qwen3:8b, and a value
    whose part before the first colon isn't a connection's id (`qwen3:8b`) is a bare name, as
    the model value has it (docs/ai/models/connections.md#the-model-value)."""
    head, colon, rest = value.strip().partition(":")
    if colon and rest and head in connections:
        return head, rest
    return "", value.strip()


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "profile"


def _valid(p: ModelProfile) -> ModelProfile:
    if not isinstance(p.name, str) or not p.name.strip():
        raise InvalidProfile("give the profile a name")
    if not isinstance(p.description, str):
        raise InvalidProfile("{field} is text", field="description")
    models = p.models
    if not isinstance(models, list | tuple) or not all(isinstance(m, str) for m in models):
        raise InvalidProfile("{field} is a list of model values", field="models")
    if not isinstance(p.options, Mapping) or not all(isinstance(k, str) for k in p.options):
        raise InvalidProfile("{field} is an object of option ids and values", field="options")
    kept = tuple(dict.fromkeys(m.strip() for m in models if m.strip()))
    return replace(
        p,
        name=p.name.strip(),
        description=p.description.strip(),
        models=kept,
        options=dict(p.options),
    )


class Profiles:
    def __init__(self, file: Path):
        self.file = file
        self.items: list[ModelProfile] = []
        self.load()

    def load(self) -> None:
        self.items = []
        stored = read_json(self.file).get(KEY)
        for p in stored if isinstance(stored, list) else []:
            try:
                self.items.append(_valid(ModelProfile(**p)))
            except (TypeError, InvalidProfile):
                continue  # one written by a later JIG, or by hand: left out, not fatal

    def _save(self) -> None:
        data = read_json(self.file)
        data[KEY] = [p.stored() for p in self.items]
        write_json(self.file, data)

    def reset(self) -> None:
        """None at all, as on a first start."""
        data = read_json(self.file)
        data.pop(KEY, None)
        write_json(self.file, data)
        self.load()

    def find(self, id: str) -> ModelProfile | None:
        return next((p for p in self.items if p.id == id), None)

    def free_id(self, name: str) -> str:
        taken = {p.id for p in self.items}
        base = slug(name)
        id, n = base, 2
        while id in taken:
            id, n = f"{base}-{n}", n + 1
        return id

    def add(self, made: ModelProfile, keep_id: bool = False) -> ModelProfile:
        """A new profile, its id made from its name, or `made`'s own when `keep_id` and it's
        free (undoing a delete)."""
        free = keep_id and made.id and self.find(made.id) is None
        made = _valid(replace(made, id=made.id if free else self.free_id(made.name)))
        self.items.append(made)
        self._save()
        return made

    def change(self, id: str, changes: Mapping[str, Any]) -> ModelProfile:
        """Set fields of a profile (`FIELDS`). Its id stays."""
        wrong = sorted(set(changes) - set(FIELDS))
        if wrong:
            raise InvalidProfile(
                "a model profile has no field {wrong}: it has {fields}",
                wrong=repr(wrong[0]),
                fields=", ".join(FIELDS),
            )
        was = self.find(id)
        if was is None:
            raise LookupError(id)
        fields = {k: ("" if v is None and k != "options" else v) for k, v in changes.items()}
        if "models" in fields and fields["models"] == "":
            fields["models"] = ()
        if fields.get("options") is None and "options" in fields:
            fields["options"] = {}
        now = _valid(replace(was, **fields))
        self.items = [now if p.id == id else p for p in self.items]
        self._save()
        return now

    def remove(self, id: str) -> ModelProfile:
        gone = self.find(id)
        if gone is None:
            raise LookupError(id)
        self.items = [p for p in self.items if p.id != id]
        self._save()
        return gone
