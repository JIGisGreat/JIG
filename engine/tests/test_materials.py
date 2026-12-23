"""MaterialX's definitions as nodes (docs/nodes/materials.md): its libraries kept as data and read
once, a node type for each node, its definitions' types one node with a Type property, and what
the nodes give, shader values, constants made MaterialX's on their way in."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from helpers import link, node, sock
from test_files import run_root

from jig import default_registry
from jig.materials import making, names, values
from jig.materials import value_graph as graph
from jig.materials.definitions import LIBRARIES, VERSION, node_defs
from jig.types import can_convert, convert

SCRIPT = Path(__file__).parents[2] / "scripts" / "materialx-libraries.py"


@pytest.fixture(name="reg", scope="module")
def material_registry():
    return default_registry()


def test_the_libraries_are_the_pinned_release():
    assert (LIBRARIES / "VERSION").read_text().strip() == VERSION
    assert f'VERSION = "{VERSION}"' in SCRIPT.read_text()
    assert "Apache" in (LIBRARIES / "LICENSE").read_text()
    assert not list(LIBRARIES.rglob("*.glsl"))


def test_definitions_are_read_with_what_they_inherit():
    defs = node_defs()
    surface = defs["ND_standard_surface_surfaceshader"]
    assert surface.attrs["inherit"] == "ND_standard_surface_surfaceshader_100"
    names = [p.name for p in surface.inputs]
    assert "base_color" in names and "coat" in names and len(names) == len(set(names))
    # Only default versions: the older Standard Surface isn't one of them.
    assert "ND_standard_surface_surfaceshader_100" not in defs


def test_each_node_is_one_type_its_variants_a_type_property(reg):
    mix = reg.nodes["material.mix"]
    (prop,) = mix.properties
    assert prop.id == "data_type" and prop.default == "color3"
    labels = {o["value"]: o["label"] for o in prop.options}
    assert labels["float"] == "Float" and labels["surfaceshader"] == "Shader"
    assert labels["color3"] == "Colour (Float)" and labels["color3_color3"] == "Colour (Colour)"
    ids = {i.id: i for i in mix.inputs}
    # A port of one type across the variants is one socket; of several, one for each.
    assert "fg_color3" in ids and "fg_surfaceshader" in ids and "mix_float" in ids
    assert ids["fg_float"].usage_by_menu == ("data_type", ["float"])
    assert reg.socket_type(mix, ids["fg_surfaceshader"], {}) == "shader"


def test_the_surfaces_inputs_are_named_as_materialx_names_them(reg):
    spec = reg.nodes["material.open_pbr_surface"]
    assert spec.label == "OpenPBR Surface" and spec.category == "Shader"
    by = {i.id: i for i in spec.inputs}
    assert by["base_color"].name == "Base Colour"
    assert by["base_color"].default == "#e7e7e7ff"  # 0.8 linear, shown sRGB
    assert by["base_metalness"].subtype == "factor"
    assert by["geometry_normal"].hide_value
    assert [o.id for o in spec.outputs] == ["out"]
    assert reg.nodes["material.surfacematerial"].label == "Surface Material"


def test_a_menu_shows_materialx_default_where_it_names_no_values(reg):
    # Image's address modes name no `enumvalues`: the default, periodic, is the option shown.
    by = {i.id: i for i in reg.nodes["material.image"].inputs}
    assert by["uaddressmode"].default == "periodic"
    assert by["filtertype"].default == "linear"


def test_a_model_can_give_a_material():
    from jig.agents import fillable

    assert fillable("material")


def test_every_node_made_is_in_the_material_menu(reg):
    from jig.materials.menus import MENU

    made = {m.id for m in making.made() if not m.legacy}
    assert len(made) > 80 and "material.add" not in made
    placed, stack = [], list(MENU)
    while stack:
        e = stack.pop()
        if isinstance(e, str):
            placed.append(e)
        elif e is not None:
            stack.extend(e[1])
    assert sorted(placed) == sorted(made)
    # In 3D, after Material's own nodes, as Blender's Shader Editor has its headings.
    three_d = next(e for e in reg.menu if isinstance(e, tuple) and e[0] == "3D")
    headings = [e[0] for e in three_d[1] if isinstance(e, tuple)]
    at = headings.index("Material")
    assert headings[at : at + 3] == ["Material", "Shader", "Shader Input"]
    assert MENU[0][1][:4] == [  # type: ignore[index]
        "material.open_pbr_surface",
        "material.standard_surface",
        "material.surface_unlit",
        "material.mix_shader",
    ]


def test_matrices_and_volumes_are_left_out(reg):
    assert "material.transpose" not in reg.nodes  # matrices only
    assert "material.volumematerial" not in reg.nodes
    add = reg.nodes["material.add"]
    assert not any("matrix" in o["value"] for o in add.properties[0].options)


def test_materialx_values_are_jigs_own_sockets(reg):
    """Its value sockets are JIG's, taking fields, its outputs fields; a value into a Shader
    goes through MaterialX's Convert (docs/nodes/materials.md#inputs)."""
    image = reg.nodes["material.image"]
    assert {i.type for i in image.inputs if i.id.startswith("default_")} == {
        "float",
        "colour",
        "vector2",
        "vector3",
        "vector4",
    }
    assert all(o.field == "source" for o in image.outputs)
    image = reg.nodes["material.image"]
    offset = next(i for i in image.inputs if i.id == "frameoffset")
    assert offset.type == "int" and not offset.field  # uniform: one value
    assert next(i for i in image.inputs if i.id == "texcoord").field
    assert can_convert("colour", "shader") and not can_convert("shader", "json")
    given = values.node_value("ND_noise2d_float", {})
    shader = convert(given, "float", "shader")
    assert graph.node_of(shader) == {
        "nodedef": "ND_convert_float_surfaceshader",
        "inputs": {"in": {"nodename": given["nodename"], "output": "out"}},
    }
    assert shader["nodes"][given["nodename"]] == graph.node_of(given)
    assert convert(1.0, "float", "colour") == "#ffffffff"


