"""Blender's colour nodes and Mix, on colours, numbers and vectors (docs/nodes/math.md#mix-and-
colours): Mix, Combine and Separate Colour, Hue/Saturation/Value, Brightness/Contrast and Invert
Colour. Each describes its work as MaterialX's nodes (`fields/colour_ops.py`), so it gives a
field or a shader value when one comes in, and, given only values, that description worked out
once."""

from typing import Any

from ... import fields
from ...fields import colour_ops
from ...fields.once import worked_once
from ...fields.value import retyped
from ...node import Input, Node, Output, Property, node

GIVES = "dependent"
# Blender's Mix's Data Types, its Factor Mode one of its own (one menu shows a node's sockets).
MIXED = [
    ("float", "Float"),
    ("vector", "Vector"),
    ("vector_non_uniform", "Vector (Non-Uniform)"),
    ("colour", "Colour"),
]
GREY = "#bcbcbcff"  # Blender's 0.5, linear
FACTOR = {"min": 0.0, "max": 1.0, "subtype": "factor"}
MODES = [("rgb", "RGB"), ("hsv", "HSV"), ("hsl", "HSL")]
NAMES = {
    "red": {"hsv": "Hue", "hsl": "Hue"},
    "green": {"hsv": "Saturation", "hsl": "Saturation"},
    "blue": {"hsv": "Value", "hsl": "Lightness"},
}
A = "What's mixed from: all of it at Factor 0"
B = "What's mixed in: all of it at Factor 1"
CHANNEL = "The colour's {}, from 0 to 1"
MX = {"float": "float", "vector": "vector3", "colour": "color4"}


def _in(value: Any, socket: str) -> Any:
    """An input as the description takes it: a field made the type it works on, a value the
    socket's constant (a colour linear)."""
    kind = {"float": "float", "vector3": "vector3", "colour": "color4"}[socket]
    return retyped(value, kind) if fields.is_field(value) else fields.constant(value, socket)


def _given(made: Any, socket: str, *values: Any) -> Any:
    """The description, a field where one came in, else worked out once."""
    return made if fields.any_field(*values) else worked_once(made, socket)


