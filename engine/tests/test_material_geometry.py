"""Materials on geometry (docs/nodes/materials.md#materials-on-geometry): glTF's and OBJ's materials
read as MaterialX documents of glTF PBR and written back as they came, Set Material, and OpenPBR's
and Standard Surface's made glTF's as MaterialX translates them."""

from __future__ import annotations

import asyncio
import json
import struct
from typing import Any

import numpy as np
import pytest
from helpers import link, node, sock
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)
from test_files import run_root
from test_geometry import PNG, cube, first_mesh, gltf_of, kept, load
from test_material_value import MTLX, made, material_ops, png

from jig.geometry import Attribute, Geometry, Mesh, primitives, store
from jig.materials import document, from_gltf, to_gltf, viewer_document
from jig.materials import values as mx

assert material_ops  # the `ops` fixture

TEXTURE = {"image": "0123456789abcdef", "sampler": {}}
EVERYTHING = {
    "name": "Car paint.001",
    "pbrMetallicRoughness": {
        "baseColorFactor": [0.5, 0.25, 1.0, 0.75],
        "baseColorTexture": {
            "image": "0123456789abcdef",
            "sampler": {"wrapS": 33071, "magFilter": 9728},
            "texCoord": 1,
            "extensions": {"KHR_texture_transform": {"offset": [0.5, 0.0], "scale": [2.0, 2.0]}},
        },
        "metallicFactor": 0.5,
        "roughnessFactor": 0.25,
        "metallicRoughnessTexture": TEXTURE,
    },
    "normalTexture": {**TEXTURE, "scale": 2.0},
    "occlusionTexture": {**TEXTURE, "strength": 0.5},
    "emissiveFactor": [1.0, 0.5, 0.0],
    "emissiveTexture": TEXTURE,
    "alphaMode": "MASK",
    "alphaCutoff": 0.25,
    "extensions": {
        "KHR_materials_emissive_strength": {"emissiveStrength": 4.0},
        "KHR_materials_clearcoat": {
            "clearcoatFactor": 1.0,
            "clearcoatRoughnessFactor": 0.5,
            "clearcoatRoughnessTexture": TEXTURE,
            "clearcoatNormalTexture": TEXTURE,
        },
        "KHR_materials_sheen": {"sheenColorFactor": [1.0, 0.0, 0.0], "sheenRoughnessFactor": 0.5},
        "KHR_materials_specular": {"specularFactor": 0.5, "specularTexture": TEXTURE},
        "KHR_materials_transmission": {"transmissionFactor": 0.5},
        "KHR_materials_ior": {"ior": 1.33},
        "KHR_materials_volume": {"thicknessFactor": 0.1, "attenuationColor": [1.0, 0.5, 0.5]},
    },
    "doubleSided": True,
}


def test_a_gltf_material_is_glTF_PBR_and_written_back_as_it_came():
    text = from_gltf.text(EVERYTHING)
    doc = document.parsed(text.encode())
    (surface,) = doc.iter("gltf_pbr")
    material = doc[len(doc) - 1]
    # Its name as MaterialX allows, and as it was.
    assert material.get("name") == "Car_paint_001" and material.get("uiname") == "Car paint.001"
    # One picture's channels (metallic, roughness, the coat's roughness), the picture read once.
    assert len([el for el in doc.iter("gltf_image") if el.get("type") == "vector3"]) == 1
    assert len(list(doc.iter("extract"))) == 3  # its green and blue, and specular's alpha
    assert gltf_of(text) == EVERYTHING
    assert document.summary(doc).images == ["image:0123456789abcdef"]
    assert surface.get("type") == "surfaceshader"


def test_an_unlit_material_and_one_of_glTFs_defaults():
    unlit = {
        "name": "Sky",
        "pbrMetallicRoughness": {"baseColorFactor": [0.5, 0.5, 1.0, 1.0]},
        "extensions": {"KHR_materials_unlit": {}},
        "doubleSided": True,
    }
    doc = document.parsed(from_gltf.text(unlit).encode())
    assert [el.tag for el in doc] == ["surface_unlit", "surfacematerial"]
    assert to_gltf.material(doc) == unlit
    plain = from_gltf.text({})
    # Only what differs from glTF PBR's own defaults is written.
    (surface,) = document.parsed(plain.encode()).iter("gltf_pbr")
    assert list(surface.iter("input")) == []
    assert gltf_of(plain) == {"name": "surfacematerial1", "doubleSided": True}


