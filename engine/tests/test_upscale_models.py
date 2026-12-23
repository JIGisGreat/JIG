"""Upscale models (docs/ai/models/editing-images.md#upscaling): a file in `upscale_models/`,
safetensors or a `.pth` read without running it, told apart and listed; Load Upscale Model and
Upscale Image run on a stand-in for PyTorch's worker (`image_worker.py`), which the real one is
tried against by hand, as the generating nodes are."""

from __future__ import annotations

import asyncio
import collections
import io
import os
import pickle
import sys
import types
import zipfile
from pathlib import Path

import pytest
from helpers import OUT, group, link, make_ops, node, sock, workflow
from image_worker import asked, parts
from PIL import Image
from test_demand import GB, gpu
from test_files import SETTINGS
from test_image_files import VAE, describe, make_safetensors, put

from jig import images
from jig.compiler import compile_workflow
from jig.executor import Executor, RunEnv
from jig.operations import Invalid
from jig.registry import default_registry
from jig.runtimes.pytorch import headers, pth

# Upscale models: Real-ESRGAN's newer names, and its older ones, as Spandrel tells them.
ESRGAN = {
    "conv_first.weight": ("F32", [64, 3, 3, 3]),
    "body.0.rdb1.conv1.weight": ("F32", [32, 64, 3, 3]),
    "conv_body.weight": ("F32", [64, 64, 3, 3]),
}
OLD_ESRGAN = {
    "model.0.weight": ("F16", [64, 3, 3, 3]),
    "model.1.sub.0.RDB1.conv1.0.weight": ("F16", [32, 64, 3, 3]),
}
SWINIR = {
    "conv_first.weight": ("F32", [180, 3, 3, 3]),
    "layers.0.residual_group.blocks.0.attn.relative_position_index": ("F32", [64, 64]),
}


@pytest.mark.parametrize(
    ("tensors", "family"),
    [
        (ESRGAN, "ESRGAN"),
        (OLD_ESRGAN, "ESRGAN"),
        ({f"module.{k}": v for k, v in ESRGAN.items()}, "ESRGAN"),
        (SWINIR, "SwinIR"),
    ],
)
def test_an_upscale_models_architecture_is_told_from_its_header(tensors, family):
    shape = describe(tensors)
    assert (shape["kind"], shape["family"]) == ("upscale_models", family)


# ── A .pth file, made as PyTorch saves one ──────────────────────────────────

STORAGES = {"F32": ("FloatStorage", 4), "F16": ("HalfStorage", 2)}


def make_pth(tensors: dict[str, tuple[str, list[int]]], wrap: str | None = "params_ema",
             extra: object = None, legacy: bool = False) -> bytes:  # fmt: skip
    """A `.pth` file as `torch.save` writes a state dict: a zip with its pickle, naming
    `torch._utils._rebuild_tensor_v2` and each storage's class, beside each tensor's bytes (left
    out, as they aren't read); or, `legacy`, as PyTorch before 1.6 wrote one, pickles one after
    another. PyTorch isn't here, so stand-ins of its names are pickled."""
    torch, utils = types.ModuleType("torch"), types.ModuleType("torch._utils")

    def _rebuild_tensor_v2(*args):  # pragma: no cover - never called, only named
        raise AssertionError

    _rebuild_tensor_v2.__module__ = "torch._utils"
    _rebuild_tensor_v2.__qualname__ = "_rebuild_tensor_v2"
    utils._rebuild_tensor_v2 = _rebuild_tensor_v2  # type: ignore[attr-defined]
    classes = {}
    for dtype, (name, _) in STORAGES.items():
        cls = type(name, (), {"__module__": "torch"})
        setattr(torch, name, cls)
        classes[dtype] = cls

    class Storage:
        def __init__(self, dtype: str, n: int):
            self.dtype, self.n = dtype, n

    class Tensor:
        def __init__(self, dtype: str, shape: list[int]):
            n = 1
            for s in shape:
                n *= s
            self.storage, self.shape = Storage(dtype, n), tuple(shape)

        def __reduce__(self):
            stride = tuple(1 for _ in self.shape)
            return _rebuild_tensor_v2, (
                self.storage,
                0,
                self.shape,
                stride,
                False,
                collections.OrderedDict(),
            )

    class Pickler(pickle.Pickler):
        def persistent_id(self, obj):
            if isinstance(obj, Storage):
                return ("storage", classes[obj.dtype], "0", "cpu", obj.n)
            return None

    sd = collections.OrderedDict((k, Tensor(*v)) for k, v in tensors.items())
    if extra is not None:
        sd["extra"] = extra  # type: ignore[assignment]
    saved = {wrap: sd} if wrap else sd
    out = io.BytesIO()
    if legacy:
        for value in (pth.LEGACY_MAGIC, pth.LEGACY_PROTOCOL, {"little_endian": True}):
            pickle.dump(value, out, protocol=2)
    had = {k: sys.modules.get(k) for k in ("torch", "torch._utils")}
    sys.modules |= {"torch": torch, "torch._utils": utils}
    try:
        Pickler(out, protocol=2).dump(saved)
    finally:
        for k, v in had.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    if legacy:
        pickle.dump(["0"], out, protocol=2)
        return out.getvalue() + bytes(64)
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("model/data.pkl", out.getvalue())
        z.writestr("model/version", "3\n")
    return archive.getvalue()


