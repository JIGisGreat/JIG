"""Crop, Rotate, Flip and Scale (docs/graph/images/editing.md#transforms): `image_edits` and its
operations and nodes."""

from __future__ import annotations

import asyncio
import io

import numpy as np
import OpenEXR
import pytest
from helpers import link, make_ops, node, sock
from PIL import Image
from test_files import run_root

from jig import exr, srgb
from jig.operations import Invalid


def picture(tmp_path, name: str, values: np.ndarray) -> str:
    (tmp_path / "files").mkdir(exist_ok=True)
    Image.fromarray(values).save(tmp_path / "files" / name)
    return name


def pixels(ops, ref: str) -> np.ndarray:
    with Image.open(ops.image_file(ref)) as made:
        assert made.format == "PNG"
        return np.asarray(made)


def numbered(width: int = 4, height: int = 3) -> np.ndarray:
    """RGB whose red is each pixel's place, row by row from the top."""
    out = np.zeros((height, width, 3), np.uint8)
    out[..., 0] = np.arange(width * height).reshape(height, width)
    out[..., 1] = 200
    return out


def test_crop_flip_and_quarter_turns_move_pixels_as_they_are(tmp_path):
    ops = make_ops(tmp_path)
    shot = picture(tmp_path, "shot.png", numbered())
    red = numbered()[..., 0]
    run = asyncio.run

    # X and Y are the bottom-left corner, Y counted from the bottom, as Blender's.
    cut = pixels(ops, run(ops.crop_image(shot, 1, 0, 2, 2)))
    assert cut.shape == (2, 2, 3) and (cut[..., 0] == red[1:3, 1:3]).all()
    to_edge = pixels(ops, run(ops.crop_image(shot, 2, 1)))
    assert (to_edge[..., 0] == red[0:2, 2:4]).all()
    assert (pixels(ops, run(ops.flip_image(shot, "x")))[..., 0] == red[:, ::-1]).all()
    assert (pixels(ops, run(ops.flip_image(shot, "y")))[..., 0] == red[::-1]).all()
    assert (pixels(ops, run(ops.flip_image(shot, "xy")))[..., 0] == red[::-1, ::-1]).all()
    # Clockwise, as Blender turns: the top-left pixel goes to the top-right.
    turned = pixels(ops, run(ops.rotate_image(shot, 90, expand=True)))
    assert (turned[..., 0] == np.rot90(red, -1)).all() and turned[0, -1, 0] == 0
    assert (pixels(ops, run(ops.rotate_image(shot, -180)))[..., 0] == red[::-1, ::-1]).all()
    # Nothing to do gives the same image back.
    ref = run(ops.load_image(shot))[0]
    assert run(ops.rotate_image(ref, 360)) == ref

    with pytest.raises(Invalid, match="outside the image"):
        run(ops.crop_image(shot, 4, 0, 1, 1))
    with pytest.raises(Invalid, match="Axis is"):
        run(ops.flip_image(shot, "z"))


def test_alpha_crop_and_any_angle_leave_the_rest_transparent(tmp_path):
    ops = make_ops(tmp_path)
    shot = picture(tmp_path, "shot.png", np.full((10, 20, 3), 255, np.uint8))
    run = asyncio.run

    kept = pixels(ops, run(ops.crop_image(shot, 5, 2, 10, 4, alpha_crop=True)))
    assert kept.shape == (10, 20, 4)
    assert kept[4:8, 5:15, 3].min() == 255 and kept[..., 3].sum() == 255 * 40

    turned = pixels(ops, run(ops.rotate_image(shot, 30)))
    assert turned.shape == (10, 20, 4) and turned[0, 0, 3] == 0 and turned[5, 10, 3] == 255
    grown = pixels(ops, run(ops.rotate_image(shot, 30, expand=True)))
    assert grown.shape[:2] == (20, 24) and grown[0, 0, 3] == 0
    # A quarter turn that keeps a canvas of another shape is a turn like any other.
    kept_canvas = pixels(ops, run(ops.rotate_image(shot, 90, interpolation="nearest")))
    assert kept_canvas.shape == (10, 20, 4) and kept_canvas[5, 0, 3] == 0


def test_scale_averages_in_linear_light_and_keeps_a_shape(tmp_path):
    ops = make_ops(tmp_path)
    checks = (np.indices((8, 8)).sum(axis=0) % 2 * 255).astype(np.uint8)
    shot = picture(tmp_path, "checks.png", checks)
    run = asyncio.run

    half = pixels(ops, run(ops.scale_image(shot, 0.5, 0.5)))
    # Black and white averaged as light is: sRGB's 0.5, not 128.
    assert half.shape == (4, 4) and abs(int(half[1, 1]) - 188) <= 2
    sharp = pixels(ops, run(ops.scale_image(shot, 2, 2, interpolation="nearest")))
    assert sharp.shape == (16, 16) and set(np.unique(sharp)) == {0, 255}

    wide = picture(tmp_path, "wide.png", numbered(40, 10))
    made = run(ops.scale_image(wide, 20, 0, space="absolute"))
    assert run(ops.image_info(made))["width"] == 20
    assert run(ops.image_info(made))["height"] == 5
    with pytest.raises(Invalid, match="more pixels than JIG keeps"):
        run(ops.scale_image(wide, 100_000, 100_000, space="absolute"))
    with pytest.raises(Invalid, match="one of them more than 0"):
        run(ops.scale_image(wide, 0, 0, space="absolute"))
    # QA-131: "ValueError: cannot convert float NaN to integer" before.
    for space in ("relative", "absolute"):
        with pytest.raises(Invalid, match="X and Y are numbers, not nan"):
            run(ops.scale_image(wide, float("nan"), 2, space=space))
    with pytest.raises(Invalid, match="Interpolation is one of"):
        run(ops.scale_image(wide, 2, 2, interpolation="lanczos"))


