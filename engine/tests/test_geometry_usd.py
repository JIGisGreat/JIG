"""USD (docs/nodes/geometry/files.md#usd): Load Geometry reading a stage composed, by Pixar's
`usd-core`, and Save Geometry writing `.usd`, `.usda`, `.usdc` and `.usdz`, their materials
UsdShade's, MaterialX's networks and UsdPreviewSurface."""

from __future__ import annotations

import importlib
from typing import Any

import numpy as np
import pytest
from test_geometry import (  # noqa: F401 (`ops` is a fixture)
    PNG,
    _placed,
    _square,
    cube,
    first_mesh,
    geometry_ops,
    gltf_of,
    info,
    kept,
    load,
    save,
)

from jig import geometry
from jig.executor import NodeError
from jig.materials import document

# pxr has no stubs.
PXR: list[Any] = [
    importlib.import_module(f"pxr.{n}") for n in ("Gf", "Sdf", "Usd", "UsdGeom", "UsdShade", "Vt")
]
Gf, Sdf, Usd, UsdGeom, UsdShade, Vt = PXR
TOKEN = Sdf.ValueTypeNames.Token
QUAD = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], np.float32)


def _stage(path, up="Y"):
    stage = Usd.Stage.CreateNew(str(path))
    UsdGeom.SetStageUpAxis(stage, up)
    return stage


def _quad(stage, at, colour=None, **values):
    m = UsdGeom.Mesh.Define(stage, at)
    m.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(QUAD))
    m.CreateFaceVertexCountsAttr([4])
    m.CreateFaceVertexIndicesAttr([0, 1, 2, 3])
    api = UsdGeom.PrimvarsAPI(m)
    st = api.CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.faceVarying)
    st.Set([(0, 0), (1, 0), (1, 1)])
    st.SetIndices(Vt.IntArray([0, 1, 2, 2]))
    if colour is not None:
        api.CreatePrimvar("displayColor", Sdf.ValueTypeNames.Color3fArray, "constant").Set([colour])
    for name, (kind, interpolation, value) in values.items():
        api.CreatePrimvar(name, kind, interpolation).Set(value)
    return m


def test_a_stage_is_its_meshes_placed_instanced_and_turned_z_up(ops, tmp_path):
    files = ops.paths.files
    stage = _stage(files / "parts.usda")
    UsdGeom.SetStageMetersPerUnit(stage, 0.01)
    stage.CreateClassPrim("/Protos")
    _quad(stage, "/Protos/Tile/Mesh", colour=(1, 0, 0))
    for i in range(3):
        x = UsdGeom.Xform.Define(stage, f"/World/Tile{i}")
        x.AddTranslateOp().Set(Gf.Vec3d(100 * i, 0, 0))
        x.GetPrim().GetReferences().AddInternalReference("/Protos/Tile")
        x.GetPrim().SetInstanceable(True)
    lone = UsdGeom.Xform.Define(stage, "/World/Lone")
    lone.AddTranslateOp().Set(Gf.Vec3d(0, 200, 0))
    heat = (Sdf.ValueTypeNames.FloatArray, "vertex", [1.0, 2.0, 3.0, 4.0])
    _quad(stage, "/World/Lone/Shape", heat=heat)
    hidden = _quad(stage, "/World/Hidden")
    hidden.CreateVisibilityAttr(UsdGeom.Tokens.invisible)
    guide = _quad(stage, "/World/Guide")
    guide.CreatePurposeAttr(UsdGeom.Tokens.guide)
    stage.GetRootLayer().Save()

    got = load(ops, tmp_path, "parts.usda")
    assert (got["instances"], got["faces"], got["points"]) == (4, 4, 16)
    said = info(ops, tmp_path, got)
    # Each named by the Xform it's the only child of, as Blender names its objects.
    assert said["parts"] == ["Tile0", "Tile1", "Tile2", "Lone"]
    # Y up turned Z up, and centimetres made metres.
    assert said["min"] == pytest.approx([0, 0, 0])
    assert said["max"] == pytest.approx([2.01, 0, 2.01])
    made = kept(ops, got)
    assert made.instances is not None
    # The three tiles share their prototype's mesh.
    assert len(made.instances.references) == 2
    tile = first_mesh(made)
    assert set(tile.attributes) >= {"position", "UVMap", "Colour"}
    assert tile.attributes["UVMap"].domain == "corner"
    assert tile.attributes["UVMap"].data.tolist()[3] == [1, 1]
    assert tile.attributes["Colour"].data.tolist()[0] == [1, 0, 0, 1]
    shape = made.instances.references[1].mesh
    assert shape is not None
    assert shape.attributes["heat"].domain == "point"