def test_a_pth_files_tensors_are_read_without_running_it(tmp_path):
    path = tmp_path / "4x.pth"
    path.write_bytes(make_pth({f"module.{k}": v for k, v in ESRGAN.items()}))
    header = headers.read_file(path)
    # Its state dict found inside what was saved, the name before every tensor's taken off.
    assert header["conv_first.weight"] == {
        "dtype": "F32",
        "shape": [64, 3, 3, 3],
        "data_offsets": [0, 64 * 3 * 3 * 3 * 4],
    }
    shape = headers.describe(header)
    assert (shape["kind"], shape["family"], shape["precision"]) == (
        "upscale_models",
        "ESRGAN",
        "fp32",
    )
    # By an upload's name, whatever its file's called while it comes.
    (tmp_path / "x.upload").write_bytes(path.read_bytes())
    assert headers.read_file(tmp_path / "x.upload", "4x.pth") == header
    # Of PyTorch's format before 1.6, as GFPGAN's and RetinaFace's are.
    path.write_bytes(make_pth(ESRGAN, legacy=True))
    assert headers.read_file(path) == header


def test_a_pth_that_holds_more_than_weights_isnt_read(tmp_path):
    """A pickle naming anything but a state dict's few names (here a function that would run a
    command) is refused before anything is made of it."""
    evil = tmp_path / "evil.pth"
    evil.write_bytes(make_pth(ESRGAN, extra=os.system))
    with pytest.raises(pth.NotPth, match="more than a model's weights"):
        headers.read_file(evil)
    old = tmp_path / "old.pth"
    old.write_bytes(b"\x80\x02}q\x00.")  # a bare pickle, not PyTorch's
    with pytest.raises(pth.NotPth, match="isn't a zip or a pickle"):
        headers.read_file(old)
    old.write_bytes(make_pth(ESRGAN, extra=os.system, legacy=True))
    with pytest.raises(pth.NotPth, match="more than a model's weights"):
        headers.read_file(old)
    empty = tmp_path / "empty.pth"
    with zipfile.ZipFile(empty, "w") as z:
        z.writestr("x/version", "3")
    with pytest.raises(pth.NotPth, match="no state dict"):
        headers.read_file(empty)


# ── The folder ──────────────────────────────────────────────────────────────


def test_upscale_models_are_listed_pth_ones_too_and_any_spandrel_may_load(tmp_path):
    ops = make_ops(tmp_path)
    put(tmp_path, "upscale_models/4x_esrgan.safetensors", ESRGAN)
    folder = tmp_path / "data/models/upscale_models"
    (folder / "2x_old.pth").write_bytes(make_pth(ESRGAN))
    # An architecture the store doesn't tell from its header: Spandrel's to tell when it loads.
    put(tmp_path, "upscale_models/1x_other.safetensors", {"head.weight": ("F32", [8, 3])})
    put(tmp_path, "upscale_models/ae.safetensors", VAE)
    # A .pth file elsewhere isn't one of JIG's.
    (tmp_path / "data/models/vae/ae.pth").write_bytes(make_pth(ESRGAN))
    listed = {m["name"]: m for m in asyncio.run(ops.local_models())["images"]}
    assert sorted(listed) == [
        "upscale_models/1x_other.safetensors",
        "upscale_models/2x_old.pth",
        "upscale_models/4x_esrgan.safetensors",
        "upscale_models/ae.safetensors",
    ]
    assert listed["upscale_models/2x_old.pth"]["family"] == "ESRGAN"
    other = listed["upscale_models/1x_other.safetensors"]
    assert (other["kind"], other["family"], other["misplaced"]) == ("upscale_models", "", False)
    assert listed["upscale_models/ae.safetensors"]["misplaced"]
    info = asyncio.run(ops.image_model_info("jig:upscale_models/1x_other.safetensors"))
    assert info["runs"] and info["why"] is None
    vae = asyncio.run(ops.image_model_info("upscale_models/ae.safetensors"))
    assert vae["why"] == "upscale_models/ae.safetensors is a VAE: it goes in vae/"


