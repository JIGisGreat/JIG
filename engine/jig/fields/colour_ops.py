"""JIG's colour nodes and Mix as MaterialX's standard nodes (docs/nodes/math.md#mix-and-colours):
Blender's formulas, each written once as a description, which a field, a material and a constant
share (a constant is the description worked out once, `once.py`). A colour is linear with alpha,
MaterialX's `color4`; its red, green and blue are worked on as a `color3`, its alpha kept from
the first, as Blender's are."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .scalar_ops import f, when
from .value import made

C = Any  # a colour of three, a field or a constant
ONE = [1.0, 1.0, 1.0]


def c3(op: str, **inputs: Any) -> Any:
    return made("ND_" + op + "_color3", **inputs)


def c3f(op: str, a: C, b: Any) -> Any:
    """An operation of a colour and a number, each channel by it."""
    return made("ND_" + op + "_color3FA", in1=a, in2=b)


def rgb(c: Any) -> C:
    """A colour's red, green and blue."""
    return list(c[:3]) if isinstance(c, list) else made("ND_convert_color4_color3", in_=c)


def alpha(c: Any) -> Any:
    return float(c[3]) if isinstance(c, list) else made("ND_extract_color4", in_=c, index=3)


def rgba(c: C, a: Any) -> Any:
    return made("ND_combine2_color4CF", in1=c, in2=a)


def channels(c: C) -> list[Any]:
    return [made("ND_separate3_color3", out, in_=c) for out in ("outr", "outg", "outb")]


def joined(r: Any, g: Any, b: Any) -> C:
    return c3("combine3", in1=r, in2=g, in3=b)


def mixed(a: C, b: C, fac: Any) -> C:
    """A and B mixed by Factor: A at 0, B at 1."""
    return c3("mix", fg=b, bg=a, mix=fac)


def inverse(c: C) -> C:
    return c3("subtract", in1=ONE, in2=c)


def each(a: C, b: C, fac: Any, op: Callable[[Any, Any, Any, Any], Any]) -> C:
    """A blend worked channel by channel, where it chooses for each."""
    facm = f("subtract", in1=1.0, in2=fac)
    return joined(*(op(x, y, fac, facm) for x, y in zip(channels(a), channels(b), strict=True)))


def hsv(c: C) -> list[Any]:
    return channels(c3("rgbtohsv", in_=c))


def from_hsv(h: Any, s: Any, v: Any) -> C:
    return c3("hsvtorgb", in_=joined(h, s, v))


def _overlay(a: Any, b: Any, fac: Any, facm: Any) -> Any:
    low = f(
        "multiply",
        in1=a,
        in2=f("add", in1=facm, in2=f("multiply", in1=fac, in2=f("multiply", in1=2.0, in2=b))),
    )
    over = f("multiply", in1=f("multiply", in1=2.0, in2=fac), in2=f("subtract", in1=1.0, in2=b))
    high = f(
        "subtract",
        in1=1.0,
        in2=f("multiply", in1=f("add", in1=facm, in2=over), in2=f("subtract", in1=1.0, in2=a)),
    )
    return when("ifgreater", 0.5, a, low, high)


def _divide(a: Any, b: Any, fac: Any, facm: Any) -> Any:
    divided = f(
        "add",
        in1=f("multiply", in1=facm, in2=a),
        in2=f("multiply", in1=fac, in2=f("divide", in1=a, in2=b)),
    )
    return when("ifequal", b, 0.0, a, divided)


def _dodge(a: Any, b: Any, fac: Any, facm: Any) -> Any:
    tmp = f("subtract", in1=1.0, in2=f("multiply", in1=fac, in2=b))
    lit = when("ifgreater", tmp, 0.0, f("min", in1=f("divide", in1=a, in2=tmp), in2=1.0), 1.0)
    return when("ifequal", a, 0.0, a, lit)


def _burn(a: Any, b: Any, fac: Any, facm: Any) -> Any:
    tmp = f("add", in1=facm, in2=f("multiply", in1=fac, in2=b))
    burnt = f("subtract", in1=1.0, in2=f("divide", in1=f("subtract", in1=1.0, in2=a), in2=tmp))
    return when("ifgreater", tmp, 0.0, f("clamp", in_=burnt, low=0.0, high=1.0), 0.0)


