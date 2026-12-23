"""Images' annotation layers (docs/editors/annotations.md#on-an-image): `annotations` (layers
checked, kept and drawn into pixels), their operations, endpoints and nodes."""

from __future__ import annotations

import asyncio

import numpy as np
import pytest
from helpers import link, make_ops, node, sock, state
from test_files import run_root
from test_image_edits import exr_file, picture, pixels
from test_images import client

from jig import annotations, image_edits
from jig.image_edits import Planes, Unworkable
from jig.operations import Invalid, NotFound

RED = {"name": "Red", "colour": "#ff0000", "thickness": 2, "strokes": [[2, 5, 8, 5]]}


def grey(size: int = 10, value: int = 0) -> Planes:
    return Planes([np.full((size, size), value, np.uint8)], ["Y"], False)


def test_layers_are_checked_and_given_their_defaults():
    got = annotations.checked('[{"strokes": [[1, 2]]}, {"name": "Note"}, {"name": "Note"}]')
    assert [g["name"] for g in got] == ["Note", "Note.001", "Note.002"]
    assert got[0] == {
        "name": "Note",
        "colour": "#00D3F3",
        "thickness": 3.0,
        "opacity": 1.0,
        "hidden": False,
        "strokes": [[1.0, 2.0, 1.0, 2.0]],  # a lone point kept twice, a dot
    }
    one = annotations.checked({"colour": "#abc", "thickness": 40, "opacity": -1})
    assert one[0]["colour"] == "#AABBCC" and one[0]["thickness"] == 10 and one[0]["opacity"] == 0
    assert annotations.checked("") == []
    for bad in (
        '{"strokes": [[1, 2, 3]]}',
        '[{"colour": "red"}]',
        "[1]",
        "{",
        '[{"opacity": "x"}]',
    ):
        with pytest.raises(Unworkable):
            annotations.checked(bad)


def test_the_store_keeps_each_image_s_layers_and_none_removes_them(tmp_path):
    store = annotations.AnnotationStore(tmp_path / "annotations")
    assert store.read("image:abc") == []
    store.write("image:abc", annotations.checked([RED]))
    store.write("/files/a.png", annotations.checked([{"name": "A"}]))
    assert store.read("image:abc")[0]["name"] == "Red"
    assert store.read("/files/a.png")[0]["name"] == "A"
    store.write("image:abc", [])
    assert store.read("image:abc") == [] and len(list((tmp_path / "annotations").iterdir())) == 1


def test_a_stroke_is_drawn_where_y_counts_from_the_bottom():
    made = annotations.draw(grey(), annotations.checked([RED]))
    assert made.names == ["R", "G", "B"]  # a grey made colour
    r, g, b = (p for p in made.planes)
    # Y 5 from the bottom of 10 is the boundary between rows 4 and 5 from the top.
    assert (r[4, 5], g[4, 5], b[4, 5]) == (255, 0, 0)
    assert (r[5, 5], g[5, 5]) == (255, 0)
    assert r[0, 5] == 0 and r[9, 5] == 0 and r[4, 0] == 0  # nothing far off
    assert 0 < r[4, 1] < 255  # the round end, antialiased


def test_hidden_layers_aren_t_drawn_and_opacity_fades_a_layer():
    image = grey()
    assert annotations.draw(image, annotations.checked([{**RED, "hidden": True}])) is image
    assert (
        annotations.draw(image, annotations.checked([{**RED, "strokes": [[50, 50, 60, 60]]}]))
        is image
    )
    half = annotations.draw(image, annotations.checked([{**RED, "opacity": 0.5}]))
    assert half.planes[0][4, 5] == 128
    # The last layer is on top.
    blue = {**RED, "name": "Blue", "colour": "#0000FF"}
    both = annotations.draw(image, annotations.checked([RED, blue]))
    assert (both.planes[0][4, 5], both.planes[2][4, 5]) == (0, 255)


