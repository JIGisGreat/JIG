"""The compositing nodes (docs/graph/images/editing.md#compositing): `image_compose` and
`image_channels`, their operations and nodes, and sockets a menu names
(docs/graph/nodes/menus-and-panels.md#names-a-menu-gives)."""

from __future__ import annotations

import asyncio
import colorsys

import numpy as np
import pytest
from helpers import link, make_ops, node, sock
from test_files import run_root
from test_image_colour import first, flat
from test_image_edits import exr_file, picture, pixels
from test_registry import _node_desc, _register

from jig import (
    Input,
    Node,
    Output,
    RegistryError,
    default_registry,
    exr,
    image_channels,
    image_compose,
)
from jig import node as node_type
from jig.image_edits import Planes
from jig.operations import Invalid


def floats(*rgb: float, alpha: float | None = None, size: tuple[int, int] = (2, 2)) -> Planes:
    w, h = size
    planes = [np.full((h, w), v, np.float32) for v in rgb]
    names = ["R", "G", "B"] if len(rgb) == 3 else ["Y"]
    if alpha is not None:
        planes.append(np.full((h, w), alpha, np.float32))
        names.append("A")
    return Planes(planes, names, True)


def at(image: Planes, x: int = 0, y: int = 0) -> list[float]:
    return [float(p[y, x]) for p in image.planes]


def _blend(mode: str, a: list[float], b: list[float], f: float) -> list[float]:
    """Blender's ramp_blend, a pixel at a time, as written in blenkernel."""
    m = 1 - f
    out = list(a)
    if mode in ("hue", "saturation", "value", "colour"):
        ha, sa, va = colorsys.rgb_to_hsv(*a)
        hb, sb, vb = colorsys.rgb_to_hsv(*b)
        if mode == "hue" and sb:
            t = colorsys.hsv_to_rgb(hb, sa, va)
            out = [m * p + f * q for p, q in zip(a, t, strict=True)]
        elif mode == "saturation" and sa:
            out = list(colorsys.hsv_to_rgb(ha, m * sa + f * sb, va))
        elif mode == "value":
            out = list(colorsys.hsv_to_rgb(ha, sa, m * va + f * vb))
        elif mode == "colour" and sb:
            t = colorsys.hsv_to_rgb(hb, sb, va)
            out = [m * p + f * q for p, q in zip(a, t, strict=True)]
        return out
    for i, (x, y) in enumerate(zip(a, b, strict=True)):
        if mode == "mix":
            x = m * x + f * y
        elif mode == "darken":
            x = min(x, y) * f + x * m
        elif mode == "multiply":
            x *= m + f * y
        elif mode == "burn":
            t = m + f * y
            x = 0 if t <= 0 else min(max(1 - (1 - x) / t, 0), 1)
        elif mode == "lighten":
            x = max(x, f * y)
        elif mode == "screen":
            x = 1 - (m + f * (1 - y)) * (1 - x)
        elif mode == "dodge" and x != 0:
            t = 1 - f * y
            x = 1 if t <= 0 else min(x / t, 1)
        elif mode == "add":
            x += f * y
        elif mode == "overlay":
            x = x * (m + 2 * f * y) if x < 0.5 else 1 - (m + 2 * f * (1 - y)) * (1 - x)
        elif mode == "soft_light":
            x = m * x + f * ((1 - x) * y * x + x * (1 - (1 - y) * (1 - x)))
        elif mode == "linear_light":
            x = x + f * (2 * (y - 0.5)) if y > 0.5 else x + f * (2 * y - 1)
        elif mode == "difference":
            x = m * x + f * abs(x - y)
        elif mode == "exclusion":
            x = max(m * x + f * (x + y - 2 * x * y), 0)
        elif mode == "subtract":
            x -= f * y
        elif mode == "divide" and y != 0:
            x = m * x + f * x / y
        out[i] = x
    return out


@pytest.mark.parametrize("mode", [b for b, _ in image_compose.BLENDS])
def test_mix_s_blend_modes_are_blender_s(mode):
    for a, b, f in (
        ([0.2, 0.6, 0.9], [0.7, 0.1, 0.4], 0.6),
        ([0.8, 0.3, 0.05], [0.4, 0.9, 0.0], 1.0),
        ([0.5, 0.5, 0.5], [0.3, 0.6, 1.2], 0.25),
    ):
        made = image_compose.mix(floats(*a), floats(*b), mode, f)
        assert at(made) == pytest.approx(_blend(mode, a, b, f), abs=1e-5), (a, b, f)