def _screen(a: C, b: C, fac: Any) -> C:
    facm = f("subtract", in1=1.0, in2=fac)
    kept = c3f("add", c3f("multiply", inverse(b), fac), facm)
    return inverse(c3("multiply", in1=kept, in2=inverse(a)))


def _soft_light(a: C, b: C, fac: Any) -> C:
    facm = f("subtract", in1=1.0, in2=fac)
    screen = inverse(c3("multiply", in1=inverse(b), in2=inverse(a)))
    lit = c3("multiply", in1=c3("multiply", in1=inverse(a), in2=b), in2=a)
    lit = c3("add", in1=lit, in2=c3("multiply", in1=a, in2=screen))
    return c3("add", in1=c3f("multiply", a, facm), in2=c3f("multiply", lit, fac))


def _linear_light(a: C, b: C, fac: Any) -> C:
    twice = c3f("subtract", c3f("multiply", b, 2.0), 1.0)
    return c3("add", in1=a, in2=c3f("multiply", twice, fac))


def _hue_like(a: C, b: C, fac: Any, keep_saturation: bool) -> C:
    """Hue (and with Colour, saturation) from B where B has any, as Blender's."""
    h2, s2, _ = hsv(b)
    _, s1, v1 = hsv(a)
    made_ = from_hsv(h2, s1 if keep_saturation else s2, v1)
    return made("ND_ifequal_color3", value1=s2, value2=0.0, in1=a, in2=mixed(a, made_, fac))


def _saturation(a: C, b: C, fac: Any) -> C:
    facm = f("subtract", in1=1.0, in2=fac)
    h1, s1, v1 = hsv(a)
    s = f("add", in1=f("multiply", in1=facm, in2=s1), in2=f("multiply", in1=fac, in2=hsv(b)[1]))
    return made("ND_ifequal_color3", value1=s1, value2=0.0, in1=a, in2=from_hsv(h1, s, v1))


def _value(a: C, b: C, fac: Any) -> C:
    facm = f("subtract", in1=1.0, in2=fac)
    h1, s1, v1 = hsv(a)
    v = f("add", in1=f("multiply", in1=facm, in2=v1), in2=f("multiply", in1=fac, in2=hsv(b)[2]))
    return from_hsv(h1, s1, v)


def _per(op: Callable[[Any, Any, Any, Any], Any]) -> Callable[[C, C, Any], C]:
    return lambda a, b, fac: each(a, b, fac, op)


def _with(made_: Callable[[C, C], C]) -> Callable[[C, C, Any], C]:
    return lambda a, b, fac: mixed(a, made_(a, b), fac)


# Blender's blend modes, in its menu's order, each a colour of three from A, B and Factor.
BLENDS: dict[str, tuple[str, Callable[[C, C, Any], C]]] = {
    "mix": ("Mix", mixed),
    "darken": ("Darken", _with(lambda a, b: c3("min", in1=a, in2=b))),
    "multiply": ("Multiply", _with(lambda a, b: c3("multiply", in1=a, in2=b))),
    "burn": ("Colour Burn", _per(_burn)),
    "lighten": ("Lighten", _with(lambda a, b: c3("max", in1=a, in2=b))),
    "screen": ("Screen", _screen),
    "dodge": ("Colour Dodge", _per(_dodge)),
    "add": ("Add", _with(lambda a, b: c3("add", in1=a, in2=b))),
    "overlay": ("Overlay", _per(_overlay)),
    "soft_light": ("Soft Light", _soft_light),
    "linear_light": ("Linear Light", _linear_light),
    "difference": (
        "Difference",
        _with(lambda a, b: c3("absval", in_=c3("subtract", in1=a, in2=b))),
    ),
    "exclusion": (
        "Exclusion",
        lambda a, b, fac: c3f("max", mixed(a, _excluded(a, b), fac), 0.0),
    ),
    "subtract": ("Subtract", _with(lambda a, b: c3("subtract", in1=a, in2=b))),
    "divide": ("Divide", _per(_divide)),
    "hue": ("Hue", lambda a, b, fac: _hue_like(a, b, fac, True)),
    "saturation": ("Saturation", _saturation),
    "colour": ("Colour", lambda a, b, fac: _hue_like(a, b, fac, False)),
    "value": ("Value", _value),
}


def _excluded(a: C, b: C) -> C:
    both = c3f("multiply", c3("multiply", in1=a, in2=b), 2.0)
    return c3("subtract", in1=c3("add", in1=a, in2=b), in2=both)