def test_points_curves_a_point_instancer_and_a_left_handed_mesh(ops, tmp_path):
    files = ops.paths.files
    stage = _stage(files / "kinds.usdc", "Z")
    # Without it, a stage is in centimetres, as USD has it.
    UsdGeom.SetStageMetersPerUnit(stage, 1)
    dots = UsdGeom.Points.Define(stage, "/World/Dots")
    dots.CreatePointsAttr([(0, 0, 0), (1, 0, 0)])
    dots.CreateWidthsAttr([0.5, 1.0])
    curve = UsdGeom.BasisCurves.Define(stage, "/World/Curve")
    curve.CreatePointsAttr([(0, 0, 0), (0, 1, 0), (0, 2, 0)])
    curve.CreateCurveVertexCountsAttr([3])
    curve.CreateTypeAttr(UsdGeom.Tokens.linear)
    flipped = _quad(stage, "/World/Flipped")
    flipped.CreateOrientationAttr(UsdGeom.Tokens.leftHanded)
    pi = UsdGeom.PointInstancer.Define(stage, "/World/Scatter")
    _quad(stage, "/World/Scatter/Protos/Leaf")
    pi.CreatePrototypesRel().AddTarget("/World/Scatter/Protos/Leaf")
    pi.CreateProtoIndicesAttr([0, 0, 0, 0])
    pi.CreatePositionsAttr([(0, 0, i) for i in range(4)])
    pi.CreateInvisibleIdsAttr([2])
    stage.GetRootLayer().Save()

    got = load(ops, tmp_path, "kinds.usdc")
    said = info(ops, tmp_path, got)
    assert said["parts"] == ["Dots", "Curve", "Flipped", "Scatter"]
    # Three leaves shown, one hidden by its id.
    assert got["faces"] == 1 + 3
    made = kept(ops, got)
    assert made.instances is not None
    meshes = [r.mesh for r in made.instances.references]
    assert meshes[0] is not None and meshes[0].attributes["radius"].data.tolist() == [0.25, 0.5]
    assert meshes[1] is not None and meshes[1].edges.tolist() == [[0, 1], [1, 2]]
    assert meshes[2] is not None and meshes[2].corner_verts.tolist() == [3, 2, 1, 0]
    assert meshes[2].attributes["UVMap"].data.tolist()[0] == [1, 1]
    scatter = made.instances.references[3]
    assert scatter.instances is not None and len(scatter.instances) == 3
    assert said["max"] == pytest.approx([1, 2, 3])


def test_saved_as_usd_it_reads_back_in_every_format(ops, tmp_path):
    cube(ops)
    got = load(ops, tmp_path, "cube.obj")
    for format in ("usda", "usdc", "usd", "usdz"):
        out = save(ops, tmp_path, got, file="cube.obj", format=format)
        assert out["file_name"] == f"cube.{format}"
        again = load(ops, tmp_path, out["file_name"])
        # Faces are kept as they are, quads and all; the Wire's edge is a curve.
        assert (again["faces"], again["corners"], again["edges"]) == (6, 24, 13)
        assert info(ops, tmp_path, again)["parts"] == ["Cube", "Wire"]
        mesh = first_mesh(kept(ops, again))
        assert mesh.attributes["UVMap"].data.tolist()[:2] == [[0, 0], [0, 1]]
    text = (ops.paths.files / "cube.usda").read_text()
    assert 'upAxis = "Z"' in text and 'defaultPrim = "root"' in text
    assert (ops.paths.files / "cube.usdz").read_bytes()[:2] == b"PK"
    assert (ops.paths.files / "cube.usdc").read_bytes()[:8] == b"PXR-USDC"


def test_instances_placed_twice_are_written_once_as_prototypes(ops, tmp_path):
    square = _square()
    row = geometry.Geometry(instances=_placed([square], 3), name="Row")
    grid = geometry.Geometry(instances=_placed([row], 4))
    path = ops.paths.files / "grid.usda"
    path.write_bytes(geometry.write_file(grid, "usda"))
    text = path.read_text()
    assert text.count("def Mesh") == 1
    assert 'class "prototypes"' in text and text.count("instanceable = true") == 7
    back = geometry.read_usd(path, lambda _: None)
    assert geometry.counts(back)["faces"] == 12
    assert geometry.bounds(back) == pytest.approx(([0, 0, 0], [6, 1, 0]))
    assert back.instances is not None and len(back.instances.references) == 1