def test_mix_s_factor_use_alpha_clamp_and_mask():
    a, b = floats(0.2, 0.2, 0.2, alpha=0.5), floats(1.0, 1.0, 1.0, alpha=0.5)
    assert at(image_compose.mix(a, b, "mix", 0.5)) == pytest.approx([0.6, 0.6, 0.6, 0.5])
    assert at(image_compose.mix(a, b, "mix", 1, use_alpha=True))[0] == pytest.approx(0.6)
    assert at(image_compose.mix(a, b, "add", 1, clamp=True))[0] == 1.0
    half = floats(0.5, 0.5, 0.5, alpha=0.5)  # an EXR's colour is premultiplied as stored
    assert at(image_compose.mix(a, b, "mix", 1, half))[0] == pytest.approx(0.6)
    assert image_compose.mix(a, b, "mix", 0) is a


def test_smaller_images_are_placed_by_their_centres():
    plane = np.arange(4, dtype=np.float32).reshape(2, 2)
    out = image_compose.placed(plane, (4, 3))
    # An odd difference is taken from the top, so the bottom-left stays on a whole pixel.
    assert out.tolist() == [[0, 0, 0, 0], [0, 0, 1, 0], [0, 2, 3, 0]]
    big = np.arange(16, dtype=np.float32).reshape(4, 4)
    assert image_compose.placed(big, (2, 2)).tolist() == [[5, 6], [9, 10]]

    canvas = floats(0.0, 0.0, 0.0, size=(4, 4))
    spot = floats(1.0, 1.0, 1.0, size=(2, 2))
    made = image_compose.mix(canvas, spot, "add", 1)
    assert made.size == (4, 4) and at(made, 1, 1)[0] == 1 and at(made, 0, 0)[0] == 0


def test_alpha_over_lays_the_foreground_by_its_alpha():
    bg = floats(0.0, 0.0, 1.0)
    fg = floats(0.5, 0.0, 0.0, alpha=0.5)  # premultiplied: straight red at half alpha
    over = image_compose.alpha_over(bg, fg)
    assert at(over) == pytest.approx([0.5, 0.0, 0.5])
    # As straight colour, it's multiplied by its alpha first.
    assert at(image_compose.alpha_over(bg, fg, convert_premultiplied=True)) == pytest.approx(
        [0.25, 0.0, 0.5]
    )
    assert at(image_compose.alpha_over(bg, fg, 0.5)) == pytest.approx([0.25, 0.0, 0.75])
    clear = floats(0.0, 0.0, 0.0, alpha=0.0)
    assert at(image_compose.alpha_over(clear, fg)) == pytest.approx([0.5, 0, 0, 0.5])
    small = floats(1.0, 1.0, 1.0, alpha=1.0, size=(2, 2))
    placed = image_compose.alpha_over(floats(0.0, 0.0, 0.0, size=(4, 4)), small)
    assert at(placed, 0, 0) == [0, 0, 0] and at(placed, 2, 2) == [1, 1, 1]


def test_set_alpha_applies_or_replaces():
    image = floats(0.8, 0.4, 0.2, alpha=0.5)
    assert at(image_compose.set_alpha(image, 0.5)) == pytest.approx([0.4, 0.2, 0.1, 0.25])
    assert at(image_compose.set_alpha(image, 0.2, mode="replace_alpha")) == pytest.approx(
        [0.8, 0.4, 0.2, 0.2]
    )
    assert image_compose.set_alpha(image, 1.0) is image
    grey = Planes([np.full((2, 2), 30000, np.uint16)], ["Y"], False)
    cut = image_compose.set_alpha(grey, 0.5)
    assert cut.names == ["Y", "A"] and cut.planes[0].dtype == np.uint8


def test_pictures_are_composited_in_linear_light(tmp_path):
    ops = make_ops(tmp_path)
    run = asyncio.run
    black = flat(tmp_path, "black.png", (0, 0, 0))
    white = flat(tmp_path, "white.png", (255, 255, 255), alpha=255)
    half = flat(tmp_path, "half.png", (255, 0, 0), alpha=128)
    # Half of white is linear 0.5: sRGB's 188. A's channels are kept: no alpha.
    assert first(ops, run(ops.mix_image(black, white, factor=0.5))) == (188, 188, 188)
    assert first(ops, run(ops.alpha_over_image(black, half)))[:3] == (188, 0, 0)
    cut = run(ops.set_alpha_image(white, 1, mask=half))  # red's average is a third
    assert first(ops, cut)[3] == round(255 * 0.502 / 3)
    ref = run(ops.load_image(black))[0]
    assert run(ops.mix_image(ref, white, factor=0)) == ref
    made = exr.layers(ops.image_file(run(ops.mix_image(black, exr_file(tmp_path)))))[0]
    assert made.depth == "half" and np.allclose(made.planes[0], 4.0)
    with pytest.raises(Invalid, match="Blend is one of"):
        run(ops.mix_image(black, white, blend="burnt"))
    with pytest.raises(Invalid, match="No image was given"):
        run(ops.mix_image(black, ""))