def test_a_gltf_read_and_saved_keeps_its_materials(ops, tmp_path):
    ops.paths.files.mkdir(exist_ok=True)
    cube(ops)
    got = load(ops, tmp_path, "cube.obj")
    mesh = first_mesh(kept(ops, got))
    red, painted = mesh.materials
    assert etree.fromstring(red.encode()).find("gltf_pbr") is not None
    # Read back from the GLB it's saved as, each is the same document.
    run_root(
        [node("s", "geometry.save", values={"geometry": got, "file": "cube.glb"})],
        [link("s", "path", "out", "path")],
        [sock("path", "string")],
        tmp_path,
        ops=ops,
    )
    again = first_mesh(kept(ops, load(ops, tmp_path, "cube.glb")))
    assert [gltf_of(m) for m in again.materials] == [gltf_of(red), gltf_of(painted)]
    texture = gltf_of(painted)["pbrMetallicRoughness"]["baseColorTexture"]
    assert kept(ops, got).images[texture["image"]].data == PNG


def parts(made: Geometry) -> list[Any]:
    assert made.instances is not None
    return made.instances.references


def set_material(ops, tmp_path, geometry, material):
    out, _ = run_root(
        [node("set", "geometry.set_material", values={"geometry": geometry, "material": material})],
        [link("set", "geometry", "out", "geometry")],
        [sock("geometry", "geometry")],
        tmp_path,
        ops=ops,
    )
    return out["geometry"]


