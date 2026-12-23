"""Blender's attribute nodes (docs/nodes/geometry/attributes-and-shading.md#attributes): Store Named
Attribute, Remove Named Attribute, Attribute Statistic and Domain Size, as Blender's store, remove
and read."""

from __future__ import annotations

import numpy as np
import pytest
from helpers import link, node, sock
from test_files import run_root
from test_geometry_operations import kept, operations_ops, placed, ran  # noqa: F401

from jig.executor import NodeError
from jig.geometry import Attribute, Geometry, Instances, Mesh, named, primitives


def cube():
    return primitives.cube(np.ones(3), 2, 2, 2)


def mesh(g: Geometry) -> Mesh:
    assert g.mesh is not None
    return g.mesh


def instances(g: Geometry) -> Instances:
    assert g.instances is not None
    return g.instances


def stored(ops, tmp_path, geometry, **values):
    values = {"geometry": kept(ops, geometry), **values}
    props = {"data_type": values.pop("data_type", "float")}
    n = node("n", "geometry.store_named_attribute", values=values, properties=props)
    return ran(ops, tmp_path, [n], [])


def test_store_named_attribute_gives_every_element_the_value(ops, tmp_path):
    _, made = stored(ops, tmp_path, cube(), name="heat", value=2.5, domain="face")
    a = mesh(made).attributes["heat"]
    assert a.domain == "face" and a.data.dtype == np.float32 and a.data.tolist() == [2.5] * 6
    _, made = stored(ops, tmp_path, cube(), name="Colour", value="#ff000080",
                     domain="corner", data_type="colour")  # fmt: skip
    a = mesh(made).attributes["Colour"]
    assert a.data.shape == (24, 4) and np.allclose(a.data[0], [1, 0, 0, 128 / 255])
    _, made = stored(ops, tmp_path, cube(), name="on", value=True, domain="edge",
                     data_type="bool")  # fmt: skip
    assert mesh(made).attributes["on"].data.dtype == np.bool_
    assert mesh(made).attributes["on"].data.all() and len(mesh(made).attributes["on"].data) == 12


def test_storing_replaces_one_of_that_name_in_another_domain(ops, tmp_path):
    g = cube()
    mesh(g).attributes["w"] = Attribute("point", np.arange(8, dtype=np.int32))
    _, made = stored(ops, tmp_path, g, name="w", value=[1, 2], domain="face",
                     data_type="vector2")  # fmt: skip
    a = mesh(made).attributes["w"]
    assert a.domain == "face" and a.data.shape == (6, 2) and np.allclose(a.data, [1, 2])


def test_storing_reaches_what_instances_place_or_the_instances_themselves(ops, tmp_path):
    two = placed(cube(), [[0, 0, 0], [5, 0, 0]])
    _, made = stored(ops, tmp_path, two, name="k", value=3, domain="point", data_type="int")
    ref = instances(made).references[0]
    assert mesh(ref).attributes["k"].data.tolist() == [3] * 8
    assert "k" not in instances(made).attributes
    _, made = stored(ops, tmp_path, two, name="k", value=[0, 0, 1], domain="instance",
                     data_type="vector3")  # fmt: skip
    assert np.allclose(instances(made).attributes["k"].data, [[0, 0, 1]] * 2)
    assert "k" not in mesh(instances(made).references[0]).attributes


def test_empty_name_changes_nothing_and_built_ins_keep_their_kind(ops, tmp_path):
    value = kept(ops, cube())
    n = node("n", "geometry.store_named_attribute", values={"geometry": value, "name": " "})
    out, _ = run_root([n], [link("n", "geometry", "out", "geometry")],
                      [sock("geometry", "geometry")], tmp_path, ops=ops)  # fmt: skip
    assert out["geometry"] == value
    with pytest.raises(NodeError, match="position"):
        stored(ops, tmp_path, cube(), name="position", value=1.0, domain="point")
    _, made = stored(ops, tmp_path, cube(), name="position", value=[0, 0, 1], domain="point",
                     data_type="vector3")  # fmt: skip
    assert np.allclose(mesh(made).positions, [0, 0, 1])


def removed(ops, tmp_path, geometry, **values):
    values = {"geometry": kept(ops, geometry), **values}
    return ran(ops, tmp_path, [node("n", "geometry.remove_named_attribute", values=values)], [])


def test_remove_named_attribute_exactly_or_by_a_wildcard(ops, tmp_path):
    g = cube()
    for name in ("UVMap", "UV_two", "heat"):
        mesh(g).attributes[name] = Attribute("point", np.zeros(8, np.float32))
    _, made = removed(ops, tmp_path, g, name="heat")
    assert set(mesh(made).attributes) == {"position", "UVMap", "UV_two", "sharp_face"}
    _, made = removed(ops, tmp_path, g, name="UV*", pattern_mode="wildcard")
    assert set(mesh(made).attributes) == {"position", "heat", "sharp_face"}
    # Everything but position, a mesh's own.
    _, made = removed(ops, tmp_path, g, name="*", pattern_mode="wildcard")
    assert set(mesh(made).attributes) == {"position"}
    with pytest.raises(NodeError, match="position"):
        removed(ops, tmp_path, g, name="position")
    with pytest.raises(NodeError, match="one"):
        removed(ops, tmp_path, g, name="*a*", pattern_mode="wildcard")