def test_a_layer_it_names_is_composed_and_held_to_a_runs_reach(ops, tmp_path):
    files = ops.paths.files
    part = _stage(files / "part.usda", "Z")
    _quad(part, "/Part")
    part.SetDefaultPrim(part.GetPrimAtPath("/Part"))
    part.GetRootLayer().Save()
    stage = _stage(files / "shot.usda", "Z")
    stage.DefinePrim("/World/A").GetReferences().AddReference("part.usda")
    stage.GetRootLayer().Save()
    assert load(ops, tmp_path, "shot.usda")["faces"] == 1

    refused: list = []

    def allowed(p):
        refused.append(p.name)
        if p.name == "part.usda":
            raise geometry.Unreadable("no")

    with pytest.raises(geometry.Unreadable):
        geometry.read_usd(files / "shot.usda", allowed)
    assert "part.usda" in refused


def test_a_file_that_isnt_usd_is_refused_in_words(ops, tmp_path):
    (ops.paths.files / "bad.usda").write_text("#usda 1.0\n(((")
    with pytest.raises(NodeError, match=r"bad\.usda can't be read as USD") as e:
        load(ops, tmp_path, "bad.usda")
    assert "pxrInternal" not in str(e.value)
    # QA-131: a parse error says where, rather than only "Failed to open layer".
    (ops.paths.files / "cut.usda").write_text(
        '#usda 1.0\ndef Mesh "M" {\n  int[] faceVertexCounts = [3\n}\n'
    )
    with pytest.raises(NodeError, match=r"cut\.usda can't be read as USD: line 4, column 1") as e:
        load(ops, tmp_path, "cut.usda")
    assert "Failed to open layer" not in str(e.value) and "pxrInternal" not in str(e.value)


def test_a_layer_that_cant_be_used_is_refused_not_left_out(ops, tmp_path):
    # QA-128: sublayers and references that aren't USD were skipped, leaving an empty geometry.
    (ops.paths.files / "odd.usda").write_text("#usda 1.0\n(\n    subLayers = [@notes.txt@]\n)\n")
    (ops.paths.files / "notes.txt").write_text("not a layer")
    with pytest.raises(
        NodeError, match=r"odd\.usda uses \S*notes\.txt, which can't be opened as USD"
    ):
        load(ops, tmp_path, "odd.usda")
    (ops.paths.files / "gone.usda").write_text(
        '#usda 1.0\ndef Xform "W" (\n    references = @missing.usda@\n)\n{\n}\n'
    )
    with pytest.raises(NodeError, match=r"gone\.usda uses \S*missing\.usda"):
        load(ops, tmp_path, "gone.usda")


def test_a_reference_to_a_prim_that_isnt_there_is_a_warning_not_a_refusal(ops, tmp_path, caplog):
    # H167 review: only a layer or asset that can't be used refuses; the rest of the file loads.
    caplog.set_level("WARNING", logger="jig.geometry")
    (ops.paths.files / "other.usda").write_text("#usda 1.0\n")
    (ops.paths.files / "dangling.usda").write_text(
        '#usda 1.0\ndef Xform "W" (\n    references = @./other.usda@</Nope>\n)\n{\n'
        '    def Mesh "M"\n    {\n        point3f[] points = [(0,0,0),(1,0,0),(0,1,0)]\n'
        "        int[] faceVertexCounts = [3]\n"
        "        int[] faceVertexIndices = [0,1,2]\n    }\n}\n"
    )
    load(ops, tmp_path, "dangling.usda")
    assert any("Nope" in r.getMessage() for r in caplog.records)


def test_materials_are_written_as_usd_carries_materialx_and_read_back(ops, tmp_path):
    cube(ops)
    got = load(ops, tmp_path, "cube.obj")
    before = first_mesh(kept(ops, got))
    for format in ("usda", "usdz"):
        out = save(ops, tmp_path, got, file="cube.obj", format=format)
        back = kept(ops, load(ops, tmp_path, out["file_name"]))
        mesh = first_mesh(back)
        # Each slot's document as it was, each face in its slot, its picture with it.
        assert mesh.materials == before.materials
        slots = (m.attributes["material_index"].data.tolist() for m in (mesh, before))
        assert next(slots) == next(slots)
        assert [i.data for i in back.images.values()] == [PNG]
    text = (ops.paths.files / "cube.usda").read_text()
    assert text.count("def GeomSubset") == 2
    assert 'info:id = "ND_gltf_pbr_surfaceshader"' in text
    assert "outputs:mtlx:surface.connect" in text and 'info:id = "UsdPreviewSurface"' in text
    # A .usda's pictures are beside it; a .usdz holds its own.
    (picture,) = (ops.paths.files / "textures").iterdir()
    assert picture.read_bytes() == PNG and f"@./textures/{picture.name}@" in text


