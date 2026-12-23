"""The material value (docs/nodes/materials.md#the-material-value): Surface Material's output kept
as a MaterialX document, checked against the definitions; Load Material and Save Material, a
material's images beside its file; and a material on the 3D Viewer's preview sphere."""

from __future__ import annotations

import asyncio
import io

import pytest
from helpers import link, make_ops, node, sock
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)
from PIL import Image as PILImage
from test_files import SETTINGS, run_root
from test_geometry import gltf_of

from jig import geometry, references
from jig.materials import document, store
from jig.materials import values as mx
from jig.operations.errors import Invalid


@pytest.fixture(name="ops")
def material_ops(tmp_path):
    return make_ops(tmp_path, SETTINGS)


def png(colour=(255, 0, 0)) -> bytes:
    out = io.BytesIO()
    PILImage.new("RGB", (2, 2), colour).save(out, "PNG")
    return out.getvalue()


def made(ops, tmp_path, nodes, links) -> dict:
    out, _ = run_root(
        [*nodes, node("mat", "material.surfacematerial")],
        [*links, link("mat", "out", "out", "material")],
        [sock("material", "material")],
        tmp_path,
        ops=ops,
    )
    return out["material"]


def doc_of(ops, value):
    found = ops.materials.find(store.material_id(value["material"]))
    assert found is not None
    return etree.fromstring(found.read_bytes())


def test_surface_material_is_a_document_in_the_cache(ops, tmp_path):
    value = made(
        ops,
        tmp_path,
        [
            node("noise", "material.noise2d", properties={"data_type": "float"}),
            node("pbr", "material.open_pbr_surface", values={"base_color": "#ff0000"}),
        ],
        [
            link("noise", "out_float", "pbr", "base_weight"),
            link("pbr", "out", "mat", "surfaceshader"),
        ],
    )
    assert value["surface"] == "material.open_pbr_surface"
    assert value["nodes"] == 2 and value["images"] == []
    assert references.refs_in(str(value)) == {value["material"]}
    doc = doc_of(ops, value)
    assert doc.get("version") == "1.39"
    pbr = doc.find("open_pbr_surface")
    assert pbr.get("name") == "open_pbr_surface1" and pbr.get("type") == "surfaceshader"
    inputs = {i.get("name"): i for i in pbr.iter("input")}
    assert inputs["base_color"].get("value") == "1, 0, 0"
    assert inputs["base_weight"].get("nodename") == "noise2d1"
    material = doc.find("surfacematerial")
    assert material.find("input").get("nodename") == "open_pbr_surface1"
    # Upstream first, the material last.
    assert [el.tag for el in doc] == ["noise2d", "open_pbr_surface", "surfacematerial"]


def test_an_images_file_is_kept_in_the_cache(ops, tmp_path):
    (tmp_path / "files").mkdir(exist_ok=True)
    (tmp_path / "files" / "brick.png").write_bytes(png())
    value = made(
        ops,
        tmp_path,
        [
            node("img", "material.image", values={"file": "brick.png"}),
            node("pbr", "material.open_pbr_surface"),
        ],
        [
            link("img", "out_color3", "pbr", "base_color"),
            link("pbr", "out", "mat", "surfaceshader"),
        ],
    )
    (ref,) = value["images"]
    assert ref.startswith("image:")
    file = doc_of(ops, value).find("image").find("input")
    assert file.get("value") == ref and file.get("colorspace") == "srgb_texture"


def test_a_value_materialx_doesnt_define_is_refused():
    bad = mx.node_value("ND_surfacematerial", {"surfaceshader": mx.node_value("ND_nope", {})})
    with pytest.raises(document.NotMaterial, match="ND_nope"):
        document.written(bad)
    shader = mx.node_value("ND_open_pbr_surface_surfaceshader", {"base_colour": 1.0})
    with pytest.raises(document.NotMaterial, match="base_colour"):
        document.written(mx.node_value("ND_surfacematerial", {"surfaceshader": shader}))
    with pytest.raises(document.NotMaterial, match="Surface Material"):
        document.written(shader)
    tree = {"nodedef": "ND_surfacematerial", "inputs": {}}
    with pytest.raises(document.NotMaterial, match="Surface Material"):
        document.written(tree)  # a value that isn't a graph of nodes


MTLX = """<?xml version="1.0"?>
<materialx version="1.39" fileprefix="textures/">
  <nodegraph name="NG_brick">
    <image name="colour" type="color3">
      <input name="file" type="filename" value="brick.png"/>
    </image>
    <output name="out" type="color3" nodename="colour"/>
  </nodegraph>
  <standard_surface name="SR_brick" type="surfaceshader">
    <input name="base_color" type="color3" nodegraph="NG_brick" output="out"/>
    <input name="specular_roughness" type="float" value="0.7"/>
  </standard_surface>
  <surfacematerial name="M_brick" type="material">
    <input name="surfaceshader" type="surfaceshader" nodename="SR_brick"/>
  </surfacematerial>
</materialx>
"""


