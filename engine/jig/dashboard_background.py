"""A dashboard's background (docs/editors/dashboard/dashboards.md#background): a picture in its
folder, its dim and blur, and a stack of effects over it
(docs/editors/window/backgrounds.md#effect-settings), each layer's unset settings Preferences' for
dashboards."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    field_serializer,
    field_validator,
    model_serializer,
    model_validator,
)

from .document import THEME_COLOUR

# What a background effect can be: the same ones as Preferences › Themes.
EFFECTS = ("grid", "dots", "gradient", "rain", "particles", "code", "snow", "grain", "scanlines")
EffectName = Literal[
    "grid", "dots", "gradient", "rain", "particles", "code", "snow", "grain", "scanlines"
]
# The most layers a background's stack holds, as each is drawn and moves wherever it's shown.
MAX_LAYERS = 8


class EffectSettings(BaseModel):
    """One effect's settings (docs/editors/window/backgrounds.md#effect-settings); what's unset is
    Preferences'. A colour goes into a style, so only a theme colour's name or a hex colour."""

    model_config = ConfigDict(extra="forbid")

    colour: str | None = Field(default=None, pattern=THEME_COLOUR)
    opacity: int | None = Field(default=None, ge=0, le=100)
    size: Literal["sm", "md", "lg"] | None = None
    direction: Literal["0", "45", "90", "135", "180", "225", "270", "315"] | None = None
    speed: Literal["slow", "normal", "fast"] | None = None
    amount: Literal["sparse", "normal", "dense"] | None = None
    splatter: bool | None = None
    pulses: Literal["off", "few", "many"] | None = None
    twinkle: Literal["off", "some", "lots"] | None = None
    pointer: Literal["none", "attract", "repel"] | None = None
    lines: bool | None = None
    strength: int | None = Field(default=None, ge=0, le=100)
    varied: bool | None = None
    characters: list[Literal["digits", "letters", "symbols", "icons", "text"]] | None = Field(
        default=None, min_length=1, max_length=5
    )
    text: str | None = Field(default=None, max_length=200)
    wind: Literal["none", "left", "right"] | None = None
    moving: bool | None = None


class EffectLayer(EffectSettings):
    """A layer of a background's stack: an effect and what it sets; its id tells it from another
    of the same effect and finds the layer of Preferences' it follows."""

    id: str = Field(pattern=r"^[\w-]{1,40}$")
    effect: EffectName


def _old_stack(data: dict[str, Any]) -> list[dict[str, Any]] | None:
    """The stack a background saved before stacks had: its one `effect`, with that effect's
    settings from `effects`, its id the effect's name; `none` none, and no effect Preferences'.
    `effects` is kept only with no effect, its settings then given to Preferences' layers."""
    effect = data.pop("effect", None)
    effects = data.get("effects") or {}
    if effect == "none" or effect in EFFECTS:
        data.pop("effects", None)
    if effect == "none":
        return []
    if effect not in EFFECTS:
        return None
    settings = effects.get(effect) if isinstance(effects, dict) else None
    return [{**(settings if isinstance(settings, dict) else {}), "id": effect, "effect": effect}]


def _old_effects(v: Any) -> dict[str, EffectSettings] | None:
    """The sound settings of each effect named, or None when there are none."""
    if not isinstance(v, dict):
        return None
    out: dict[str, EffectSettings] = {}
    for name, settings in v.items():
        if name not in EFFECTS or not isinstance(settings, dict):
            continue
        try:
            got = EffectSettings.model_validate(settings)
        except ValueError:
            continue
        if got.model_dump(exclude_none=True):
            out[name] = got
    return out or None


class Background(BaseModel):
    """What's behind the widgets (docs/editors/dashboard/dashboards.md#background)."""

    # A file name in the dashboard's folder.
    picture: str | None = None
    # How much the picture fades into the editor's colour, and blurs (pixels), so widgets stay
    # readable; half by default.
    dim: int = Field(default=50, ge=0, le=100)
    blur: int = Field(default=0, ge=0, le=40)
    # The effects over the picture, bottom to top; None follows Preferences' for dashboards.
    layers: list[EffectLayer] | None = Field(default=None, max_length=MAX_LAYERS)
    # What one saved before stacks set of each effect's settings, choosing no effect of its own:
    # the editor gives them to Preferences' layers until the dashboard sets `layers`.
    effects: dict[EffectName, EffectSettings] | None = None

    @model_validator(mode="before")
    @classmethod
    def _stacked(cls, data: Any) -> Any:
        if isinstance(data, dict) and ("effect" in data or "effects" in data):
            data = dict(data)
            old = _old_stack(data)
            data.setdefault("layers", old)
            if "effects" in data:
                data["effects"] = _old_effects(data["effects"])
        if isinstance(data, dict) and data.get("layers") is not None and data.get("effects"):
            data = {**data, "effects": None}
        return data

    @field_validator("picture")
    @classmethod
    def _picture(cls, v: str | None) -> str | None:
        if v and (v != Path(v).name or v.startswith(".")):
            raise ValueError(f"invalid picture {v!r}")
        return v or None

    @field_validator("layers")
    @classmethod
    def _ids(cls, v: list[EffectLayer] | None) -> list[EffectLayer] | None:
        if v and len({layer.id for layer in v}) < len(v):
            raise ValueError("each layer's id is its own")
        return v

    @model_serializer(mode="wrap")
    def _dumped(self, dump: SerializerFunctionWrapHandler) -> dict[str, Any]:
        # Old settings only while kept, so a file written since never names them.
        out = dump(self)
        if self.effects is None:
            out.pop("effects", None)
        else:
            out["effects"] = {k: s.model_dump(exclude_none=True) for k, s in self.effects.items()}
        return out

    @field_serializer("layers")
    def _layers(self, v: list[EffectLayer] | None) -> list[dict[str, Any]] | None:
        # Only what's set, so the dashboard's file says what it changes.
        return None if v is None else [layer.model_dump(exclude_none=True) for layer in v]
