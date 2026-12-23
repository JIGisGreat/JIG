"""Generate Geometry (docs/ai/models/sound-and-3d.md#generating-geometry): TripoSG's three files
told from their headers, and Load 3D Model and Generate Geometry on a stand-in for PyTorch's worker
(`image_worker.py`, `shape_worker.py`), each part readied in turn and the mesh kept in the cache as
Geometry, turned to Z up. The real worker is tried by hand, against TripoSG's own files."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import numpy as np
import pytest
from helpers import OUT, group, link, node, sock, workflow
from image_worker import HEADERS, asked
from PIL import Image
from test_demand import GB, gpu
from test_files import SETTINGS
from test_image_files import describe
from test_speech_models import _speech_ops

from jig import geometry
from jig.compiler import compile_workflow
from jig.executor import Executor, RunEnv
from jig.operations import Invalid
from jig.operations.shapes import mesh
from jig.registry import default_registry

FILES = {
    "3d_models/triposg.safetensors": 1000,
    "clip_vision/dinov2-large.safetensors": 1000,
    "vae/triposg-vae.safetensors": 1000,
}
LOADED = {
    "model": "triposg.safetensors",
    "image_encoder": "dinov2-large.safetensors",
    "vae": "triposg-vae.safetensors",
}


@pytest.mark.parametrize(
    ("tensors", "kind", "family"),
    [
        (HEADERS["3d_models"], "3d_models", "TripoSG"),
        (HEADERS["tripo_vae"], "vae", "TripoSG"),
        (HEADERS["clip_vision"], "clip_vision", "DINOv2 Large"),
        (
            HEADERS["clip_vision"]
            | {"embeddings.patch_embeddings.projection.weight": ("F32", [768, 3, 14, 14])},
            "clip_vision",
            "DINOv2 Base",
        ),
    ],
)
def test_triposgs_files_are_told_from_their_headers(tensors, kind, family):
    shape = describe(tensors)
    assert (shape["kind"], shape["family"]) == (kind, family)


def _run(tmp_path, ops, values):
    nodes = [
        node("model", "geometry.load_3d_model", values=LOADED),
        node("make", "geometry.generate", values=values),
    ]
    links = [
        link("model", "model_3d", "make", "model_3d"),
        link("make", "geometry", "out", "geometry"),
    ]
    plan = compile_workflow(
        workflow({"root": group([*nodes, OUT], links, outputs=[sock("geometry", "geometry")])}),
        default_registry(),
    )
    assert plan.ok, plan.issues
    events = []

    async def go():
        env = RunEnv(files=ops.paths.files, settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops)
        out = await Executor(plan, events.append, None, env).run()
        said = await asked(ops)
        await ops.pytorch.stop()
        return out, said

    out, said = asyncio.run(go())
    return out, said, events


def test_a_shape_is_made_through_the_nodes(tmp_path, monkeypatch):
    ops = _speech_ops(tmp_path, monkeypatch, FILES)
    gpu(monkeypatch, 8 * GB)
    (tmp_path / "files").mkdir(exist_ok=True)
    Image.new("RGBA", (40, 30), (10, 20, 30, 255)).save(tmp_path / "files/cup.png")
    out, said, events = _run(tmp_path, ops, {"image": "cup.png", "resolution": 200})
    # Its mesh kept in the cache as Geometry, TripoSG's Y up made Z up.
    assert out["geometry"]["faces"] == 4 and out["geometry"]["points"] == 4
    found = geometry.geometry_id(geometry.reference_of(out["geometry"]) or "") or ""
    kept = ops.geometries.find(found)
    assert kept is not None
    made = geometry.from_bytes(kept.read_bytes())
    assert made.mesh is not None
    positions = made.mesh.attributes["position"].data
    assert positions[3].tolist() == [0, 0, 1] and positions[2].tolist() == [0, 1, 0]
    assert made.mesh.corner_verts[:3].tolist() == [0, 2, 1]
    # Each step on its own part, readied on the GPU in turn.
    steps = [(p, b) for p, b in said if p.startswith("/shape")]
    assert [p for p, _ in steps] == ["/shape_condition", "/shape", "/shape_decode"]
    seen, shaped, meshed = (b for _, b in steps)
    assert seen["encoder"] == "clip_vision/dinov2-large.safetensors"
    assert Path(seen["image"]).name.endswith(".png")
    assert shaped["model"] == "3d_models/triposg.safetensors"
    assert shaped["seed"] > 0 and shaped["steps"] == 50 and shaped["guidance"] == 7.0
    assert Path(shaped["condition"]).parent == ops.paths.cache / "tensors"
    assert meshed["vae"] == "vae/triposg-vae.safetensors"
    assert meshed["resolution"] == 192  # rounded to 32
    assert json.loads(Path(meshed["latent"]).read_bytes())[0] == shaped["seed"]
    assert not list(ops.paths.tmp.glob("shape-*"))
    # Its progress: fifty steps making it, then its lattices decoded (192 is 48, 96, 192).
    shown = [e for e in events if e.get("type") == "node_progress"]
    assert shown[-1]["message"] == "Decoding 3 of 3" and shown[-1]["fraction"] == 1.0
    # The same seed asks for the same shape.
    _, said, _ = _run(tmp_path, ops, {"image": "cup.png", "seed": 7, "steps": 4, "guidance": 1})
    asked_for = {p: b for p, b in said if p.startswith("/shape")}
    assert asked_for["/shape"] == asked_for["/shape"] | {"seed": 7, "steps": 4, "guidance": 1.0}
    assert asked_for["/shape_decode"]["resolution"] == 512


def test_load_3d_model_takes_triposgs_own_files(tmp_path, monkeypatch):
    files = FILES | {"vae/ae.safetensors": 1000}
    ops = _speech_ops(tmp_path, monkeypatch, files, None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    (tmp_path / "files").mkdir(exist_ok=True)
    Image.new("RGB", (8, 8)).save(tmp_path / "files/p.png")

    async def go():
        model = await ops.model_3d(**LOADED)
        assert [model[k]["family"] for k in ("model", "image_encoder", "vae")] == [
            "TripoSG", "DINOv2 Large", "TripoSG",
        ]  # fmt: skip
        with pytest.raises(Invalid, match="ae.safetensors is Flux.1: TripoSG takes TripoSG's"):
            await ops.model_3d(LOADED["model"], LOADED["image_encoder"], "ae.safetensors")
        with pytest.raises(Invalid, match="link one from Load 3D Model"):
            await ops.generate_geometry({"model": {}}, "p.png")
        for kwargs, error in (
            ({"steps": 0}, "Steps is 1 to 200"),
            ({"guidance": 21}, "Guidance is 0 to 20"),
            ({"resolution": 32}, "Resolution is 64 to 1024"),
            ({"seed": -1}, "Seed is 0"),
        ):
            with pytest.raises(Invalid, match=error):
                await ops.generate_geometry(model, "p.png", **kwargs)
        await ops.pytorch.stop()

    asyncio.run(go())


def test_a_mesh_is_turned_to_z_up():
    m = mesh(np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], "float32"), np.array([[0, 1, 2]]))
    assert m.mesh is not None
    assert m.mesh.attributes["position"].data.tolist() == [[0, 0, 1], [0, -1, 0], [1, 0, 0]]
    assert m.mesh.face_offsets.tolist() == [0, 3]
