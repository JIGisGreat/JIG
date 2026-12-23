"""MaterialX's patterns and images worked out on geometry
(docs/graph/fields.md#textures-on-geometry): its noise as its GLSL writes it, the nodes it
defines as node graphs worked out as their graphs, an input that reads the geometry when it's
left out given what it reads, a picture sampled as a GPU's sampler does, what can't be worked
out on geometry refused, and the document the 3D Viewer is given. The browser suite compares
each with what Material Preview draws at the same points (`e2e/textures.spec.ts`)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest
from helpers import link, node, sock
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)
from PIL import Image as PILImage
from test_files import run_root
from test_geometry_operations import kept
from test_material_value import doc_of, made, material_ops  # noqa: F401

from jig.fields import Context, evaluated, sources
from jig.fields.evaluate import native
from jig.fields.expanded import Unworkable, expanded
from jig.fields.image_eval import sampled
from jig.fields.noise import cell_noise, hash_int, lattice, perlin
from jig.fields.value import made as field
from jig.geometry import geometry_id, primitives
from jig.geometry.model import Attribute
from jig.geometry.store import from_bytes
from jig.materials import graphs, viewer_document
from jig.srgb import to_linear


def on_uvs(uv) -> Context:
    """A grid's points, each given its own texture coordinates."""
    g = primitives.grid(1.0, 1.0, 2, len(uv) // 2)
    assert g.mesh is not None
    g.mesh.attributes["UVMap"] = Attribute("point", np.asarray(uv, np.float64))
    return Context(g, "point")


def sphere() -> Context:
    from jig.geometry import round as rounded

    return Context(rounded.uv_sphere(16, 8, 1.3), "corner")


def test_perlin_noise_is_zero_on_the_lattice_and_smooth_between():
    p = np.array([[0.0, 0.0, 0.0], [3.0, -2.0, 5.0], [0.5, 0.25, 0.75], [0.5001, 0.25, 0.75]])
    n = perlin(p)[:, 0]
    assert n[0] == n[1] == 0
    assert abs(n[2] - n[3]) < 1e-3 and n[2] != 0
    assert perlin(p, 3).shape == (4, 3)


def test_the_hash_is_lookup3_as_mx_noise_writes_it():
    # Two cells of one row and the same cell twice: the same cell gives the same number.
    cells = hash_int(lattice(np.array([1.5, 1.2, -3.0])), lattice(np.array([2.0, 2.9, 4.0])))
    assert cells[0] == cells[1] != cells[2]
    noise = cell_noise(np.array([[1.5, 2.0], [-3.0, 4.0]]))
    assert ((noise >= 0) & (noise <= 1)).all()


def test_random_float_is_its_node_graph():
    c = sphere()
    x = field("ND_separate3_vector3", in_=field("ND_position_vector3"), output="outx")
    v = field("ND_randomfloat_float", in_=x, min=-1.0, max=2.0, seed=7)
    ours = evaluated(v, c, "float")
    graph = graphs.graphs()["ND_randomfloat_float"]
    assert graph.nodes  # MaterialX defines it by one, which JIG's own matches
    as_graph = expanded(v, lambda d: d != "ND_randomfloat_float" and native(d))
    assert np.allclose(evaluated(as_graph, c, "float"), ours)


def test_a_graph_node_is_its_graphs_nodes():
    uv = [[0.05, 0.05], [0.3, 0.05], [0.05, 0.3], [0.3, 0.3]]
    colours: dict[str, Any] = {"color1": [1.0, 0.0, 0.0], "color2": [0.0, 0.0, 1.0]}
    v = field("ND_checkerboard_color3", uvtiling=[4.0, 4.0], **colours)
    out = evaluated(v, on_uvs(uv), "color3")
    # Tiles (0, 0) and (1, 1) take Colour 2; (1, 0) and (0, 1) Colour 1.
    assert out.tolist() == [[0, 0, 1], [1, 0, 0], [1, 0, 0], [0, 0, 1]]


def test_an_input_left_out_reads_what_materialx_defaults_it_to():
    c = sphere()
    left_out = evaluated(field("ND_noise3d_float"), c, "float")
    given = evaluated(field("ND_noise3d_float", position=field("ND_position_vector3")), c, "float")
    assert np.array_equal(left_out, given) and np.abs(left_out).max() > 0


def test_worley_noise_with_no_jitter_is_the_distance_to_each_cells_middle():
    p = np.array([[0.5, 0.5], [0.2, 0.5], [0.9, 0.9], [0.5, 0.1]])
    c = on_uvs(p)
    out = evaluated(field("ND_worleynoise2d_vector2", jitter=0.0), c, "vector2")
    assert np.allclose(out[:, 0], [0.0, 0.3, np.hypot(0.4, 0.4), 0.4])
    assert np.allclose(out[0, 1], 1.0)


def test_a_node_only_a_material_can_use_is_refused_named():
    c = sphere()
    for v, name in (
        (field("ND_tangent_vector3"), "Tangent Vector"),
        (field("ND_heighttonormal_vector3", in_=0.5), "Height to Normal"),
    ):
        with pytest.raises(Unworkable) as e:
            evaluated(v, c, "vector3")
        assert e.value.values["node"] == name


def unread(ref: str):
    raise AssertionError(f"{ref} isn't read here")


def picture(tmp_path) -> str:
    """A 2×2 picture: red and green above, blue and white below."""
    image = PILImage.new("RGB", (2, 2))
    image.putdata([(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255)])
    path = tmp_path / "four.png"
    image.save(path)
    return str(path)


def test_an_image_is_sampled_v_up_and_made_linear(tmp_path):
    path = picture(tmp_path)
    uv = [[0.25, 0.75], [0.75, 0.75], [0.25, 0.25], [0.75, 0.25], [0.5, 0.75], [1.25, 0.25]]
    v = field("ND_image_color3", file=path, filtertype="linear")
    with sources.reading(unread, Path):
        out = evaluated(v, on_uvs(uv), "color3")
        near = field("ND_image_color3", file=path, filtertype="closest")
        closest = evaluated(near, on_uvs(uv), "color3")
        edge = field("ND_image_color3", file=path, filtertype="linear", uaddressmode="constant",
                     default=[0.1, 0.2, 0.3])  # fmt: skip
        outside = evaluated(edge, on_uvs(uv), "color3")
    assert np.allclose(out[:4], [[1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 1]])
    # Between red and green, blended as stored and made linear after.
    assert np.allclose(out[4], to_linear(np.array([0.5, 0.5, 0.0])))
    assert np.allclose(out[5], out[2])  # periodic
    assert np.allclose(closest[:4], out[:4])
    assert np.allclose(outside[5], [0.1, 0.2, 0.3])


def test_sampling_wraps_mirrors_and_clamps():
    image = np.arange(4, dtype=np.float32).reshape(1, 4, 1).repeat(4, axis=2)
    uv = np.array([[1.125, 0.5], [-0.125, 0.5]])
    none = np.zeros((2, 4))
    get = lambda mode: sampled(image, uv, mode, mode, "closest", none)[:, 0].tolist()  # noqa: E731
    assert get("periodic") == [0, 3]
    assert get("mirror") == [3, 0]
    assert get("clamp") == [3, 0]
    assert get("constant") == [0, 0]


def test_hex_tiling_with_nothing_random_is_the_picture(tmp_path):
    path = picture(tmp_path)
    uv = [[0.25, 0.75], [0.6, 0.4], [0.9, 0.1], [0.1, 0.55]]
    plain = field("ND_image_color3", file=path)
    still = field("ND_hextiledimage_color3", file=path, rotation=0.0, scale=0.0, offset=0.0)
    turned = field("ND_hextiledimage_color3", file=path)
    with sources.reading(unread, Path):
        c = on_uvs(uv)
        expected = evaluated(plain, c, "color3")
        assert np.allclose(evaluated(still, c, "color3"), expected)
        moved = evaluated(turned, c, "color3")
    assert np.isfinite(moved).all() and not np.allclose(moved, expected)


def test_a_texture_moves_points_on_geometry(ops, tmp_path):
    grid = kept(ops, primitives.grid(2.0, 2.0, 9, 9))
    out, _ = run_root(
        [
            node("noise", "material.noise3d", properties={"data_type": "vector3"}),
            node("set", "geometry.set_position", values={"geometry": grid}),
        ],
        [
            link("noise", "out_vector3", "set", "offset"),
            link("set", "geometry", "out", "geometry"),
        ],
        [sock("geometry", "geometry")],
        tmp_path,
        ops=ops,
    )
    found = ops.geometries.find(geometry_id(out["geometry"]["geometry"]))
    moved = from_bytes(found.read_bytes())
    before = from_bytes(ops.geometries.find(geometry_id(grid["geometry"])).read_bytes())
    assert moved.mesh is not None and before.mesh is not None
    offset = moved.mesh.positions - before.mesh.positions
    c = Context(before, "point")
    assert np.allclose(offset, evaluated(field("ND_noise3d_vector3"), c, "vector3"), atol=1e-6)


def test_the_viewers_document_is_z_up_with_its_graphs(ops, tmp_path):
    material = made(
        ops,
        tmp_path,
        [
            node("noise", "material.noise3d", properties={"data_type": "float"}),
            node("grid", "material.grid"),
            node("mix", "math.mix", properties={"data_type": "colour"}),
            node("pbr", "material.open_pbr_surface"),
        ],
        [
            link("noise", "out_float", "pbr", "base_weight"),
            link("grid", "out", "mix", "b_colour"),
            link("mix", "result_colour", "pbr", "base_color"),
            link("pbr", "out", "mat", "surfaceshader"),
        ],
    )
    text = etree.tostring(doc_of(ops, material)).decode()
    shown = etree.fromstring(viewer_document.for_viewer(text).encode())
    noise = shown.find("noise3d")
    assert noise is not None
    turned = shown.find(f"*[@name='{noise.find('input').get('nodename')}']")
    assert turned is not None and turned.tag == "combine3"
    assert {"NG_grid_color3"} <= {g.get("name") for g in shown.iter("nodegraph")}


def test_a_switch_on_constants_works_out_only_what_it_picks():
    picked = expanded(field("ND_unifiednoise3d_float", type=0), native)
    kinds = {n["nodedef"] for n in picked["nodes"].values()}
    assert any(k.startswith("ND_noise3d") for k in kinds)
    others = ("ND_worleynoise3d", "ND_cellnoise3d", "ND_fractal3d")
    assert not any(k.startswith(others) for k in kinds)


def test_an_image_s_file_is_read_in_so_a_changed_picture_is_seen(ops, tmp_path):
    from jig.cache import ResultCache

    path = Path(picture(tmp_path))
    grid = kept(ops, primitives.grid(1.0, 1.0, 2, 2))
    cache = ResultCache()

    def stored() -> np.ndarray:
        out, _ = run_root(
            [
                node(
                    "img",
                    "material.image",
                    properties={"data_type": "color3"},
                    values={"file": str(path)},
                ),
                node(
                    "store",
                    "geometry.store_named_attribute",
                    values={"geometry": grid, "name": "c"},
                    properties={"data_type": "colour"},
                ),
            ],
            [
                link("img", "out_color3", "store", "value"),
                link("store", "geometry", "out", "geometry"),
            ],
            [sock("geometry", "geometry")],
            tmp_path,
            cache=cache,
            ops=ops,
        )
        found = ops.geometries.find(geometry_id(out["geometry"]["geometry"]))
        g = from_bytes(found.read_bytes())
        assert g.mesh is not None
        return g.mesh.attributes["c"].data

    before = stored()
    PILImage.new("RGB", (2, 2), (0, 0, 0)).save(path)
    after = stored()
    assert not np.allclose(before, after) and np.allclose(after[:, :3], 0)
