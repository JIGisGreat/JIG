"""EXR files (docs/graph/images/image-values.md#exr): read through OpenEXR, single-part, layered and
multi-part, one layer kept by Load Image, described by Image Info, shown as a PNG through the
Standard view transform, and served as half floats for the Image Viewer's Sample."""

import asyncio
import io
from pathlib import Path

import numpy as np
import OpenEXR
import pytest
from helpers import make_ops, state
from PIL import Image
from test_images import client

from jig import exr, images
from jig.operations import Invalid

H, W = 4, 6


def plane(value: float, dtype="f") -> np.ndarray:
    return np.full((H, W), value, dtype)


def layered() -> bytes:
    """A file with its own RGBA in halves, a diffuse layer in floats and a depth."""
    channels = {
        "R": plane(1.0, "e"),
        "G": plane(0.214, "e"),
        "B": plane(0.0, "e"),
        "A": plane(1.0, "e"),
        "diffuse.R": plane(0.2),
        "diffuse.G": plane(0.3),
        "diffuse.B": plane(0.4),
        "depth.Z": plane(9.0),
    }
    out = io.BytesIO()
    OpenEXR.File({"compression": OpenEXR.ZIP_COMPRESSION}, channels).write(out)
    return out.getvalue()


def parts() -> bytes:
    beauty = OpenEXR.Part({"name": "beauty"}, {c: plane(0.5, "e") for c in "RGB"})
    normal = OpenEXR.Part({"name": "normal"}, {c: plane(1.0) for c in "XYZ"})
    out = io.BytesIO()
    OpenEXR.File([beauty, normal]).write(out)
    return out.getvalue()


def test_a_file_s_layers_are_named_by_part_and_prefix():
    found = exr.layers(layered())
    assert [(x.name, x.channels, x.depth) for x in found] == [
        ("", ["R", "G", "B", "A"], "half"),
        ("depth", ["Z"], "float"),
        ("diffuse", ["R", "G", "B"], "float"),
    ]
    assert exr.layer_names(found) == ["depth", "diffuse"]
    assert [x.name for x in exr.layers(parts())] == ["beauty", "normal"]
    assert exr.chosen(exr.layers(parts()), "").name == "beauty"
    with pytest.raises(exr.NotAnExr, match="has no layer specular; its layers are depth, diffuse"):
        exr.chosen(found, "specular")
    with pytest.raises(exr.NotAnExr, match="isn't an EXR JIG reads"):
        exr.layers(exr.MAGIC + b"broken" * 10)


def test_standard_shows_linear_values_as_srgb():
    """Linear 1 is 255, 0.214 is about half (sRGB's 128), past 1 is clipped; alpha is
    straightened; grey and a lone channel are shown grey."""
    shown = exr.picture(exr.chosen(exr.layers(layered()), ""))
    assert shown.mode == "RGB" and shown.format == "EXR"
    r, g, b = shown.getpixel((0, 0))  # type: ignore[misc]
    assert (r, b) == (255, 0) and abs(g - 128) <= 1
    half = exr.Layer("", ["R", "G", "B", "A"], [plane(0.5), plane(0.5), plane(9.0), plane(0.5)])
    assert exr.picture(half).getpixel((0, 0)) == (255, 255, 255, 128)
    assert exr.picture(exr.Layer("", ["Z"], [plane(0.0)])).mode == "L"


