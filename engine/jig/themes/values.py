"""What a theme may set and how each value is written (docs/library/themes.md#what-a-theme-sets):
`keys.json` holds every palette role, colour and token with its JIG Default, the table the doc
has (`npm run check` holds the two together, `scripts/themes.mjs`). A value is checked as it's
set, by the Theme Editor and the nodes alike, and one equal to JIG Default's is dropped, so a
theme holds only what differs."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from ..messages import Wrong, reason

_KEYS = json.loads((Path(__file__).parent / "keys.json").read_text(encoding="utf-8"))
# Each role's palette, JIG Default's; the palettes a role may be drawn from.
PALETTES: dict[str, str] = _KEYS["palettes"]
SHADES: tuple[str, ...] = tuple(_KEYS["shades"])
# The colours each kind of control draws with (docs/library/themes.md#controls), each part's
# JIG Default the same on both sides, mostly one of the colours above, followed.
WIDGETS: dict[str, dict[str, str]] = _KEYS["widgets"]
# The kinds without a roundness, whose shape the browser draws (a scroll bar).
UNROUNDED = frozenset(_KEYS["unrounded"])
# Each colour's JIG Default, light and dark, a kind's as `<kind>-<part>`; each token's, a kind's
# roundness too.
COLOURS: dict[str, tuple[str, str]] = {
    **{k: (v[0], v[1]) for k, v in _KEYS["colours"].items()},
    **{f"{kind}-{part}": (v, v) for kind, parts in WIDGETS.items() for part, v in parts.items()},
}
TOKENS: dict[str, Any] = {
    **_KEYS["tokens"],
    **{f"{kind}-roundness": 1 for kind in WIDGETS if kind not in UNROUNDED},
}
# The colours a kind's may follow: those that aren't a kind's.
BASE_COLOURS = frozenset(_KEYS["colours"])
SIDES = ("light", "dark")
SECTIONS = ("palettes", *SIDES, "tokens")

STEPS = frozenset({50, *range(100, 1000, 100), 950})
# Neutral's white and black, which no other palette has.
NEUTRAL_STEPS = STEPS | {0, 1000}
SHADE = re.compile(r"([a-z]+)-(\d+)(?:/(\d{1,3}))?")
FOLLOWS = re.compile(r"@([a-z][a-z0-9-]*)(?:/(\d{1,3}))?")
HEX = re.compile(r"#(?:[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})")
# A font's name: what CSS takes quoted, without what would end the quote or the rule.
FONT = re.compile(r"[^\"'\\;{}<>\n\r]{1,100}")
MAX_FONTS = 8
SHADOW_PARTS = ("x", "y", "blur", "spread")
# The bounds of each token kind's numbers: a base in rem, a factor, a width or a shadow in px.
BASES = {"radius-base": (0, 4), "space-base": (0.25, 4), "font-size-base": (0.5, 2)}
FACTOR = (1, 2)
BORDER = (0, 16)
SHADOW = (-64, 64)
BLUR = (0, 128)
# A kind's roundness: times the radius its components have at JIG Default's.
ROUNDNESS = (0, 4)


def colour(value: Any, key: str = "") -> str:
    """A colour as a theme writes it (docs/library/themes.md#colours): a palette's or a role's
    shade, at an opacity after a slash, or hex, given in capitals. A kind of control's colour
    (`key`) may follow one of the others instead, `@bg-surface`, at an opacity too."""
    text = value.strip() if isinstance(value, str) else None
    if text and HEX.fullmatch(text):
        return text.upper()
    follows = FOLLOWS.fullmatch(text or "")
    if follows is not None:
        if key in BASE_COLOURS or key not in COLOURS:
            raise Wrong("only a kind of control's colour follows another, not {key}'s", key=key)
        if follows[1] not in BASE_COLOURS:
            raise Wrong("{name} isn't a colour a control's can follow", name=repr(follows[1]))
        if follows[2] is not None and int(follows[2]) > 100:
            raise Wrong("an opacity is 0 to 100, not {opacity}", opacity=follows[2])
        return f"@{follows[1]}" + (f"/{int(follows[2])}" if follows[2] is not None else "")
    m = SHADE.fullmatch(text or "")
    if m is None:
        raise Wrong(
            "{value} isn't a colour: a shade (slate-300, primary-600), one at an opacity "
            "(neutral-900/50) or hex (#RRGGBB)",
            value=repr(value),
        )
    name, step, opacity = m[1], int(m[2]), m[3]
    if name not in SHADES and name not in PALETTES:
        raise Wrong("{name} is neither a palette nor a role", name=repr(name))
    if step not in (NEUTRAL_STEPS if name == "neutral" else STEPS):
        raise Wrong("{name} has no step {step}", name=name, step=step)
    if opacity is not None and int(opacity) > 100:
        raise Wrong("an opacity is 0 to 100, not {opacity}", opacity=opacity)
    return f"{name}-{step}" + (f"/{int(opacity)}" if opacity is not None else "")


def _number(key: str, value: Any, low: float, high: float) -> float | int:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        raise Wrong("{key} is a number, not {value}", key=key, value=repr(value))
    if not low <= value <= high:
        raise Wrong(
            "{key} is {low} to {high}, not {value}", key=key, low=low, high=high, value=value
        )
    return int(value) if float(value).is_integer() else value


def token(key: str, value: Any) -> Any:
    """A token's value as a theme writes it (docs/library/themes.md#tokens), by its kind: a
    scale's base or factor, a border's width, a kind of control's roundness, a font family's
    names or a shadow."""
    if key in BASES:
        return _number(key, value, *BASES[key])
    if key.endswith("-factor"):
        return _number(key, value, *FACTOR)
    if key.startswith("border-width-"):
        return _number(key, value, *BORDER)
    if key.endswith("-roundness"):
        return _number(key, value, *ROUNDNESS)
    if key.startswith("font-family-"):
        names = value.split(",") if isinstance(value, str) else value
        if not isinstance(names, list) or not names or len(names) > MAX_FONTS:
            raise Wrong("{key} is a list of 1 to {most} fonts' names", key=key, most=MAX_FONTS)
        out = [n.strip() if isinstance(n, str) else n for n in names]
        bad = next((n for n in out if not isinstance(n, str) or not FONT.fullmatch(n)), None)
        if bad is not None:
            raise Wrong("{name} isn't a font's name", name=repr(bad))
        return out
    if not isinstance(value, dict) or set(value) - set(SHADOW_PARTS):
        raise Wrong("{key} is a shadow: {x, y, blur, spread} in pixels", key=key)
    parts = {
        p: _number(f"{key}'s {p}", value[p], *(BLUR if p == "blur" else SHADOW))
        for p in SHADOW_PARTS
        if p in value
    }
    return {p: v for p, v in parts.items() if v}


def section(name: str, values: Any) -> dict[str, Any]:
    """One of a theme's sections, `palettes`, `light`, `dark` or `tokens`, checked, without the
    values JIG Default has. A key JIG doesn't know, or a value it can't read, is refused,
    naming it."""
    if not isinstance(values, dict):
        raise Wrong("a theme's {section} is an object", section=name)
    known: dict[str, Any] = (
        PALETTES if name == "palettes" else TOKENS if name == "tokens" else COLOURS
    )
    out: dict[str, Any] = {}
    for key, value in values.items():
        if key not in known:
            raise Wrong("a theme's {section} has no {key}", section=name, key=repr(key))
        if value is None:
            continue
        if name == "palettes":
            if value not in SHADES:
                raise Wrong("{value} isn't one of the palettes", value=repr(value))
            got: Any = value
        elif name == "tokens":
            got = token(key, value)
        else:
            got = colour(value, key)
        if got != default(name, key):
            out[key] = got
    return out


def imported(name: str, values: Any) -> dict[str, Any]:
    """A section as a package brings it: what JIG knows checked as `section` checks it, a key
    it doesn't know, a later JIG's, kept as it came (H73)."""
    if not isinstance(values, dict):
        raise Wrong("a theme's {section} is an object", section=name)
    known: dict[str, Any] = (
        PALETTES if name == "palettes" else TOKENS if name == "tokens" else COLOURS
    )
    out = {k: v for k, v in values.items() if k not in known}
    for k, v in values.items():
        if k in known:
            try:
                out.update(section(name, {k: v}))
            except Wrong as e:
                raise Wrong("{section}'s {key}: {why}", section=name, key=k, why=reason(e)) from e
    return out


def default(name: str, key: str) -> Any:
    """JIG Default's value of a key in a section."""
    if name == "palettes":
        return PALETTES[key]
    if name == "tokens":
        return TOKENS[key]
    return COLOURS[key][SIDES.index(name)]


def merged(was: dict[str, Any], changes: Any, name: str) -> dict[str, Any]:
    """A section with `changes` set over it: each key given is checked and set, null puts it
    back to JIG Default's, and what's there already, a later JIG's unknown keys too, is
    kept. Null for the whole section puts every key back."""
    if changes is None:
        return {}
    if not isinstance(changes, dict):
        raise Wrong("a theme's {section} is an object", section=name)
    given = section(name, changes)
    return {
        **{k: v for k, v in was.items() if k not in changes},
        **given,
    }
