"""The colour nodes and Levels (docs/graph/images/editing.md#colour): `image_colour` and its
operations and nodes."""

from __future__ import annotations

import asyncio

import numpy as np
import pytest
from helpers import link, make_ops, node, sock
from test_files import run_root
from test_image_edits import exr_file, picture, pixels

from jig import curves, exr, image_colour, image_edits
from jig.operations import Invalid


def flat(tmp_path, name: str, rgb: tuple[int, int, int], alpha: int | None = None) -> str:
    values = np.zeros((4, 4, 3 if alpha is None else 4), np.uint8)
    values[...] = rgb if alpha is None else (*rgb, alpha)
    return picture(tmp_path, name, values)


def first(ops, ref: str) -> tuple[int, ...]:
    p = pixels(ops, ref)
    return tuple(int(v) for v in np.atleast_1d(p[0, 0]))


def test_exposure_gamma_brightness_and_invert_work_in_linear_light(tmp_path):
    ops = make_ops(tmp_path)
    grey = flat(tmp_path, "grey.png", (188, 188, 188))  # linear 0.5
    run = asyncio.run

    assert first(ops, run(ops.exposure_image(grey, 1))) == (255, 255, 255)
    assert first(ops, run(ops.exposure_image(grey, -1))) == (137, 137, 137)
    assert first(ops, run(ops.gamma_image(grey, 2))) == (138, 138, 138)  # 188 is 0.503
    # Linear 0.503 inverted is 0.497: Blender inverts light, not sRGB's numbers.
    assert first(ops, run(ops.invert_image(grey))) == (187, 187, 187)
    assert first(ops, run(ops.invert_image(flat(tmp_path, "w.png", (255, 255, 255))))) == (0, 0, 0)
    clear = run(ops.invert_image(grey, colour=False, alpha=True))
    assert first(ops, clear) == (188, 188, 188, 0)
    # Brightness 50 adds 0.5 of light; Contrast 100 leaves only black and white.
    assert first(ops, run(ops.bright_contrast_image(grey, 50, 0))) == (255, 255, 255)
    dark = flat(tmp_path, "dark.png", (100, 100, 100))
    assert first(ops, run(ops.bright_contrast_image(dark, 0, 100))) == (0, 0, 0)
    assert first(ops, run(ops.bright_contrast_image(grey, 0, -100))) == (188, 188, 188)
    ref = run(ops.load_image(grey))[0]
    assert run(ops.gamma_image(ref, 1)) == ref and run(ops.exposure_image(ref, 0)) == ref

    with pytest.raises(Invalid, match="Gamma is more than 0"):
        run(ops.gamma_image(grey, 0))


def test_hue_saturation_value_turns_and_mixes(tmp_path):
    ops = make_ops(tmp_path)
    red = flat(tmp_path, "red.png", (255, 0, 0), alpha=128)
    run = asyncio.run

    assert first(ops, run(ops.hue_saturation_value_image(red, 0.5 + 1 / 3))) == (0, 255, 0, 128)
    assert first(ops, run(ops.hue_saturation_value_image(red, 0.0))) == (0, 255, 255, 128)
    assert first(ops, run(ops.hue_saturation_value_image(red, 0.5, 0))) == (255, 255, 255, 128)
    half = first(ops, run(ops.hue_saturation_value_image(red, 0.5, 0, factor=0.5)))
    assert half[0] == 255 and half[1] == half[2] == 188
    grey = picture(tmp_path, "grey.png", np.full((4, 4), 188, np.uint8))
    assert first(ops, run(ops.hue_saturation_value_image(grey, 0.2, 2, 0.5))) == (137,)


def test_white_balance_makes_the_light_s_white_neutral(tmp_path):
    to_rgb = np.linalg.inv(image_colour._TO_XYZ)
    for temperature, tint in ((3200, 10), (9000, -40), (2000, 60)):
        m = image_colour.white_matrix(temperature, tint)
        lit = m @ (to_rgb @ image_colour._white(temperature, tint))
        neutral = to_rgb @ image_colour._white(*image_colour.NEUTRAL)
        assert np.allclose(lit / lit[1], neutral / neutral[1], atol=1e-6)
    # Blender's 6500 K and tint 10 is very near D65's own white.
    assert np.allclose(image_colour._white(6500, 10), [0.9505, 1, 1.089], atol=0.01)

    ops = make_ops(tmp_path)
    run = asyncio.run
    white = flat(tmp_path, "white.png", (200, 200, 200))
    r, g, b = first(ops, run(ops.white_balance_image(white, 3200)))
    assert b > g > r  # lit by warm light, so cooled
    grey = picture(tmp_path, "grey.png", np.full((4, 4), 40_000, np.uint16))
    made = run(ops.white_balance_image(grey, 9000))
    assert run(ops.image_info(made))["channels"] == "RGB"
    ref = run(ops.load_image(white))[0]
    assert run(ops.white_balance_image(ref)) == ref
    with pytest.raises(Invalid, match="1000 kelvin or more"):
        run(ops.white_balance_image(white, 0))


def test_an_exr_is_changed_and_measured_as_stored(tmp_path):
    ops = make_ops(tmp_path)
    render = exr_file(tmp_path)  # R 4, G 0.5, B -1
    run = asyncio.run

    brighter = exr.layers(ops.image_file(run(ops.exposure_image(render, 1))))[0]
    assert brighter.depth == "half" and np.allclose(brighter.planes[0], 8.0)
    assert np.allclose(brighter.planes[2], -2.0)
    turned = exr.layers(ops.image_file(run(ops.gamma_image(render, 2))))[0]
    assert np.allclose(turned.planes[0], 16.0) and np.allclose(turned.planes[2], -1.0)
    assert run(ops.image_levels(render, "red")) == {
        "mean": 4.0,
        "std_dev": 0.0,
        "minimum": 4.0,
        "maximum": 4.0,
    }
    luminance = run(ops.image_levels(render, "luminance"))["mean"]
    assert luminance == pytest.approx(4 * 0.2126 + 0.5 * 0.7152 - 0.0722)


