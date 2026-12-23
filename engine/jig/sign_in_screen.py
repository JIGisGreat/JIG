"""The sign-in screen's background
(docs/architecture/sign-in/signing-in.md#what-shows-before-signing-in): Preferences › Themes ›
Background › Sign-in Screen, kept in the layout's `appearance` as `sign_in` (its own picture, dim,
blur and effects) and `sign_in_same` (All Editors' instead).

It shows before anyone signs in, so it's served without a session, and only it: the settings
read from the layout, each kept only when it's one a background has, and the one picture they
name, from the window's backgrounds. Nothing else of the layout, nor any other picture, is
reachable this way. Read-only: it's changed only by saving the layout, signed in."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from . import storage

# A background's ranges and defaults, as the editor has them (`appearance.svelte.ts`).
MAX_DIM, MAX_BLUR, DIM = 100, 40, 50
MAX_LAYERS = 8
EFFECTS = {"grid", "dots", "gradient", "rain", "particles", "code", "snow", "grain", "scanlines"}
# A layer's settings by the type each takes (`effect-layers.ts`); a word is a choice's value
# or a colour (`primary`, `accent`, `#rrggbb`).
NUMBERS = {"opacity", "strength"}
SWITCHES = {"splatter", "lines", "varied", "moving"}
WORDS = {"colour", "size", "direction", "speed", "amount", "pulses", "twinkle", "pointer", "wind"}
WORD = re.compile(r"^#?\w{1,16}$")
MAX_TEXT = 200

NONE: dict[str, Any] = {"picture": None, "dim": DIM, "blur": 0, "layers": []}


def _within(value: Any, most: int, default: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return default
    return round(min(most, max(0, value)))


def _layer(saved: Any) -> dict[str, Any] | None:
    """One effect layer, keeping only the settings an effect has."""
    if not isinstance(saved, dict) or saved.get("effect") not in EFFECTS:
        return None
    out: dict[str, Any] = {"id": str(saved.get("id", ""))[:64], "effect": saved["effect"]}
    for key, value in saved.items():
        if key in NUMBERS and not isinstance(value, bool) and isinstance(value, int | float):
            out[key] = _within(value, 100, 0)
        elif (key in SWITCHES and isinstance(value, bool)) or (
            key in WORDS and isinstance(value, str) and WORD.match(value)
        ):
            out[key] = value
        elif key == "characters" and isinstance(value, list):
            out[key] = [c for c in value if isinstance(c, str) and WORD.match(c)][:8]
        elif key == "text" and isinstance(value, str):
            out[key] = value[:MAX_TEXT]
    return out


def chosen(layout: Path, backgrounds: Path) -> dict[str, Any]:
    """What the sign-in screen shows: `picture` (its name in `backgrounds`, or None, also for
    one that's gone), `dim`, `blur` and `layers`, the effects bottom to top. Empty, as the
    screen has always looked, until something is picked."""
    appearance = storage.read_json(layout).get("appearance")
    if not isinstance(appearance, dict):
        return dict(NONE)
    level = appearance.get("background" if appearance.get("sign_in_same") is True else "sign_in")
    if not isinstance(level, dict):
        return dict(NONE)
    picture = level.get("picture")
    found = storage.picture_in(backgrounds, picture) if isinstance(picture, str) else None
    saved = level.get("layers")
    layers = saved if isinstance(saved, list) else []
    kept = [layer for layer in map(_layer, layers) if layer is not None]
    return {
        "picture": found.name if found else None,
        "dim": _within(level.get("dim"), MAX_DIM, DIM),
        "blur": _within(level.get("blur"), MAX_BLUR, 0),
        "layers": kept[:MAX_LAYERS],
    }


def picture(layout: Path, backgrounds: Path) -> Path | None:
    """The sign-in screen's picture file, the only one served without a session; None when it
    has none."""
    name = chosen(layout, backgrounds)["picture"]
    return storage.picture_in(backgrounds, name) if name else None