@node(
    "math.mix",
    label="Mix",
    category="Math",
    icon="lucide:blend",
    search=("blend", "lerp", "interpolate", "mix rgb", "colour", "linear light", "overlay"),
)
class Mix(Node):
    """A and B mixed by Factor, A at 0 and B at 1. Numbers, vectors (each
    component by its own factor, Non-Uniform), or colours by a Blending Mode, A's alpha kept."""

    data_type = Property(options=MIXED, default="float", name="Data Type")
    blend_type = Input(
        "enum",
        options=[(k, label) for k, (label, _) in colour_ops.BLENDS.items()],
        default="mix",
        name="Blending Mode",
        description="How B is put over A",
        usage_by_menu=("data_type", "colour"),
    )
    clamp_factor = Input(bool, default=True, description="Keep Factor between 0 and 1")
    clamp_result = Input(
        bool,
        default=False,
        description="Keep the colour between 0 and 1",
        usage_by_menu=("data_type", "colour"),
    )
    factor = Input(
        float,
        default=0.5,
        field=True,
        description="How much of B: 0 is A, 1 is B",
        usage_by_menu=("data_type", ["float", "vector", "colour"]),
        **FACTOR,
    )
    factor_vector = Input(
        "vector3",
        default=[0.5, 0.5, 0.5],
        name="Factor",
        field=True,
        description="How much of B in each component",
        usage_by_menu=("data_type", "vector_non_uniform"),
    )
    a_float = Input(
        float, name="A", field=True, description=A, usage_by_menu=("data_type", "float")
    )
    b_float = Input(
        float, name="B", field=True, description=B, usage_by_menu=("data_type", "float")
    )
    a_vector = Input(
        "vector3",
        name="A",
        field=True,
        description=A,
        usage_by_menu=("data_type", ["vector", "vector_non_uniform"]),
    )
    b_vector = Input(
        "vector3",
        name="B",
        field=True,
        description=B,
        usage_by_menu=("data_type", ["vector", "vector_non_uniform"]),
    )
    a_colour = Input(
        "colour",
        default=GREY,
        name="A",
        field=True,
        description=A,
        usage_by_menu=("data_type", "colour"),
    )
    b_colour = Input(
        "colour",
        default=GREY,
        name="B",
        field=True,
        description=B,
        usage_by_menu=("data_type", "colour"),
    )
    result_float = Output(float, name="Result", field=GIVES, usage_by_menu=("data_type", "float"))
    result_vector = Output(
        "vector3",
        name="Result",
        field=GIVES,
        usage_by_menu=("data_type", ["vector", "vector_non_uniform"]),
    )
    result_colour = Output(
        "colour", name="Result", field=GIVES, usage_by_menu=("data_type", "colour")
    )

    def run(self, data_type: str, **v: Any) -> dict:
        out: dict[str, Any] = dict.fromkeys(("result_float", "result_vector", "result_colour"))
        wide = data_type == "vector_non_uniform"
        fac = _in(v["factor_vector"], "vector3") if wide else _in(v["factor"], "float")
        given = (v["factor_vector"] if wide else v["factor"],)
        if data_type == "colour":
            a, b = _in(v["a_colour"], "colour"), _in(v["b_colour"], "colour")
            made = colour_ops.mix_colour(
                v["blend_type"], fac, a, b, bool(v["clamp_factor"]), bool(v["clamp_result"])
            )
            given += (v["a_colour"], v["b_colour"])
            out["result_colour"] = _given(made, "colour", *given)
            return out
        socket = "float" if data_type == "float" else "vector3"
        key = "float" if data_type == "float" else "vector"
        a, b = _in(v[f"a_{key}"], socket), _in(v[f"b_{key}"], socket)
        kind = "vector3_vector3" if wide else MX[key]
        made = colour_ops.mix_value(kind, fac, a, b, bool(v["clamp_factor"]))
        given += (v[f"a_{key}"], v[f"b_{key}"])
        out[f"result_{key}"] = _given(made, socket, *given)
        return out


def _colour_input(description: str = "The colour to change") -> Input:
    return Input("colour", default="#ffffffff", field=True, description=description)


@node(
    "math.combine_colour",
    label="Combine Colour",
    category="Colour",
    icon="lucide:merge",
    search=("channels", "join", "red", "green", "blue", "alpha", "hsv", "hsl", "rgb"),
)
class CombineColour(Node):
    """A colour of its Red, Green, Blue and Alpha, or with Mode its
    hue, saturation and value or lightness."""

    mode = Input("enum", options=MODES, default="rgb", description="Which channels")
    red = Input(
        float,
        field=True,
        names_by_menu=("mode", NAMES["red"]),
        description=CHANNEL.format("first channel: red, or the hue"),
        **FACTOR,
    )
    green = Input(
        float,
        field=True,
        names_by_menu=("mode", NAMES["green"]),
        description=CHANNEL.format("second channel: green, or the saturation"),
        **FACTOR,
    )
    blue = Input(
        float,
        field=True,
        names_by_menu=("mode", NAMES["blue"]),
        description=CHANNEL.format("third channel: blue, or the value or lightness"),
        **FACTOR,
    )
    alpha = Input(float, default=1.0, field=True, description=CHANNEL.format("alpha"), **FACTOR)
    colour = Output("colour", field=GIVES)

    def run(self, mode: str, red: Any, green: Any, blue: Any, alpha: Any) -> dict:
        parts = [_in(p, "float") for p in (red, green, blue, alpha)]
        made = colour_ops.combine(mode, *parts)
        return {"colour": _given(made, "colour", red, green, blue, alpha)}