def test_removing_reaches_instances_and_what_they_place(ops, tmp_path):
    inner = cube()
    mesh(inner).attributes["heat"] = Attribute("point", np.zeros(8, np.float32))
    two = placed(inner, [[0, 0, 0], [5, 0, 0]], {"heat": Attribute("instance", np.ones(2))})
    _, made = removed(ops, tmp_path, two, name="heat")
    assert "heat" not in instances(made).attributes
    assert "heat" not in mesh(instances(made).references[0]).attributes
    # Nothing of the name: the value passes through as it came.
    value = kept(ops, cube())
    n = node("n", "geometry.remove_named_attribute", values={"geometry": value, "name": "x"})
    out, _ = run_root([n], [link("n", "geometry", "out", "geometry")],
                      [sock("geometry", "geometry")], tmp_path, ops=ops)  # fmt: skip
    assert out["geometry"] == value


def test_wildcard_matches_its_one_star_as_any_text():
    match = named.matching("a*z", True)
    assert match("az") and match("abcz") and not match("a") and not match("za")
    assert named.matching("a*", False)("a*") and not named.matching("a*", False)("ab")


def statistic(ops, tmp_path, geometry, data_type="float", name=None, **values):
    """Attribute Statistic's outputs, Attribute read by a Named Attribute called `name`."""
    values = {"geometry": kept(ops, geometry), **values}
    props = {"data_type": data_type}
    nodes = [node("n", "geometry.attribute_statistic", values=values, properties=props)]
    outs = ("mean", "median", "sum", "min", "max", "range", "standard_deviation", "variance")
    links = [link("n", k, "out", k) for k in outs]
    if name is not None:
        nodes.append(node("a", "geometry.named_attribute", values={"name": name}, properties=props))
        links.append(link("a", "attribute", "n", "attribute"))
    out, _ = run_root(nodes, links, [sock(k, data_type) for k in outs], tmp_path, ops=ops)
    return out


def test_attribute_statistic_sums_up_an_attribute(ops, tmp_path):
    line = primitives.line(np.zeros(3), np.array([1.0, 0, 0]), 4)
    mesh(line).attributes["v"] = Attribute("point", np.array([1, 2, 3, 10], np.float32))
    out = statistic(ops, tmp_path, line, name="v")
    assert out["mean"] == 4 and out["median"] == 2.5 and out["sum"] == 16
    assert out["min"] == 1 and out["max"] == 10 and out["range"] == 9
    assert out["variance"] == pytest.approx(12.5)
    assert out["standard_deviation"] == pytest.approx(12.5**0.5)
    # A Vector's are each axis's; position is an attribute as any.
    out = statistic(ops, tmp_path, line, "vector3", name="position")
    assert out["max"] == pytest.approx([3, 0, 0]) and out["mean"] == pytest.approx([1.5, 0, 0])
    # One it hasn't is 0 on every element.
    assert statistic(ops, tmp_path, line, name="nothing")["max"] == 0


def test_statistic_moves_values_to_the_domain_and_reads_only_its_own(ops, tmp_path):
    # Position on the faces is each face's points' mean: the cube's faces' middles.
    out = statistic(ops, tmp_path, cube(), "vector3", name="position", domain="face")
    assert out["max"] == pytest.approx([0.5] * 3) and out["sum"] == pytest.approx([0] * 3)
    # A Vector read as a Float is its mean.
    line = primitives.line(np.zeros(3), np.array([1.0, 0, 0]), 4)
    assert statistic(ops, tmp_path, line, name="position")["max"] == pytest.approx(1)
    # Only the geometry's own: its instances' meshes aren't read, their attributes are.
    two = placed(cube(), [[0, 0, 0], [5, 0, 0]], {"s": Attribute("instance", np.array([1.0, 3]))})
    assert statistic(ops, tmp_path, two, name="position")["max"] == 0
    assert statistic(ops, tmp_path, two, name="s", domain="instance")["mean"] == 2


def test_domain_size_counts_the_geometry_s_own(ops, tmp_path):
    two = placed(cube(), [[0, 0, 0], [5, 0, 0]])
    outs = ("point_count", "edge_count", "face_count", "face_corner_count", "instance_count")
    for g, want in ((cube(), (8, 12, 6, 24, 0)), (two, (0, 0, 0, 0, 2))):
        n = node("n", "geometry.domain_size", values={"geometry": kept(ops, g)})
        out, _ = run_root([n], [link("n", k, "out", k) for k in outs],
                          [sock(k, "int") for k in outs], tmp_path, ops=ops)  # fmt: skip
        assert tuple(out[k] for k in outs) == want