def test_load_image_keeps_one_layer_and_image_info_describes_it(tmp_path):
    ops = make_ops(tmp_path)
    (tmp_path / "files").mkdir(exist_ok=True)
    (tmp_path / "files" / "shot.exr").write_bytes(layered())
    (tmp_path / "files" / "passes.exr").write_bytes(parts())
    info = asyncio.run(ops.image_info("shot.exr"))
    assert info["format"] == "exr" and (info["width"], info["height"]) == (W, H)
    assert info["channels"] == "RGBA" and info["depth"] == "half"
    assert info["layers"] == ["depth", "diffuse"] and not info["has_transparency"]

    ref, got = asyncio.run(ops.load_image("shot.exr", layer="diffuse"))
    assert ops.image_file(ref).suffix == ".exr"
    # What's kept is the layer, and the file's layers come with it, to pick another.
    assert (got["channels"], got["depth"]) == ("RGB", "float")
    assert got["layers"] == ["", "depth", "diffuse"]
    assert asyncio.run(ops.image_info(ref))["layers"] == []
    assert got["layer"] == "diffuse"
    assert exr.names_in(parts()) == ["beauty", "normal"]
    assert exr.names_in(layered()) == ["", "depth", "diffuse"]
    kept = exr.layers(ops.image_file(ref).read_bytes())
    assert len(kept) == 1 and np.allclose(kept[0].planes[0], 0.2)
    ref, got = asyncio.run(ops.load_image("passes.exr"))
    assert got["channels"] == "RGB" and got["depth"] == "half" and got["layer"] == "beauty"
    assert asyncio.run(ops.load_image("shot.exr"))[1]["layer"] == ""
    _, got = asyncio.run(ops.load_image("passes.exr", layer="normal"))
    assert got["channels"] == "XYZ"
    # A single-layer file is kept as it is.
    single = ops.image_file(ref).read_bytes()
    (tmp_path / "files" / "one.exr").write_bytes(single)
    again, _ = asyncio.run(ops.load_image("one.exr"))
    assert again == ref

    # One layer of its own name is kept without its prefix, so the reference has no layers.
    prefixed = io.BytesIO()
    OpenEXR.File(
        {"compression": OpenEXR.ZIP_COMPRESSION}, {f"diffuse.{c}": plane(0.2) for c in "RGB"}
    ).write(prefixed)
    (tmp_path / "files" / "diffuse.exr").write_bytes(prefixed.getvalue())
    alone, _ = asyncio.run(ops.load_image("diffuse.exr"))
    assert asyncio.run(ops.image_info(alone))["layers"] == []
    assert exr.layers(ops.image_file(alone).read_bytes())[0].channels == ["R", "G", "B"]

    with pytest.raises(Invalid, match="has no layer nope"):
        asyncio.run(ops.load_image("shot.exr", layer="nope"))
    with pytest.raises(Invalid, match="a reference is one already"):
        asyncio.run(ops.load_image(ref, layer="diffuse"))
    (tmp_path / "files" / "a.png").write_bytes(images.for_browser(single))
    with pytest.raises(Invalid, match="isn't an EXR, so it has no layers"):
        asyncio.run(ops.load_image("a.png", layer="diffuse"))


def test_an_exr_is_served_as_a_png_a_thumbnail_and_half_floats(tmp_path):
    c = client(tmp_path)
    ops = state(c).ops
    found = images.image_id(ops.keep_image(layered(), "shot.exr", layer="diffuse"))
    res = c.get(f"/api/images/{found}")
    assert res.status_code == 200 and res.headers["content-type"] == "image/png"
    with Image.open(io.BytesIO(res.content)) as shown:
        assert shown.size == (W, H) and shown.mode == "RGB"
    assert c.get(f"/api/images/{found}?size=64").status_code == 200
    res = c.get(f"/api/images/{found}/pixels")
    assert res.status_code == 200
    assert (res.headers["x-width"], res.headers["x-height"]) == (str(W), str(H))
    values = np.frombuffer(res.content, "<f2").reshape(H, W, 4)
    assert np.allclose(values[0, 0], [0.2, 0.3, 0.4, 1.0], atol=1e-3)
    png = images.image_id(ops.keep_image(images.for_browser(layered())))
    assert c.get(f"/api/images/{png}/pixels").status_code == 400
    # Saved as a PNG, through Standard.
    saved = asyncio.run(ops.save_image(images.PREFIX + str(found), name="out", format="png"))
    with Image.open(saved) as out:
        assert out.size == (W, H)


def test_a_float_tiff_is_served_as_half_floats_and_a_thumbnail_of_its_values(tmp_path):
    c = client(tmp_path)
    ops = state(c).ops
    ramp = np.tile(np.linspace(0.0, 2.0, 64, dtype=np.float32), (32, 1))
    out = io.BytesIO()
    Image.fromarray(ramp, "F").save(out, "TIFF")
    found = images.image_id(ops.keep_image(out.getvalue(), "ramp.tiff"))
    assert asyncio.run(ops.image_info(images.PREFIX + str(found)))["depth"] == "float"
    res = c.get(f"/api/images/{found}/pixels")
    assert res.status_code == 200
    values = np.frombuffer(res.content, "<f2").reshape(32, 64, 4)
    assert np.allclose(values[0, -1], [2.0, 2.0, 2.0, 1.0], atol=1e-2)
    res = c.get(f"/api/images/{found}?size=64")
    with Image.open(io.BytesIO(res.content)) as small:
        assert np.asarray(small.convert("L")).max() == 255  # past 1 is white, not black