@pytest.mark.parametrize("mode", [m for m, _ in image_channels.MODES])
def test_separate_and_combine_give_back_the_colour(mode):
    rgb = [0.7, 0.2, 0.45]
    image = floats(*rgb, alpha=0.6)
    for ycc in ("itu601", "itu709", "jpeg") if mode == "ycc" else ("itu709",):
        parts = image_channels.separate(image, mode, ycc)
        assert all(p.names == ["Y"] for p in parts.values())
        back = image_channels.combine(dict(parts), mode, ycc)
        assert at(back) == pytest.approx([*rgb, 0.6], abs=2e-3)
    hsv = image_channels.separate(image, "hsv")
    assert at(hsv["red"])[0] == pytest.approx(colorsys.rgb_to_hsv(*rgb)[0], abs=1e-3)
    hsl = image_channels.separate(image, "hsl")
    h, light, s = colorsys.rgb_to_hls(*rgb)
    assert [at(hsl[k])[0] for k in ("red", "green", "blue")] == pytest.approx([h, s, light], 1e-3)


def test_a_picture_s_channels_are_sixteen_bit_greys(tmp_path):
    values = np.zeros((3, 3, 4), np.uint8)
    values[..., 0], values[..., 1], values[..., 2], values[..., 3] = 17, 140, 255, 99
    ops = make_ops(tmp_path)
    run = asyncio.run
    parts = run(ops.separate_colour_image(picture(tmp_path, "p.png", values)))
    red = pixels(ops, parts["red"])
    assert red.dtype == np.uint16 and red[0, 0] == 17 * 257
    back = run(ops.combine_colour_image(**parts))
    assert pixels(ops, back)[0, 0].tolist() == [17, 140, 255, 99]
    opaque = run(ops.combine_colour_image(parts["red"], parts["green"], parts["blue"]))
    assert pixels(ops, opaque).shape == (3, 3, 3)
    yuv = run(ops.separate_colour_image("p.png", mode="yuv"))
    assert exr.layers(ops.image_file(yuv["green"]))[0].depth == "float"
    with pytest.raises(Invalid, match="at least one channel"):
        run(ops.combine_colour_image())


def test_the_compositing_nodes_chain(tmp_path):
    picture(tmp_path, "shot.png", np.full((6, 6, 3), 188, np.uint8))
    picture(tmp_path, "logo.png", np.full((2, 2, 4), 255, np.uint8))
    chain = [
        node("sep", "image.separate_colour", values={"image": "shot.png", "mode": "hsv"}),
        node("comb", "image.combine_colour", values={"mode": "hsv"}),
        node("alpha", "image.set_alpha", values={"alpha": 0.5}),
        node("over", "image.alpha_over", values={"background": "shot.png"}),
        node("mix", "image.mix", values={"blend": "multiply", "b": "logo.png"}),
    ]
    links = [
        *(link("sep", c, "comb", c) for c in ("red", "green", "blue")),
        link("comb", "image", "alpha", "image"),
        link("alpha", "image", "over", "foreground"),
        link("over", "image", "mix", "a"),
        link("mix", "image", "out", "image"),
    ]
    out, _ = run_root(chain, links, [sock("image", "image")], tmp_path)
    ops = make_ops(tmp_path)
    assert pixels(ops, out["image"]).shape == (6, 6, 3)


def test_separate_colour_s_sockets_are_named_by_its_mode():
    desc = _node_desc(default_registry(), "image.separate_colour")
    outputs = {o["id"]: o for o in desc["outputs"]}
    assert outputs["blue"]["names_by_menu"]["names"]["hsl"] == "Lightness"
    assert outputs["red"]["name"] == "Red" and "names_by_menu" not in outputs["alpha"]

    @node_type("t.badnames")
    class BadNames(Node):
        mode = Input("enum", options=["a", "b"])
        out = Output(float, names_by_menu=("mode", {"z": "Zed"}))

        def run(self, **kw):
            return {}

    with pytest.raises(RegistryError, match="named by values"):
        _register(BadNames)