def test_a_material_is_its_nodes_and_what_was_changed(tmp_path):
    out, _ = run_root(
        [
            node("rough", "input.value", values={"value": 0.25}),
            node("noise", "material.noise2d", properties={"data_type": "float"}),
            node(
                "pbr",
                "material.open_pbr_surface",
                values={"base_color": "#ff0000", "base_metalness": 0.0},
            ),
        ],
        [
            link("rough", "value", "pbr", "specular_roughness"),
            link("noise", "out_float", "pbr", "base_weight"),
            link("pbr", "out", "out", "shader"),
        ],
        [sock("shader", "shader")],
        tmp_path,
    )
    shader = out["shader"]
    assert graph.nodedef_of(shader) == "ND_open_pbr_surface_surfaceshader"
    given = graph.node_of(shader)["inputs"]
    # A colour made linear, a linked Float a constant, what's as the definition has it left out.
    assert given["base_color"] == [1.0, 0.0, 0.0]
    assert given["specular_roughness"] == 0.25
    noise = graph.given(shader, "base_weight")
    assert graph.node_of(noise) == {"nodedef": "ND_noise2d_float", "inputs": {}}
    assert set(given) == {"base_color", "specular_roughness", "base_weight"}


def test_a_float_into_a_colour_goes_through_convert(tmp_path):
    out, _ = run_root(
        [
            node("noise", "material.noise2d", properties={"data_type": "float"}),
            node("pbr", "material.open_pbr_surface"),
        ],
        [link("noise", "out_float", "pbr", "base_color"), link("pbr", "out", "out", "shader")],
        [sock("shader", "shader")],
        tmp_path,
    )
    colour = graph.given(out["shader"], "base_color")
    assert graph.nodedef_of(colour) == "ND_convert_float_color3"
    assert graph.nodedef_of(graph.given(colour, "in")) == "ND_noise2d_float"


def test_menus_give_materialx_its_values(tmp_path):
    from PIL import Image

    (tmp_path / "files").mkdir()
    Image.new("RGB", (2, 2)).save(tmp_path / "files" / "brick.png")
    out, _ = run_root(
        [
            node("gltf", "material.gltf_pbr", values={"alpha_mode": "BLEND"}),
            node("pos", "material.position", values={"space": "world"}),
            node("img", "material.image", values={"file": "brick.png", "uaddressmode": "mirror"}),
            node("pbr", "material.open_pbr_surface"),
        ],
        [
            link("gltf", "out", "out", "shader"),
            link("pos", "out", "pbr", "geometry_normal"),
            link("img", "out_color3", "pbr", "base_color"),
            link("pbr", "out", "out", "pbr"),
        ],
        [sock("shader", "shader"), sock("pbr", "shader")],
        tmp_path,
    )
    assert graph.node_of(out["shader"])["inputs"] == {"alpha_mode": 2}
    pbr = out["pbr"]
    assert graph.node_of(graph.given(pbr, "geometry_normal"))["inputs"] == {"space": "world"}
    # The picture read into the cache, its reference in its place.
    image = graph.given(pbr, "base_color")
    assert graph.nodedef_of(image) == "ND_image_color3" and image["output"] == "out"
    assert graph.node_of(image)["inputs"]["uaddressmode"] == "mirror"
    assert graph.node_of(image)["inputs"]["file"].startswith("image:")


def test_names_and_descriptions_are_canadian(reg):
    american = re.compile("|".join(rf"\b{w}\b" for w in names.SPELLING))
    for spec in reg.nodes.values():
        if not spec.id.startswith("material."):
            continue
        texts = [spec.label, spec.description or ""]
        texts += [s.name for s in [*spec.inputs, *spec.outputs]]
        texts += [s.description or "" for s in spec.inputs]
        for text in texts:
            assert not american.search(text), (spec.id, text)


def test_the_surfaces_inputs_are_in_panels_by_their_folders(reg):
    # docs/nodes/materials.md#panels: each uifolder a panel but the first, its toggle its weight.
    d = reg.descriptor()["nodes"]
    by = {n["id"]: n for n in d}
    openpbr = by["material.open_pbr_surface"]
    panels = {p["id"]: p for p in openpbr["panels"]}
    assert list(panels)[:2] == ["specular", "transmission"] and "base" not in panels
    assert panels["coat"] == {"id": "coat", "name": "Coat", "toggle": "coat_weight"}
    assert "toggle" not in panels["emission"] and "toggle" not in panels["geometry"]
    inputs = {i["id"]: i for i in openpbr["inputs"]}
    assert "panel" not in inputs["base_color"] and inputs["coat_ior"]["panel"] == "coat"
    standard = {p["id"]: p.get("toggle") for p in by["material.standard_surface"]["panels"]}
    assert standard["coat"] == "coat" and standard["thin_film"] is None
    # A folder's name is respelled, and so is its id.
    assert by["material.gltf_colorimage"]["panels"] == [{"id": "colour", "name": "Colour"}]
    # A node of one folder, or none, has no panels.
    assert "panels" not in by["material.mix"] and "panels" not in by["material.image"]