def mix_colour(blend: str, fac: Any, a: Any, b: Any, clamp_factor: bool, clamp: bool) -> Any:
    """Blender's Mix of two colours (with alpha) by a blend mode; A's alpha kept."""
    if clamp_factor:
        fac = f("clamp", in_=fac, low=0.0, high=1.0)
    out = BLENDS[blend][1](rgb(a), rgb(b), fac)
    if clamp:
        out = made("ND_clamp_color3FA", in_=out, low=0.0, high=1.0)
    return rgba(out, alpha(a))


def mix_value(kind: str, fac: Any, a: Any, b: Any, clamp_factor: bool) -> Any:
    """Blender's Mix of two numbers or vectors (`float`, `vector3`), by a number, or by a vector
    of them, one for each component (`vector3_vector3`)."""
    if clamp_factor:
        clamp = "ND_clamp_vector3FA" if kind == "vector3_vector3" else "ND_clamp_float"
        fac = made(clamp, in_=fac, low=0.0, high=1.0)
    return made(f"ND_mix_{kind}", fg=b, bg=a, mix=fac)


def bright_contrast(c: Any, bright: Any, contrast: Any) -> Any:
    """Blender's Brightness/Contrast: each channel times 1 + Contrast, plus Bright less half the
    Contrast, kept at 0 or more."""
    gain = f("add", in1=1.0, in2=contrast)
    offset = f("subtract", in1=bright, in2=f("multiply", in1=contrast, in2=0.5))
    out = c3f("max", c3f("add", c3f("multiply", rgb(c), gain), offset), 0.0)
    return rgba(out, alpha(c))


def invert(fac: Any, c: Any) -> Any:
    """Blender's Invert Colour: each channel from 1, mixed in by Factor."""
    return rgba(mixed(rgb(c), inverse(rgb(c)), fac), alpha(c))


def hue_saturation_value(hue: Any, saturation: Any, value: Any, fac: Any, c: Any) -> Any:
    """Blender's Hue/Saturation/Value: the hue turned (0.5 none), saturation and value
    multiplied, mixed in by Factor."""
    h, s, v = hsv(rgb(c))
    h = f("modulo", in1=f("add", in1=h, in2=f("add", in1=hue, in2=0.5)), in2=1.0)
    s = f("clamp", in_=f("multiply", in1=s, in2=saturation), low=0.0, high=1.0)
    v = f("multiply", in1=v, in2=value)
    return rgba(mixed(rgb(c), from_hsv(h, s, v), fac), alpha(c))


def _hsl_to_hsv(s: Any, lightness: Any) -> tuple[Any, Any]:
    least = f("min", in1=lightness, in2=f("subtract", in1=1.0, in2=lightness))
    v = f("add", in1=lightness, in2=f("multiply", in1=s, in2=least))
    sv = f("multiply", in1=2.0, in2=f("subtract", in1=1.0, in2=f("divide", in1=lightness, in2=v)))
    return when("ifequal", v, 0.0, 0.0, sv), v


def combine(mode: str, x: Any, y: Any, z: Any, a: Any) -> Any:
    """Blender's Combine Colour: red, green and blue, or hue, saturation and value or
    lightness, and alpha."""
    if mode == "rgb":
        return made("ND_combine4_color4", in1=x, in2=y, in3=z, in4=a)
    if mode == "hsl":
        y, z = _hsl_to_hsv(y, z)
    return rgba(from_hsv(x, y, z), a)


def separate(mode: str, c: Any) -> list[Any]:
    """Blender's Separate Colour: its channels in Mode, and alpha."""
    if mode == "rgb":
        return [made("ND_separate4_color4", o, in_=c) for o in ("outr", "outg", "outb", "outa")]
    h, s, v = hsv(rgb(c))
    if mode == "hsl":
        lightness = f(
            "multiply", in1=v, in2=f("subtract", in1=1.0, in2=f("multiply", in1=s, in2=0.5))
        )
        least = f("min", in1=lightness, in2=f("subtract", in1=1.0, in2=lightness))
        sl = f("divide", in1=f("subtract", in1=v, in2=lightness), in2=least)
        s, v = when("ifgreater", least, 0.0, sl, 0.0), lightness
    return [h, s, v, alpha(c)]