def test_a_nodegraph_is_a_nodegraph_and_read_back_as_its_nodes(tmp_path):
    graph = """<?xml version="1.0"?>
<materialx version="1.39">
  <nodegraph name="Grain">
    <input name="tint" type="color3" value="0.5, 0.2, 0.1" />
    <multiply name="twice" type="color3">
      <input name="in1" type="color3" interfacename="tint" />
      <input name="in2" type="float" value="2" />
    </multiply>
    <output name="out" type="color3" nodename="twice" />
  </nodegraph>
  <open_pbr_surface name="Surface" type="surfaceshader">
    <input name="base_color" type="color3" nodegraph="Grain" output="out" />
  </open_pbr_surface>
  <surfacematerial name="Wood" type="material">
    <input name="surfaceshader" type="surfaceshader" nodename="Surface" />
  </surfacematerial>
</materialx>
"""
    square = _square()
    assert square.mesh is not None
    square.mesh.materials = [graph]
    path = tmp_path / "wood.usda"
    path.write_bytes(geometry.write_file(square, "usda"))
    text = path.read_text()
    assert 'def NodeGraph "Grain"' in text and 'info:id = "ND_multiply_color3FA"' in text
    back = geometry.read_usd(path, lambda _: None)
    assert back.instances is not None
    mesh = back.instances.references[0].mesh
    assert mesh is not None
    doc = document.parsed(mesh.materials[0].encode())
    (twice,) = doc.iter("multiply")
    assert [(i.get("name"), i.get("value")) for i in twice.iter("input")] == [
        ("in1", "0.5, 0.2, 0.1"), ("in2", "2")
    ]  # fmt: skip
    assert doc[len(doc) - 1].get("name") == "Wood"


def test_a_usdpreviewsurface_is_read_as_glTF_PBR_its_texture_beside_it(ops, tmp_path):
    files = ops.paths.files
    (files / "paint.png").write_bytes(PNG)
    stage = _stage(files / "painted.usda", "Z")
    quad = _quad(stage, "/Quad")
    material = UsdShade.Material.Define(stage, "/Looks/Paint")
    surface = UsdShade.Shader.Define(stage, "/Looks/Paint/Principled")
    surface.CreateIdAttr("UsdPreviewSurface")
    material.CreateSurfaceOutput().ConnectToSource(surface.CreateOutput("surface", TOKEN))
    picture = UsdShade.Shader.Define(stage, "/Looks/Paint/Image")
    picture.CreateIdAttr("UsdUVTexture")
    picture.CreateInput("file", Sdf.ValueTypeNames.Asset).Set("paint.png")
    picture.CreateInput("wrapS", TOKEN).Set("clamp")
    rgb = picture.CreateOutput("rgb", Sdf.ValueTypeNames.Float3)
    surface.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).ConnectToSource(rgb)
    for name, value in (("roughness", 0.25), ("metallic", 1.0), ("opacity", 0.5)):
        surface.CreateInput(name, Sdf.ValueTypeNames.Float).Set(value)
    surface.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set((2.0, 0.0, 0.0))
    UsdShade.MaterialBindingAPI.Apply(quad.GetPrim()).Bind(material)
    stage.GetRootLayer().Save()
    made = kept(ops, load(ops, tmp_path, "painted.usda"))
    (text,) = first_mesh(made).materials
    key = next(iter(made.images))
    assert gltf_of(text) == {
        "name": "Paint",
        "pbrMetallicRoughness": {
            "baseColorFactor": [1.0, 1.0, 1.0, 0.5],
            "baseColorTexture": {"image": key, "sampler": {"wrapS": 33071}},
            "roughnessFactor": 0.25,
        },
        "emissiveFactor": [1.0, 0.0, 0.0],
        "alphaMode": "BLEND",
        "extensions": {"KHR_materials_emissive_strength": {"emissiveStrength": 2.0}},
        "doubleSided": True,
    }
    refused: list = []
    geometry.read_usd(files / "painted.usda", lambda p: refused.append(p.name))
    assert "paint.png" in refused


def test_a_refused_layer_error_without_a_path_says_so_plainly():
    from pathlib import Path

    from jig.geometry import usd_read
    from jig.geometry.model import Unreadable

    class ErrorInvalidAssetPath:
        def __str__(self):
            return "something odd"

    class Stage:
        def GetCompositionErrors(self):
            return [ErrorInvalidAssetPath()]

    with pytest.raises(Unreadable) as e:
        usd_read._composed(Stage(), Path("x.usda"))
    assert "a layer that can't be opened as USD" in str(e.value)