def test_sixteen_bit_grey_and_transparency_are_kept(tmp_path):
    ops = make_ops(tmp_path)
    deep = picture(tmp_path, "deep.png", np.full((6, 6), 40_000, np.uint16))
    clear = np.zeros((6, 6, 4), np.uint8)
    clear[:3] = (255, 0, 0, 255)
    clear_name = picture(tmp_path, "clear.png", clear)
    run = asyncio.run

    made = run(ops.scale_image(deep, 0.5, 0.5))
    info = run(ops.image_info(made))
    assert (info["channels"], info["depth"]) == ("Y", "16")
    assert abs(int(pixels(ops, made)[1, 1]) - 40_000) <= 1
    # The red keeps its colour beside the clear, as its alpha is premultiplied to filter.
    edge = pixels(ops, run(ops.scale_image(clear_name, 1, 0.5)))
    assert edge.shape == (3, 6, 4) and edge[1, 2, 3] not in (0, 255)
    assert tuple(edge[1, 2, :3]) == (255, 0, 0)


def exr_file(tmp_path) -> str:
    channels = {
        "R": np.full((8, 8), 4.0, "e"),
        "G": np.full((8, 8), 0.5, "e"),
        "B": np.full((8, 8), -1.0, "e"),
    }
    out = io.BytesIO()
    OpenEXR.File({"compression": OpenEXR.ZIP_COMPRESSION}, channels).write(out)
    (tmp_path / "files").mkdir(exist_ok=True)
    (tmp_path / "files" / "render.exr").write_bytes(out.getvalue())
    return "render.exr"


def test_an_exr_stays_one_in_floating_point(tmp_path):
    ops = make_ops(tmp_path)
    render = exr_file(tmp_path)
    run = asyncio.run

    scaled = ops.image_file(run(ops.scale_image(render, 0.5, 0.5, interpolation="bicubic")))
    assert scaled.suffix == ".exr"
    (layer,) = exr.layers(scaled)
    assert layer.channels == ["R", "G", "B"] and layer.depth == "half"
    assert layer.planes[0].shape == (4, 4)
    assert np.allclose(layer.planes[0], 4.0) and np.allclose(layer.planes[2], -1.0)

    turned = ops.image_file(run(ops.rotate_image(render, 45)))
    (layer,) = exr.layers(turned)
    assert layer.channels == ["R", "G", "B", "A"] and layer.planes[3].dtype == np.float16
    assert layer.planes[3][0, 0] == 0 and layer.planes[0][0, 0] == 0
    flipped = exr.layers(ops.image_file(run(ops.flip_image(render, "y"))))[0]
    assert flipped.depth == "half" and np.allclose(flipped.planes[1], 0.5)


def test_the_transform_nodes_chain(tmp_path):
    picture(tmp_path, "shot.png", numbered(40, 20))
    out, _ = run_root(
        [
            node("crop", "image.crop", values={"image": "shot.png", "width": 20}),
            node("turn", "image.rotate", values={"degrees": 90, "expand": True}),
            node("flip", "image.flip", values={"axis": "y"}),
            node("scale", "image.scale", values={"x": 0.5, "y": 0.25}),
            node("info", "image.info"),
        ],
        [
            link("crop", "image", "turn", "image"),
            link("turn", "image", "flip", "image"),
            link("flip", "image", "scale", "image"),
            link("scale", "image", "info", "image"),
            link("info", "width", "out", "width"),
            link("info", "height", "out", "height"),
        ],
        [sock("width", "int"), sock("height", "int")],
        tmp_path,
    )
    assert out == {"width": 10, "height": 5}


def test_srgb_curves_give_the_same_values_for_a_number_and_an_array():
    """One home for sRGB's transfer functions (H109), its known values, each way."""
    known = [(0.0, 0.0), (0.002, 0.002 / 12.92), (0.04045, 0.04045 / 12.92), (0.5, 0.21404114)]
    known += [(0.7353569, 0.5), (1.0, 1.0)]
    for s, linear in known:
        assert srgb.to_linear(s) == pytest.approx(linear, abs=1e-6)
        assert srgb.to_srgb(linear) == pytest.approx(s, abs=1e-6)
    stored = np.array([s for s, _ in known], np.float32)
    made = srgb.to_linear(stored)
    assert made.dtype == np.float32
    assert np.allclose(made, [linear for _, linear in known], atol=1e-6)
    assert np.allclose(srgb.to_srgb(made), stored, atol=1e-6)
    # Made sRGB is clipped first; made linear, below 0 stays straight and past 1 follows the curve.
    assert srgb.to_srgb(-1.0) == 0.0 and srgb.to_srgb(2.0) == pytest.approx(1.0)
    assert np.allclose(srgb.to_srgb(np.array([-1.0, 2.0])), [0.0, 1.0])
    assert srgb.to_linear(-0.1) == pytest.approx(-0.1 / 12.92)
    assert np.allclose(srgb.to_linear(np.array([-0.1, 2.0])), [-0.1 / 12.92, srgb.to_linear(2.0)])
    assert srgb.to_linear(2.0) > 4