def test_levels_measures_in_linear_light(tmp_path):
    ops = make_ops(tmp_path)
    checks = (np.indices((8, 8)).sum(axis=0) % 2 * 255).astype(np.uint8)
    shot = picture(tmp_path, "checks.png", checks)
    got = asyncio.run(ops.image_levels(shot))
    assert got == {"mean": 0.5, "std_dev": 0.5, "minimum": 0.0, "maximum": 1.0}
    with pytest.raises(Invalid, match="Channel is one of"):
        asyncio.run(ops.image_levels(shot, "alpha"))


def test_rgb_curves_use_each_channel_s_curve_then_the_combined(tmp_path):
    ops = make_ops(tmp_path)
    grey = flat(tmp_path, "grey.png", (188, 188, 188), alpha=200)  # linear 0.5
    run = asyncio.run

    def mapping(**chosen: list) -> dict:
        return {"curves": {k: [{"x": x, "y": y} for x, y in v] for k, v in chosen.items()}}

    ref = run(ops.load_image(grey))[0]
    assert run(ops.rgb_curves_image(ref, curves.default())) == ref
    halved = run(ops.rgb_curves_image(grey, mapping(c=[(0, 0), (1, 0.5)])))
    assert first(ops, halved) == (137, 137, 137, 200)  # linear 0.25, alpha kept
    no_red = run(ops.rgb_curves_image(grey, mapping(r=[(0, 0), (1, 0)])))
    assert first(ops, no_red) == (0, 188, 188, 200)
    # The red curve's 0.5 is then halved by the combined.
    both = run(ops.rgb_curves_image(grey, mapping(r=[(0, 1), (1, 1)], c=[(0, 0), (1, 0.5)])))
    assert first(ops, both)[:3] == (188, 137, 137)
    level = run(ops.rgb_curves_image(grey, {}, white="#bcbcbc"))
    assert first(ops, level)[:3] == (255, 255, 255)
    half = run(ops.rgb_curves_image(grey, mapping(c=[(0, 0), (1, 0)]), factor=0.5))
    assert first(ops, half)[:3] == (137, 137, 137)
    one = picture(tmp_path, "y.png", np.full((4, 4), 188, np.uint8))
    darker = run(ops.rgb_curves_image(one, mapping(c=[(0, 0), (1, 0.5)])))
    assert run(ops.image_info(darker))["channels"] == "Y"  # a grey stays grey
    with pytest.raises(Invalid, match="Black Level is a colour"):
        run(ops.rgb_curves_image(grey, {}, black="dark"))
    with pytest.raises(Invalid, match="Curve is a curve mapping"):
        run(ops.rgb_curves_image(grey, [1]))
    # QA-128: an object that isn't a curve mapping is refused, not read as straight lines.
    for nonsense in (
        {"hello": "world"},
        {"curves": [1, 2]},
        {"curves": {"x": [[0, 0], [1, 1]]}},
        {"curves": {"c": "steep"}},
        {"curves": {"c": [5, 6]}},
    ):
        with pytest.raises(Invalid, match="Curve is a curve mapping"):
            run(ops.rgb_curves_image(grey, nonsense))


def test_film_like_keeps_the_middle_channel_in_proportion(tmp_path):
    image = image_edits.read(tmp_path / "files" / exr_file(tmp_path))  # R 4, G 0.5, B -1
    bend = {"tone": "film_like", "curves": {"c": [[0, 0], [0.5, 0.8], [1, 1]]}}
    made = image_colour.rgb_curves(image, bend)
    r, g, b = (float(made.planes[made.names.index(n)].flat[0]) for n in "RGB")
    c = curves.tables(curves.normalize(bend, "rgb"))["c"]
    hi, lo = c.evaluate(np.array([4.0, -1.0]))
    assert r == pytest.approx(hi, rel=1e-3) and b == pytest.approx(lo, rel=1e-3)
    assert (g - lo) / (hi - lo) == pytest.approx(1.5 / 5, rel=1e-2)


def test_the_colour_nodes_chain(tmp_path):
    picture(tmp_path, "shot.png", np.full((6, 6, 3), 188, np.uint8))
    chain = [
        ("bc", "image.bright_contrast", {"image": "shot.png", "contrast": 10}),
        ("hsv", "image.hue_saturation_value", {"saturation": 0.5}),
        ("wb", "image.white_balance", {"temperature": 5000}),
        ("ex", "image.exposure", {"exposure": -1}),
        ("ga", "image.gamma", {"gamma": 1.2}),
        ("inv", "image.invert", {"factor": 0}),
        ("cu", "image.rgb_curves", {"curve": {"curves": {"c": [[0, 0.1], [1, 0.9]]}}}),
        ("lv", "image.levels", {"channel": "green"}),
    ]
    links = [link(a[0], "image", b[0], "image") for a, b in zip(chain, chain[1:], strict=False)]
    out, _ = run_root(
        [node(i, t, values=v) for i, t, v in chain],
        [*links, link("lv", "mean", "out", "mean"), link("lv", "maximum", "out", "maximum")],
        [sock("mean", "float"), sock("maximum", "float")],
        tmp_path,
    )
    assert out["mean"] == pytest.approx(out["maximum"]) and 0 < out["mean"] < 1