def test_set_material_puts_one_on_every_mesh_with_its_images(ops, tmp_path):
    (tmp_path / "files").mkdir(exist_ok=True)
    (tmp_path / "files" / "brick.png").write_bytes(png())
    material = made(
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
    cube(ops)
    got = load(ops, tmp_path, "cube.obj")
    out = set_material(ops, tmp_path, got, material)
    made_ = kept(ops, out)
    (key,) = (ref.removeprefix("image:") for ref in material["images"])
    for part in parts(made_):
        assert part.mesh.materials == [document.text_of(doc(ops, material)).decode()]
        assert "material_index" not in part.mesh.attributes
    assert made_.images[key].data == png()
    # The parts' one document, kept once in the geometry's file.
    data = ops.geometries.find(out["geometry"].removeprefix("geometry:")).read_bytes()
    length = struct.unpack_from("<I", data, 8)[0]
    assert len(json.loads(data[12 : 12 + length])["materials"]) == 1
    glb = asyncio.run(ops.geometry_glb(out))
    assert "extras" not in glb_json(glb)["materials"][0]
    # The 3D Viewer's has the document itself, as it's given it, and where its picture is among
    # the file's.
    shown = glb_json(asyncio.run(ops.geometry_glb(out, materialx=True)))
    (given,) = shown["materials"]
    text = document.text_of(doc(ops, material)).decode()
    assert given["extras"]["materialx"]["document"] == viewer_document.for_viewer(text)
    (at,) = given["extras"]["materialx"]["images"].values()
    assert shown["images"][at]["mimeType"] == "image/png"
    # No material leaves the faces none.
    bare = kept(ops, set_material(ops, tmp_path, out, ""))
    assert all(p.mesh.materials == [] for p in parts(bare))


def test_set_material_reads_a_mtlx_file(ops, tmp_path):
    files = tmp_path / "files"
    (files / "textures").mkdir(parents=True)
    (files / "textures" / "brick.png").write_bytes(png())
    (files / "brick.mtlx").write_text(MTLX)
    box = primitives.cube(np.ones(3), 2, 2, 2)
    got = ops.keep_geometry(box)
    out = kept(ops, set_material(ops, tmp_path, got, "brick.mtlx"))
    assert out.mesh is not None
    (text,) = out.mesh.materials
    assert to_gltf.material(document.parsed(text.encode()))["name"] == "M_brick"
    assert [i.data for i in out.images.values()] == [png()]


def glb_json(glb: bytes) -> dict[str, Any]:
    assert glb[:4] == b"glTF"
    length = struct.unpack_from("<I", glb, 12)[0]
    return json.loads(glb[20 : 20 + length])


def doc(ops, value):
    found = ops.materials.find(value["material"].removeprefix("material:"))
    return document.parsed(found.read_bytes())


def test_a_version_1_geometry_file_has_its_materials_read_as_documents():
    m = Mesh(
        face_offsets=np.array([0, 3], np.int32),
        corner_verts=np.array([0, 1, 2], np.int32),
        attributes={"position": Attribute("point", np.eye(3, dtype=np.float32))},
        materials=["new"],
    )
    data = store.to_bytes(Geometry(mesh=m))
    length = struct.unpack_from("<I", data, 8)[0]
    header = json.loads(data[12 : 12 + length])
    header["geometries"][0]["mesh"]["materials"] = [{"name": "Old"}, {}]
    text = json.dumps(header).encode()
    text += b" " * (-len(text) % 8)
    old = store.MAGIC + struct.pack("<II", 1, len(text)) + text + data[12 + length :]
    read = store.from_bytes(old).mesh
    assert read is not None
    assert gltf_of(read.materials[0])["name"] == "Old" and read.materials[1] == ""


def translated(nodedef: str, inputs: dict[str, Any] | None = None) -> dict[str, Any]:
    """glTF's material of a surface given `inputs`, as Save Geometry writes it."""
    surface = mx.node_value(nodedef, inputs or {})
    text = document.written(mx.node_value("ND_surfacematerial", {"surfaceshader": surface}))
    found = to_gltf.material(document.parsed(text))
    del found["name"], found["doubleSided"]
    return found


OPEN_PBR = "ND_open_pbr_surface_surfaceshader"


def image(key: str, kind: str = "color3") -> dict[str, Any]:
    return mx.node_value(f"ND_image_{kind}", {"file": f"image:{key}"})


def test_openpbr_is_glTFs_as_MaterialXs_translation_graphs_make_it():
    assert translated(OPEN_PBR) == {
        "pbrMetallicRoughness": {
            "baseColorFactor": [0.8, 0.8, 0.8, 1.0], "metallicFactor": 0.0,
            "roughnessFactor": pytest.approx(0.3),
        }
    }  # fmt: skip
    coat = translated(OPEN_PBR, {"coat_weight": 1.0, "coat_roughness": 0.1})
    assert coat["extensions"] == {
        "KHR_materials_clearcoat": {"clearcoatFactor": 1.0, "clearcoatRoughnessFactor": 0.1}
    }
    # The coat darkens the base, and its roughness is the specular's, as the graph has it.
    pbr = coat["pbrMetallicRoughness"]
    assert pbr["baseColorFactor"][0] < 0.7 and pbr["roughnessFactor"] == pytest.approx(0.1)
    honey = translated(OPEN_PBR, {
        "transmission_weight": 1.0, "transmission_depth": 2.0,
        "transmission_color": [0.8, 0.4, 0.1], "transmission_dispersion_scale": 1.0,
        "transmission_dispersion_abbe_number": 40.0,
    })  # fmt: skip
    ext = honey["extensions"]
    assert ext["KHR_materials_transmission"] == {"transmissionFactor": 1.0}
    assert ext["KHR_materials_volume"] == {
        "thicknessFactor": 1.0, "attenuationDistance": 2.0, "attenuationColor": [0.8, 0.4, 0.1]
    }  # fmt: skip
    # glTF's dispersion, 20 over the Abbe number, which the scale divides.
    assert ext["KHR_materials_dispersion"] == {"dispersion": 0.5}
    lamp = translated(OPEN_PBR, {"emission_luminance": 100.0, "emission_color": [1.0, 0.5, 0.0]})
    assert lamp["emissiveFactor"] == [1.0, 0.5, 0.0]
    assert lamp["extensions"] == {"KHR_materials_emissive_strength": {"emissiveStrength": 100.0}}


def test_an_image_linked_in_is_glTFs_texture_where_the_graph_scales_it():
    found = translated(OPEN_PBR, {
        "base_color": image("base"), "specular_roughness": image("rough", "float"),
        "coat_weight": 1.0,
    })  # fmt: skip
    pbr = found["pbrMetallicRoughness"]
    assert pbr["baseColorTexture"] == {"image": "base", "sampler": {}}
    # The coat darkens it, as it would its default colour.
    assert 0.5 < pbr["baseColorFactor"][0] < 1
    # Under a coat, the roughness is the coat's, which the image doesn't reach.
    assert "metallicRoughnessTexture" not in pbr
    rough = translated(OPEN_PBR, {"specular_roughness": image("rough", "float")})
    rough = rough["pbrMetallicRoughness"]
    assert rough["metallicRoughnessTexture"] == {"image": "rough", "sampler": {}}
    assert rough["roughnessFactor"] == pytest.approx(1.0) and rough["metallicFactor"] == 0
    # Mixed with a constant, it's no longer the image scaled: the colour at its default.
    mixed = translated(OPEN_PBR, {"base_color": image("base"), "transmission_weight": 0.5})
    assert "baseColorTexture" not in mixed["pbrMetallicRoughness"]
    standard = translated(
        "ND_standard_surface_surfaceshader", {"base": 0.5, "base_color": image("base")}
    )
    pbr = standard["pbrMetallicRoughness"]
    assert pbr["baseColorTexture"]["image"] == "base"
    assert pbr["baseColorFactor"] == [0.5, 0.5, 0.5, 1.0]
    normal = mx.node_value("ND_normalmap_float", {"in": image("bumps", "vector3"), "scale": 0.5})
    found = translated(OPEN_PBR, {"geometry_normal": normal})
    assert found["normalTexture"] == {"image": "bumps", "sampler": {}, "scale": 0.5}