def test_a_transparent_picture_gains_the_strokes_alpha():
    clear = Planes([np.zeros((10, 10), np.uint8) for _ in range(4)], ["R", "G", "B", "A"], False)
    made = annotations.draw(clear, annotations.checked([RED]))
    r, _, _, a = made.planes
    assert (r[4, 5], a[4, 5]) == (255, 255) and a[0, 0] == 0


def test_an_exr_is_drawn_in_linear_light(tmp_path):
    image = image_edits.read(tmp_path / "files" / exr_file(tmp_path))
    made = annotations.draw(
        image, annotations.checked([{**RED, "colour": "#BC0000", "opacity": 0.5}])
    )
    assert made.exr and made.planes[0].dtype == np.float16
    # sRGB 188 is 0.5 linear: half of it over half of 4.
    assert float(made.planes[0][3, 4]) == pytest.approx(0.5 * 0.5 + 4.0 * 0.5, abs=0.01)
    assert float(made.planes[0][0, 0]) == 4.0


def test_the_operations_keep_a_file_s_by_its_path_and_a_reference_s_by_its_id(tmp_path):
    ops = make_ops(tmp_path)
    heard: list[dict] = []
    ops.listeners.add(heard.append)
    picture(tmp_path, "shot.png", np.zeros((10, 10, 3), np.uint8))
    assert ops.read_annotations("shot.png") == []
    assert ops.write_annotations("shot.png", [RED]) == "shot.png"
    key = str(tmp_path / "files" / "shot.png")
    assert heard[-1]["what"] == "annotations" and heard[-1]["key"] == key
    assert ops.read_annotations(key)[0]["name"] == "Red"  # the same file, by its whole path
    ref, _ = asyncio.run(ops.load_image("shot.png"))
    assert ops.read_annotations(ref) == []  # a reference is its own
    drawn = asyncio.run(ops.draw_annotations("shot.png"))
    assert tuple(pixels(ops, drawn)[4, 5]) == (255, 0, 0)
    given = asyncio.run(ops.draw_annotations(ref, [{**RED, "colour": "#00FF00"}]))
    assert tuple(pixels(ops, given)[4, 5]) == (0, 255, 0)
    assert asyncio.run(ops.draw_annotations(ref)) == ref  # none: the same reference
    with pytest.raises(Invalid):
        ops.write_annotations("shot.png", [{"strokes": "no"}])
    with pytest.raises(NotFound):
        ops.read_annotations("gone.png")


def test_the_endpoints_read_and_write_them(tmp_path):
    c = client(tmp_path)
    picture(tmp_path, "shot.png", np.zeros((4, 4, 3), np.uint8))
    assert c.get("/api/annotations", params={"image": "shot.png"}).json() == {"layers": []}
    res = c.put(
        "/api/annotations", json={"image": "shot.png", "layers": [{"name": "A"}, {"name": "A"}]}
    )
    assert res.status_code == 200, res.text
    assert [la["name"] for la in res.json()["layers"]] == ["A", "A.001"]
    assert state(c).ops.read_annotations("shot.png")[1]["name"] == "A.001"
    assert (
        c.put("/api/annotations", json={"image": "shot.png", "layers": [{"colour": 1}]}).status_code
        == 400
    )


def test_the_annotation_nodes_write_read_and_draw(tmp_path):
    picture(tmp_path, "shot.png", np.zeros((10, 10, 3), np.uint8))
    nodes = [
        node("write", "image.write_annotations", values={"image": "shot.png", "layers": [RED]}),
        node("read", "image.read_annotations"),
        node("draw", "image.draw_annotations"),
    ]
    links = [
        link("write", "image", "read", "image"),
        link("write", "image", "draw", "image"),
        link("draw", "image", "out", "image"),
        link("read", "layers", "out", "layers"),
    ]
    out, _ = run_root(nodes, links, [sock("image", "image"), sock("layers", "json")], tmp_path)
    assert out["layers"][0]["name"] == "Red"
    assert tuple(pixels(make_ops(tmp_path), out["image"])[4, 5]) == (255, 0, 0)