@node(
    "math.separate_colour",
    label="Separate Colour",
    category="Colour",
    icon="lucide:split",
    search=("channels", "split", "red", "green", "blue", "alpha", "hsv", "hsl", "rgb"),
)
class SeparateColour(Node):
    """A colour's Red, Green, Blue and Alpha, or with Mode its hue,
    saturation and value or lightness."""

    mode = Input("enum", options=MODES, default="rgb", description="Which channels")
    colour = _colour_input("The colour to split")
    red = Output(float, names_by_menu=("mode", NAMES["red"]), field=GIVES)
    green = Output(float, names_by_menu=("mode", NAMES["green"]), field=GIVES)
    blue = Output(float, names_by_menu=("mode", NAMES["blue"]), field=GIVES)
    alpha = Output(float, field=GIVES)

    def run(self, mode: str, colour: Any) -> dict:
        parts = colour_ops.separate(mode, _in(colour, "colour"))
        names = ("red", "green", "blue", "alpha")
        return {k: _given(p, "float", colour) for k, p in zip(names, parts, strict=True)}


@node(
    "math.hue_saturation_value",
    label="Hue/Saturation/Value",
    category="Colour",
    icon="lucide:palette",
    search=("hue", "saturation", "desaturate", "greyscale", "hsv", "adjust"),
)
class HueSaturationValue(Node):
    """Hue turns the colour round the wheel (0.5 none, 0 or 1
    a half turn), Saturation multiplies how colourful it is (0 grey) and Value how bright,
    mixed in by Factor."""

    hue = Input(float, default=0.5, field=True, description="0.5 leaves it", **FACTOR)
    saturation = Input(float, default=1.0, min=0.0, field=True, description="1 leaves it")
    value = Input(float, default=1.0, min=0.0, field=True, description="1 leaves it")
    factor = Input(float, default=1.0, field=True, description="How much of it", **FACTOR)
    colour = _colour_input()
    out = Output("colour", id="result", name="Colour", field=GIVES)

    def run(self, hue: Any, saturation: Any, value: Any, factor: Any, colour: Any) -> dict:
        h, s, v, f = (_in(n, "float") for n in (hue, saturation, value, factor))
        made = colour_ops.hue_saturation_value(h, s, v, f, _in(colour, "colour"))
        return {"result": _given(made, "colour", hue, saturation, value, factor, colour)}


@node(
    "math.bright_contrast",
    label="Brightness/Contrast",
    category="Colour",
    icon="lucide:sun",
    search=("brightness", "contrast", "lighten", "darken", "adjust"),
)
class BrightContrast(Node):
    """Each channel times 1 plus Contrast, plus Bright less half
    of Contrast, kept at 0 or more; alpha kept."""

    colour = _colour_input()
    bright = Input(float, field=True, description="Added to each channel")
    contrast = Input(float, field=True, description="More spreads the channels apart")
    out = Output("colour", id="result", name="Colour", field=GIVES)

    def run(self, colour: Any, bright: Any, contrast: Any) -> dict:
        made = colour_ops.bright_contrast(
            _in(colour, "colour"), _in(bright, "float"), _in(contrast, "float")
        )
        return {"result": _given(made, "colour", colour, bright, contrast)}


@node(
    "math.invert_colour",
    label="Invert Colour",
    category="Colour",
    icon="lucide:contrast",
    search=("invert", "negative", "opposite", "complement"),
)
class InvertColour(Node):
    """Each channel taken from 1, mixed in by Factor; alpha kept."""

    factor = Input(float, default=1.0, field=True, description="How much of it", **FACTOR)
    colour = _colour_input()
    out = Output("colour", id="result", name="Colour", field=GIVES)

    def run(self, factor: Any, colour: Any) -> dict:
        made = colour_ops.invert(_in(factor, "float"), _in(colour, "colour"))
        return {"result": _given(made, "colour", factor, colour)}