def test_an_upscale_model_is_imported_and_uploaded_into_its_folder(tmp_path):
    ops = make_ops(tmp_path)
    files_folder = Path(ops.path("."))
    files_folder.mkdir(parents=True, exist_ok=True)
    (files_folder / "4x.pth").write_bytes(make_pth(ESRGAN))
    (files_folder / "vae.pth").write_bytes(make_pth({k: ("F32", v[1]) for k, v in VAE.items()}))
    got = asyncio.run(ops.import_model("4x.pth"))
    assert got["value"] == "jig:upscale_models/4x.pth"
    with pytest.raises(Invalid, match="the only kinds JIG takes as a .pth file"):
        asyncio.run(ops.import_model("vae.pth"))

    async def chunks(data: bytes):
        yield data

    up = asyncio.run(ops.upload_model("2x.safetensors", chunks(make_safetensors(ESRGAN))))
    assert up["value"] == "jig:upscale_models/2x.safetensors"
    up = asyncio.run(ops.upload_model("2x_old.pth", chunks(make_pth(ESRGAN))))
    assert up["value"] == "jig:upscale_models/2x_old.pth"
    with pytest.raises(Invalid, match="isn't a PyTorch file JIG reads"):
        asyncio.run(ops.upload_model("bad.pth", chunks(b"nope")))
    assert list((tmp_path / "data/models").glob("*.upload")) == []


# ── The nodes ───────────────────────────────────────────────────────────────

FILES = {"upscale_models/2x.safetensors": 1000}


def test_a_picture_is_upscaled_through_the_nodes(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, FILES)
    gpu(monkeypatch, 8 * GB)
    (tmp_path / "files").mkdir()
    Image.new("RGBA", (40, 30), (10, 20, 30, 128)).save(tmp_path / "files/small.png")
    nodes = [
        node("load", "image.load_upscale_model", values={"file": "2x.safetensors"}),
        node("up", "image.upscale_image", values={"image": "small.png"}),
    ]
    links = [
        link("load", "upscale_model", "up", "upscale_model"),
        link("up", "image", "out", "image"),
    ]
    plan = compile_workflow(
        workflow({"root": group([*nodes, OUT], links, outputs=[sock("image", "image")])}),
        default_registry(),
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

    out, events, said, loaded = asyncio.run(go())
    # The picture, twice as large, kept as an image.
    assert images.image_id(out["image"])
    with Image.open(ops.image_file(out["image"])) as im:
        assert im.size == (80, 60)
    # The model was loaded as an upscale model and on the GPU; the worker said its scale.
    load = next(body for path, body in said if path == "/load")
    assert (load["name"], load["kind"]) == ("upscale_models/2x.safetensors", "upscale_models")
    assert loaded["upscale_models/2x.safetensors"]["scale"] == 2
    upscale = next(body for path, body in said if path == "/upscale")
    assert upscale["most"] == Image.MAX_IMAGE_PIXELS
    # Its progress, a tile at a time, and its leftovers gone.
    shown = [e for e in events if e.get("type") == "node_progress"]
    assert shown[-1]["message"] == "Tile 2 of 2" and shown[-1]["fraction"] == 1.0
    assert not list((tmp_path / "cache/tmp").glob("upscaled-*"))


def test_upscale_image_refuses_what_isnt_an_upscale_model(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {**FILES, "vae/ae.safetensors": 1000}, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    (tmp_path / "files").mkdir()
    Image.new("RGB", (8, 8)).save(tmp_path / "files/p.png")

    async def go():
        vae = await ops.image_part("vae", "ae.safetensors")
        with pytest.raises(Invalid, match="vae/ae.safetensors isn't an upscale model"):
            await ops.upscale_image(vae, "p.png")
        with pytest.raises(Invalid, match="link one from Load Upscale Model"):
            await ops.upscale_image("nope", "p.png")
        with pytest.raises(Invalid, match="Choose an upscale model's file"):
            await ops.upscale_model("")
        model = await ops.upscale_model("2x.safetensors")
        assert model == {
            "file": "upscale_models/2x.safetensors",
            "family": "ESRGAN",
            "weight": "stored",
        }
        await ops.pytorch.stop()

    asyncio.run(go())