def test_the_image_nodes_take_a_layer(tmp_path):
    from helpers import link, node, sock
    from test_files import run_root

    (tmp_path / "files").mkdir()
    (tmp_path / "files" / "shot.exr").write_bytes(layered())
    out, _ = run_root(
        [
            node("load", "image.load", values={"path": "shot.exr", "layer": "depth"}),
            node("info", "image.info", values={"image": "shot.exr"}),
            node("kept", "image.info"),
        ],
        [
            link("load", "image", "kept", "image"),
            link("info", "layers", "out", "layers"),
            link("kept", "channels", "out", "channels"),
            link("kept", "depth", "out", "depth"),
        ],
        [sock("layers", "json"), sock("channels", "string"), sock("depth", "string")],
        tmp_path,
    )
    assert out == {"layers": ["depth", "diffuse"], "channels": "Z", "depth": "float"}


def _saved(path) -> tuple[exr.Layer, object]:
    path = Path(path)
    found = OpenEXR.File(str(path), separate_channels=True)
    return exr.layers(path)[0], found.parts[0].header["compression"]


def test_save_image_writes_an_exr_of_a_depth_and_compression(tmp_path):
    """An EXR keeps its values at the depth asked for; a picture's colour is made linear and
    premultiplied, so sRGB's 128 is about 0.216; a float TIFF saved as a PNG goes through
    Standard, as an EXR does; a bad Depth or Compression is refused."""
    ops = make_ops(tmp_path)
    files = tmp_path / "files"
    files.mkdir(exist_ok=True)
    (files / "shot.exr").write_bytes(layered())
    out = asyncio.run(ops.save_image("shot.exr", "out", "shot", format="exr", depth="float"))
    assert out.name == "shot.exr"
    layer, compression = _saved(out)
    assert layer.channels == ["R", "G", "B", "A"] and layer.depth == "float"
    assert compression == OpenEXR.ZIP_COMPRESSION
    assert np.allclose(layer.planes[1], 0.214, atol=1e-3)

    Image.new("RGBA", (W, H), (128, 255, 0, 128)).save(files / "half.png")
    for kind, made in (("piz", OpenEXR.PIZ_COMPRESSION), ("dwaa", OpenEXR.DWAA_COMPRESSION)):
        out = asyncio.run(
            ops.save_image("half.png", "out", f"half-{kind}", format="exr", compression=kind)
        )
        layer, compression = _saved(out)
        assert compression == made and layer.depth == "half"
    out = asyncio.run(ops.save_image("half.png", "out", "half", format="exr", compression="none"))
    layer, compression = _saved(out)
    assert compression == OpenEXR.NO_COMPRESSION and layer.channels == ["R", "G", "B", "A"]
    alpha = 128 / 255
    r, g, b, a = (float(p[0, 0]) for p in layer.planes)
    assert abs(a - alpha) < 1e-3 and abs(g - alpha) < 1e-3 and b == 0
    assert abs(r - 0.2158 * alpha) < 1e-3

    Image.fromarray(np.full((H, W), 0.214, np.float32), "F").save(files / "grey.tiff")
    out = asyncio.run(ops.save_image("grey.tiff", "out", "grey", format="png"))
    with Image.open(out) as shown:
        assert shown.mode == "L" and abs(shown.getpixel((0, 0)) - 128) <= 1  # type: ignore[operator]

    with pytest.raises(Invalid, match="Depth is one of half, float, not 'deep'"):
        asyncio.run(ops.save_image("half.png", "out", "x", format="exr", depth="deep"))
    with pytest.raises(Invalid, match="Compression is one of zip, piz, dwaa, none, not 'rar'"):
        asyncio.run(ops.save_image("half.png", "out", "x", format="exr", compression="rar"))
    # Depth and Compression are an EXR's alone.
    asyncio.run(ops.save_image("half.png", "out", "x", format="png", depth="deep"))


def test_save_image_endpoint_takes_an_exr_s_settings(tmp_path):
    c = client(tmp_path)
    found = images.image_id(state(c).ops.keep_image(layered(), "shot.exr"))
    body = {"path": "saved.exr", "format": "exr", "depth": "float", "compression": "piz"}
    res = c.post(f"/api/images/{found}/save", json=body)
    assert res.status_code == 200, res.text
    layer, compression = _saved(res.json()["path"])
    assert layer.depth == "float" and compression == OpenEXR.PIZ_COMPRESSION
