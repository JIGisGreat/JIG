"""Materials merged with JIG's nodes (docs/nodes/materials.md#merged-with-jigs-nodes): JIG's
math and colour nodes giving a shader value when one comes in, the colour nodes and Mix on
values as Blender's, and fields written into a material and what they read stored by Set
Material (docs/graph/fields.md#fields-into-materials). The format's step from MaterialX's own is
`test_migrate_materials.py`'s."""

from __future__ import annotations

import colorsys
import math

import numpy as np
import pytest
from helpers import link, node, sock
from test_files import run_root
from test_geometry_operations import kept
from test_material_value import doc_of, made, material_ops  # noqa: F401

from jig import default_registry
from jig.fields import Context, evaluated
from jig.geometry import geometry_id, primitives
from jig.geometry.store import from_bytes
from jig.operations.node_types import NodeTypeOps
from jig.srgb import to_linear, to_srgb


def hexed(rgb, a=1.0) -> str:
    return "#" + "".join(f"{round(to_srgb(c) * 255):02x}" for c in rgb) + f"{round(a * 255):02x}"


def linear(h: str) -> list[float]:
    return [to_linear(int(h[k : k + 2], 16) / 255) for k in (1, 3, 5)]


def one(tmp_path, kind, values, out, properties=None, socket="colour"):
    got, _ = run_root(
        [node("n", kind, values=values, properties=properties or {})],
        [link("n", out, "out", "v")],
        [sock("v", socket)],
        tmp_path,
    )
    return got["v"]


A, B = "#ff8020ff", "#3060c080"


def each(f):
    """Blender's blend of each channel of A and B, by a factor."""
    return lambda a, b, fac: [f(x, y, fac) for x, y in zip(a, b, strict=True)]


@pytest.mark.parametrize(
    ("blend", "expect"),
    [
        ("multiply", each(lambda x, y, f: x * (1 - f + f * y))),
        ("screen", each(lambda x, y, f: 1 - (1 - f + f * (1 - y)) * (1 - x))),
        ("lighten", each(lambda x, y, f: x + f * (max(x, y) - x))),
        ("linear_light", each(lambda x, y, f: x + f * (2 * (y - 0.5)))),
        (
            "overlay",
            lambda a, b, f: [
                x * (1 - f + 2 * f * y) if x < 0.5 else 1 - (1 - f + 2 * f * (1 - y)) * (1 - x)
                for x, y in zip(a, b, strict=True)
            ],
        ),
        (
            "hue",
            lambda a, b, f: [
                x + f * (c - x)
                for x, c in zip(
                    a,
                    colorsys.hsv_to_rgb(colorsys.rgb_to_hsv(*b)[0], *colorsys.rgb_to_hsv(*a)[1:]),
                    strict=True,
                )
            ],
        ),
    ],
)
def test_mix_blends_colours_as_blender(tmp_path, blend, expect):
    got = one(
        tmp_path,
        "math.mix",
        {"blend_type": blend, "factor": 0.7, "a_colour": A, "b_colour": B},
        "result_colour",
        {"data_type": "colour"},
    )
    want = [min(max(c, 0.0), 1.0) for c in expect(linear(A), linear(B), 0.7)]
    assert np.allclose(linear(got), want, atol=0.006)
    assert got.endswith("ff")  # A's alpha


def test_the_colour_nodes_on_values_are_blenders(tmp_path):
    c = linear(A)
    hsv = one(
        tmp_path,
        "math.hue_saturation_value",
        {"hue": 0.7, "saturation": 0.5, "colour": A},
        "result",
    )
    h, s, v = colorsys.rgb_to_hsv(*c)
    assert np.allclose(linear(hsv), colorsys.hsv_to_rgb((h + 0.2) % 1, s * 0.5, v), atol=0.006)
    bright = one(
        tmp_path, "math.bright_contrast", {"colour": A, "bright": 0.1, "contrast": 0.5}, "result"
    )
    assert np.allclose(linear(bright), [min(max(1.5 * x - 0.15, 0), 1) for x in c], atol=0.006)
    inverted = one(tmp_path, "math.invert_colour", {"factor": 0.5, "colour": A}, "result")
    assert np.allclose(linear(inverted), [0.5 for _ in c], atol=0.006)
    combined = one(
        tmp_path,
        "math.combine_colour",
        {"mode": "hsl", "red": 0.3, "green": 0.6, "blue": 0.4},
        "colour",
    )
    assert np.allclose(linear(combined), colorsys.hls_to_rgb(0.3, 0.4, 0.6), atol=0.006)
    green = one(
        tmp_path,
        "math.separate_colour",
        {"mode": "hsv", "colour": combined},
        "green",
        socket="float",
    )
    assert green == pytest.approx(colorsys.rgb_to_hsv(*linear(combined))[1], abs=1e-6)
    mixed = one(
        tmp_path,
        "math.mix",
        {"factor": 0.25, "a_float": 2.0, "b_float": 6.0},
        "result_float",
        socket="float",
    )
    assert mixed == pytest.approx(3.0)


def test_math_has_blenders_inverse_sines_and_floored_modulo(tmp_path):
    def math_of(op, a, b=0.5):
        return one(
            tmp_path, "math.math", {"operation": op, "a": a, "b": b}, "result", socket="float"
        )

    assert math_of("arcsine", 0.5) == pytest.approx(math.asin(0.5))
    assert math_of("arccosine", 2.0) == 0.0  # Blender's 0 outside -1 to 1
    assert math_of("arctan2", 1.0, -1.0) == pytest.approx(math.atan2(1, -1))
    assert math_of("floored_modulo", -1.0, 3.0) == pytest.approx(2.0)


