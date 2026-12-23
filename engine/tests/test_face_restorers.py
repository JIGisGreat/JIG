"""Face restorers and face detectors (docs/ai/models/editing-images.md#restoring-faces): files in
`face_restorers/` and `face_detectors/`, safetensors, a `.pth` read without running it, or YuNet's
`.onnx`, told apart and listed; Load Face Restorer, Load Face Detector and Restore Faces run on a
stand-in for PyTorch's worker (`image_worker.py`), which the real one is tried against by hand, as
Upscale Image is."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from helpers import OUT, group, link, make_ops, node, sock, workflow
from image_worker import HEADERS, asked, parts
from PIL import Image
from test_demand import GB, gpu
from test_files import SETTINGS
from test_image_files import VAE, describe, make_safetensors, put
from test_upscale_models import ESRGAN, make_pth

from jig.compiler import compile_workflow
from jig.executor import Executor, RunEnv
from jig.operations import Invalid
from jig.registry import default_registry
from jig.runtimes.pytorch import face_parts, headers

GFPGAN = HEADERS["face_restorers"]
RESTOREFORMER = {
    "quantize.embedding.weight": ("F32", [1024, 256]),
    "encoder.conv_in.weight": ("F32", [64, 3, 3, 3]),
    "quant_conv.weight": ("F32", [256, 256, 1, 1]),
    "decoder.conv_out.weight": ("F32", [3, 64, 3, 3]),
}
RETINAFACE = HEADERS["face_detectors"]
RETINAFACE_R50 = {
    k.replace("body.stage1.0.0", "body.layer1.0.conv1"): v for k, v in RETINAFACE.items()
}
# YuNet's ONNX file as far as JIG reads it: the outputs OpenCV asks it for, by name.
YUNET = b"\x08\x07onnx" + b"".join(b"\x12\x06" + name for name in face_parts.YUNET)


@pytest.mark.parametrize(
    ("tensors", "kind", "family"),
    [
        (GFPGAN, "face_restorers", "GFPGAN"),
        (RESTOREFORMER, "face_restorers", "RestoreFormer"),
        (RETINAFACE, "face_detectors", "RetinaFace MobileNet"),
        ({f"module.{k}": v for k, v in RETINAFACE_R50.items()}, "face_detectors",
         "RetinaFace ResNet-50"),
    ],
)  # fmt: skip
def test_a_face_restorer_or_detector_is_told_from_its_header(tensors, kind, family):
    shape = describe(tensors)
    assert (shape["kind"], shape["family"]) == (kind, family)


def test_yunets_onnx_file_is_told_by_its_outputs(tmp_path):
    path = tmp_path / "yunet.onnx"
    path.write_bytes(YUNET)
    shape = headers.describe(headers.read_file(path))
    assert (shape["kind"], shape["family"]) == ("face_detectors", "YuNet")
    other = tmp_path / "other.onnx"
    other.write_bytes(b"\x08\x07onnx" + b"output")
    with pytest.raises(face_parts.NotYuNet):
        headers.read_file(other)


# ── The folders ─────────────────────────────────────────────────────────────


def test_face_restorers_and_detectors_are_listed(tmp_path):
    ops = make_ops(tmp_path)
    put(tmp_path, "face_restorers/gfpgan.safetensors", GFPGAN)
    # GFPGAN's own file is of PyTorch's format before 1.6.
    legacy = make_pth(GFPGAN, legacy=True)
    (tmp_path / "data/models/face_restorers/GFPGANv1.4.pth").write_bytes(legacy)
    # An architecture the store doesn't tell: Spandrel's to tell when it loads.
    put(tmp_path, "face_restorers/other.safetensors", {"head.weight": ("F32", [8, 3])})
    folder = tmp_path / "data/models/face_detectors"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "retinaface.pth").write_bytes(make_pth(RETINAFACE, wrap=None))
    (folder / "yunet.onnx").write_bytes(YUNET)
    (folder / "other.onnx").write_bytes(b"nope")
    put(tmp_path, "face_detectors/4x.safetensors", ESRGAN)
    # A detector's file of no architecture JIG knows isn't one it can run.
    put(tmp_path, "face_detectors/other.safetensors", {"head.weight": ("F32", [8, 3])})
    listed = {m["name"]: m for m in asyncio.run(ops.local_models())["images"]}
    faces = {k: v for k, v in listed.items() if k.startswith("face_")}
    assert {k: (v["family"], v["misplaced"]) for k, v in faces.items()} == {
        "face_restorers/GFPGANv1.4.pth": ("GFPGAN", False),
        "face_restorers/gfpgan.safetensors": ("GFPGAN", False),
        "face_restorers/other.safetensors": ("", False),
        "face_detectors/4x.safetensors": ("ESRGAN", True),
        "face_detectors/other.onnx": ("", False),
        "face_detectors/other.safetensors": ("", False),
        "face_detectors/retinaface.pth": ("RetinaFace MobileNet", False),
        "face_detectors/yunet.onnx": ("YuNet", False),
    }
    info = asyncio.run(ops.image_model_info("face_restorers/other.safetensors"))
    assert info["runs"] and info["why"] is None
    yunet = asyncio.run(ops.image_model_info("face_detectors/yunet.onnx"))
    assert yunet["runs"] and yunet["kind"] == "face_detectors"
    bad = asyncio.run(ops.image_model_info("face_detectors/other.onnx"))
    assert bad["why"] == "other.onnx isn't YuNet, the only ONNX face detector JIG runs"
    unknown = asyncio.run(ops.image_model_info("face_detectors/other.safetensors"))
    assert not unknown["runs"]
    upscale = asyncio.run(ops.image_model_info("face_detectors/4x.safetensors"))
    assert (
        upscale["why"]
        == "face_detectors/4x.safetensors is an upscale model: it goes in upscale_models/"
    )


def test_face_parts_are_imported_and_uploaded_into_their_folders(tmp_path):
    ops = make_ops(tmp_path)
    files_folder = Path(ops.path("."))
    files_folder.mkdir(parents=True, exist_ok=True)
    (files_folder / "GFPGANv1.4.pth").write_bytes(make_pth(GFPGAN))
    (files_folder / "yunet.onnx").write_bytes(YUNET)
    (files_folder / "vae.pth").write_bytes(make_pth({k: ("F32", v[1]) for k, v in VAE.items()}))
    got = asyncio.run(ops.import_model("GFPGANv1.4.pth"))
    assert got["value"] == "jig:face_restorers/GFPGANv1.4.pth"
    got = asyncio.run(ops.import_model("yunet.onnx"))
    assert got["value"] == "jig:face_detectors/yunet.onnx"
    with pytest.raises(
        Invalid, match="face detector, depth model, background model or segment model"
    ):
        asyncio.run(ops.import_model("vae.pth"))

    async def chunks(data: bytes):
        yield data

    up = asyncio.run(ops.upload_model("rf.pth", chunks(make_pth(RETINAFACE_R50, wrap=None))))
    assert up["value"] == "jig:face_detectors/rf.pth"
    up = asyncio.run(ops.upload_model("rf.safetensors", chunks(make_safetensors(RETINAFACE))))
    assert up["value"] == "jig:face_detectors/rf.safetensors"
    with pytest.raises(Invalid, match="bad.onnx isn't YuNet"):
        asyncio.run(ops.upload_model("bad.onnx", chunks(b"nope")))
    assert list((tmp_path / "data/models").glob("*.upload")) == []


# ── The nodes ───────────────────────────────────────────────────────────────

FILES = {"face_restorers/gfpgan.safetensors": 1000, "face_detectors/rf.safetensors": 1000}


def _run(tmp_path, ops, picture: str, strength: float = 1.0):
    nodes = [
        node("model", "image.load_face_restorer", values={"file": "gfpgan.safetensors"}),
        node("finder", "image.load_face_detector", values={"file": "rf.safetensors"}),
        node("fix", "image.restore_faces", values={"image": picture, "strength": strength}),
    ]
    links = [
        link("model", "face_restorer", "fix", "face_restorer"),
        link("finder", "face_detector", "fix", "face_detector"),
        link("fix", "image", "out", "image"),
        link("fix", "faces", "out", "faces"),
    ]
    outputs = [sock("image", "image"), sock("faces", "int")]
    plan = compile_workflow(
        workflow({"root": group([*nodes, OUT], links, outputs=outputs)}), default_registry()
    )
    assert plan.ok, plan.issues

    async def go():
        events: list = []
        env = RunEnv(
            files=tmp_path / "files", settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops
        )
        out = await Executor(plan, events.append, None, env).run()
        said = await asked(ops)
        loaded = dict(ops.pytorch.worker.parts)
        await ops.pytorch.stop()
        return out, events, said, loaded

    return asyncio.run(go())


def test_faces_are_restored_through_the_nodes(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, FILES)
    gpu(monkeypatch, 8 * GB)
    (tmp_path / "files").mkdir()
    Image.new("RGBA", (40, 30), (10, 20, 30, 128)).save(tmp_path / "files/people.png")
    out, events, said, loaded = _run(tmp_path, ops, "people.png", 0.5)
    # Two faces found, each "restored" by the stand-in, kept as an image.
    assert out["faces"] == 2
    with Image.open(ops.image_file(out["image"])) as im:
        assert im.size == (40, 30) and im.getpixel((2, 0)) == (0, 255, 0)
    # The detector, then the face restorer, each loaded as its kind and on the GPU.
    loads = [(b["name"], b["kind"]) for p, b in said if p == "/load"]
    assert loads == [
        ("face_detectors/rf.safetensors", "face_detectors"),
        ("face_restorers/gfpgan.safetensors", "face_restorers"),
    ]
    assert loaded["face_restorers/gfpgan.safetensors"]["device"] == "gpu"
    detect = next(b for p, b in said if p == "/detect_faces")
    restore = next(b for p, b in said if p == "/restore_faces")
    assert detect["confidence"] == 0.9
    assert restore["strength"] == 0.5 and len(restore["faces"]) == 2
    shown = [e for e in events if e.get("type") == "node_progress"]
    assert shown[-1]["message"] == "Face 2 of 2" and shown[-1]["fraction"] == 1.0
    assert not list((tmp_path / "cache/tmp").glob("faces-*"))


def test_a_picture_with_no_faces_comes_back_as_it_was(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, FILES)
    gpu(monkeypatch, 8 * GB)
    (tmp_path / "files").mkdir()
    Image.new("RGB", (16, 16)).save(tmp_path / "files/dark.png")
    out, _, said, _ = _run(tmp_path, ops, "dark.png")
    assert out["faces"] == 0
    assert not any(p == "/restore_faces" for p, _ in said)
    # Not restored, so not loaded either.
    assert not any(b.get("kind") == "face_restorers" for p, b in said if p == "/load")
    with Image.open(ops.image_file(out["image"])) as im:
        assert im.size == (16, 16)


def test_restore_faces_refuses_what_isnt_its(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {**FILES, "upscale_models/2x.safetensors": 1000}, None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    (tmp_path / "files").mkdir()
    Image.new("RGB", (8, 8), (9, 9, 9)).save(tmp_path / "files/p.png")

    async def go():
        model = await ops.face_restorer("gfpgan.safetensors")
        finder = await ops.face_detector("face_detectors/rf.safetensors")
        assert model == {"file": "face_restorers/gfpgan.safetensors", "family": "GFPGAN",
                         "weight": "stored"}  # fmt: skip
        assert finder["family"] == "RetinaFace MobileNet"
        upscaler = await ops.upscale_model("2x.safetensors")
        with pytest.raises(Invalid, match="2x.safetensors isn't a face restorer"):
            await ops.restore_faces(upscaler, finder, "p.png")
        with pytest.raises(Invalid, match="link one from Load Face Detector"):
            await ops.restore_faces(model, "nope", "p.png")
        with pytest.raises(Invalid, match="Choose a face detector's file"):
            await ops.face_detector("")
        with pytest.raises(Invalid, match="Strength is from 0 to 1"):
            await ops.restore_faces(model, finder, "p.png", strength=2)
        with pytest.raises(Invalid, match="Confidence is more than 0"):
            await ops.restore_faces(model, finder, "p.png", confidence=0)
        # At Strength 0 nothing's restored: the picture as it came.
        done = await ops.restore_faces(model, finder, "p.png", strength=0)
        assert done == {"image": "p.png", "faces": 2}
        await ops.pytorch.stop()

    asyncio.run(go())