def test_load_material_reads_its_images_from_beside_it(ops, tmp_path):
    files = tmp_path / "files"
    (files / "textures").mkdir(parents=True)
    (files / "textures" / "brick.png").write_bytes(png())
    (files / "brick.mtlx").write_text(MTLX)
    value = asyncio.run(ops.load_material("brick.mtlx"))
    assert value["surface"] == "material.standard_surface" and value["nodes"] == 2
    (ref,) = value["images"]
    doc = doc_of(ops, value)
    assert doc.get("fileprefix") is None
    assert doc.find("nodegraph/image/input").get("value") == ref


@pytest.mark.parametrize(
    ("text", "said"),
    [
        (MTLX.replace("standard_surface", "fancy_surface"), "fancy_surface node"),
        (MTLX.replace('name="specular_roughness"', 'name="roughness"'), "no input roughness"),
        (
            MTLX.replace("<surfacematerial", "<!--").replace("</surfacematerial>", "-->"),
            "no material",
        ),
        (MTLX.replace("brick.png", "../brick.png"), "isn't beside it"),
        (MTLX.replace("brick.png", "/etc/brick.png"), "isn't beside it"),
        (MTLX.replace("brick.png", "brick.&lt;UDIM&gt;.png"), "tile or frame"),
        ("<notx/>", "no <materialx>"),
    ],
)
def test_load_material_refuses_what_isnt_one(ops, tmp_path, text, said):
    files = tmp_path / "files"
    (files / "textures").mkdir(parents=True)
    (files / "textures" / "brick.png").write_bytes(png())
    (files / "bad.mtlx").write_text(text)
    with pytest.raises(Invalid, match=said):
        asyncio.run(ops.load_material("bad.mtlx"))


def test_save_material_writes_its_images_beside_it(ops, tmp_path):
    files = tmp_path / "files"
    (files / "textures").mkdir(parents=True)
    (files / "textures" / "brick.png").write_bytes(png())
    (files / "brick.mtlx").write_text(MTLX)
    value = asyncio.run(ops.load_material("brick.mtlx"))
    path, saved = asyncio.run(ops.save_material(value, "out", "wall"))
    assert path == files / "out" / "wall.mtlx" and saved == value
    assert (files / "out" / "wall_colour.png").read_bytes() == png()
    written = etree.fromstring(path.read_bytes())
    assert written.find("nodegraph/image/input").get("value") == "wall_colour.png"
    # Read back, it's the same material.
    assert asyncio.run(ops.load_material("out/wall.mtlx")) == value
    with pytest.raises(Invalid, match="exists"):
        asyncio.run(ops.save_material(value, "out", "wall", if_exists="error"))


def test_a_material_is_shown_on_the_preview_sphere(ops, tmp_path):
    files = tmp_path / "files"
    (files / "textures").mkdir(parents=True)
    (files / "textures" / "brick.png").write_bytes(png())
    (files / "brick.mtlx").write_text(
        MTLX.replace('nodegraph="NG_brick" output="out"', 'value="0.5, 0.25, 1"')
    )
    value = asyncio.run(ops.load_material("brick.mtlx"))
    sphere = asyncio.run(ops.material_sphere(value["material"]))
    (material,) = (gltf_of(m) for m in sphere.mesh.materials)
    pbr = material["pbrMetallicRoughness"]
    assert pbr["baseColorFactor"] == [0.5, 0.25, 1.0, 1.0] and pbr["roughnessFactor"] == 0.7
    assert "sharp_face" not in sphere.mesh.attributes
    glb = asyncio.run(ops.geometry_glb(value["material"]))
    assert glb[:4] == b"glTF"
    info = asyncio.run(ops.geometry_info(value["material"], viewed=True))
    assert info["faces"] == geometry.counts(sphere)["faces"]


def test_a_base_colour_image_is_the_spheres_texture(ops, tmp_path):
    (tmp_path / "files").mkdir(exist_ok=True)
    (tmp_path / "files" / "brick.png").write_bytes(png())
    value = made(
        ops,
        tmp_path,
        [
            node("img", "material.image", values={"file": "brick.png"}),
            node("pbr", "material.open_pbr_surface"),
        ],
        [
            link("img", "out_color3", "pbr", "base_color"),
            link("pbr", "out", "mat", "surfaceshader"),
        ],
    )
    sphere = asyncio.run(ops.material_sphere(value))
    (material,) = (gltf_of(m) for m in sphere.mesh.materials)
    key = value["images"][0].removeprefix("image:")
    assert material["pbrMetallicRoughness"]["baseColorTexture"]["image"] == key
    assert sphere.images[key].mime == "image/png"