def test_jigs_nodes_give_a_shader_value_written_into_the_material(ops, tmp_path):
    material = made(
        ops,
        tmp_path,
        [
            node("noise", "material.noise3d", properties={"data_type": "float"}),
            node("times", "math.math", values={"operation": "multiply", "b": 2.0}),
            node("mix", "math.mix", values={"a_colour": A}, properties={"data_type": "colour"}),
            node("pbr", "material.open_pbr_surface"),
        ],
        [
            link("noise", "out_float", "times", "a"),
            link("times", "result", "mix", "factor"),
            link("mix", "result_colour", "pbr", "base_color"),
            link("pbr", "out", "mat", "surfaceshader"),
        ],
    )
    xml = doc_of(ops, material)
    kinds = {el.tag for el in xml}
    assert {"noise3d", "multiply", "mix", "open_pbr_surface", "surfacematerial"} <= kinds
    assert "fields" not in material  # nothing a material can't read


def test_what_a_material_cant_read_is_stored_by_set_material(ops, tmp_path):
    grid = kept(ops, primitives.grid(2.0, 1.0, 3, 2))
    material = made(
        ops,
        tmp_path,
        [
            node("index", "geometry.index"),
            node("times", "math.math", values={"operation": "multiply", "b": 0.1}),
            node("pbr", "material.open_pbr_surface"),
        ],
        [
            link("index", "index", "times", "a"),
            link("times", "result", "pbr", "base_weight"),
            link("pbr", "out", "mat", "surfaceshader"),
        ],
    )
    (name,) = material["fields"]
    xml = doc_of(ops, material)
    read = next(el for el in xml if el.tag == "geompropvalue")
    assert read.find("input[@name='geomprop']").get("value") == name
    out, _ = run_root(
        [node("set", "geometry.set_material", values={"geometry": grid, "material": material})],
        [link("set", "geometry", "out", "geometry")],
        [sock("geometry", "geometry")],
        tmp_path,
        ops=ops,
    )
    found = ops.geometries.find(geometry_id(out["geometry"]["geometry"]))
    g = from_bytes(found.read_bytes())
    assert g.mesh is not None
    stored = g.mesh.attributes[name]
    assert stored.domain == "point" and list(stored.data) == list(range(6))
    assert list(evaluated(made_reading(name), Context(g, "point"), "float")) == list(range(6))


def made_reading(name: str):
    from jig.fields import made as field

    return field("ND_geompropvalue_float", geomprop=name)


def test_merged_nodes_are_legacy_and_not_found():
    reg = default_registry()
    assert reg.nodes["material.add"].legacy and not reg.nodes["material.noise3d"].legacy
    ops = NodeTypeOps.__new__(NodeTypeOps)
    ops.registry = reg
    assert "material.add" not in [n["id"] for n in ops.find_node_types("add", limit=200)]


def test_a_chain_of_overlays_is_each_node_once():
    """A node an operation uses twice is one node linked twice (H114): twenty Overlays in a row,
    each about ten times the nodes before it written as a tree, grow by the same nodes each, and
    are worked out, kept and written as a material in a moment."""
    import json
    import time

    from jig.fields.colour_ops import mix_colour
    from jig.fields.scalar_ops import INTEGER
    from jig.fields.value import made as field
    from jig.fields.value import retyped
    from jig.materials import document
    from jig.materials import values as mx

    c = field("ND_convert_vector3_color4", in_=field("ND_position_vector3"))
    sizes = []
    for _ in range(20):
        c = mix_colour("overlay", 0.5, c, [0.2, 0.3, 0.4, 1.0], False, False)
        sizes.append(len(c["nodes"]))
    steps = {b - a for a, b in zip(sizes, sizes[1:], strict=False)}
    assert len(steps) == 1 and sizes[-1] < 1000  # linear: the same nodes for each Overlay
    assert len(json.dumps(c)) < 400_000
    n = field("JIG_index_integer")
    for _ in range(30):  # each Integer Divide reads what it's given three times
        n = INTEGER["divide"](n, 2, 0)
    assert len(n["nodes"]) < 30 * 10
    lots = primitives.points(100_000, np.zeros(3), 0.0)
    halved = evaluated(n, Context(lots, "point"), "integer")
    assert not halved.any() and halved.shape == (100_000,)

    started = time.perf_counter()
    rng = np.random.default_rng(1)
    placed = primitives.points(100_000, rng.random((100_000, 3)), 0.0)
    got = evaluated(c, Context(placed, "point"), "color4")
    assert got.shape == (100_000, 4) and np.isfinite(got).all()
    shader = mx.node_value(
        "ND_open_pbr_surface_surfaceshader", {"base_color": retyped(c, "color3")}
    )
    material = mx.node_value("ND_surfacematerial", {"surfaceshader": shader})
    assert len(document.parsed(document.written(material))) == len(material["nodes"])
    assert time.perf_counter() - started < 10


def test_a_field_kept_as_a_tree_is_read_as_a_graph():
    """A material value's fields kept before H114 were trees, each input its node in full."""
    from jig.fields.value import made as field
    from jig.materials import store

    position = {"nodedef": "ND_position_vector3", "inputs": {}, "output": "out"}
    tree = {"nodedef": "ND_add_vector3", "inputs": {"in1": position, "in2": position}}
    value = {"material": "material:x", "fields": {"field_a": {"field": tree, "type": "vector3"}}}
    graph = field(
        "ND_add_vector3", in1=field("ND_position_vector3"), in2=field("ND_position_vector3")
    )
    assert store.reads_of(value) == {"field_a": (graph, "vector3")}
    assert len(graph["nodes"]) == 2
