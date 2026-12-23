"""Background models (docs/ai/models/editing-images.md#removing-backgrounds): BiRefNet's files in
`background_models/`, as Hugging Face's repositories save them or as its authors' `.pth` files
have them, told apart by their backbone and listed; and Load Background Model and Remove
Background run on a stand-in for PyTorch's worker (`image_worker.py`), which the real one is
tried against by hand, as Upscale Image is."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from helpers import OUT, group, link, make_ops, node, sock, workflow
from image_worker import HEADERS, asked, parts
from PIL import Image
from test_demand import GB, gpu
from test_files import SETTINGS
from test_image_files import describe, put
from test_upscale_models import make_pth

from jig.compiler import compile_workflow
from jig.executor import Executor, RunEnv
from jig.operations import Invalid
from jig.registry import default_registry

LARGE = HEADERS["background_models"]
# BiRefNet Lite's: Swin-T, six blocks in its third stage where Swin-S has eighteen.
LITE = {
    "bb.patch_embed.proj.weight": ("F32", [96, 3, 4, 4]),
    "bb.layers.2.blocks.5.norm1.weight": ("F32", [384]),
    "decoder.conv_out1.0.weight": ("F32", [1, 60, 1, 1]),
}
SMALL = LITE | {"bb.layers.2.blocks.17.norm1.weight": ("F32", [384])}
# One on PVT's backbone, which JIG doesn't run.
PVT = {
    "bb.patch_embed1.proj.weight": ("F32", [64, 3, 7, 7]),
    "decoder.conv_out1.0.weight": ("F32", [1, 40, 1, 1]),
}


@pytest.mark.parametrize(
    ("tensors", "family"),
    [
        (LARGE, "BiRefNet Swin-L"),
        (LITE, "BiRefNet Swin-T"),
        (SMALL, "BiRefNet Swin-S"),
        # A compiled model's, as its authors' training saves it.
        ({f"_orig_mod.{k}": v for k, v in LITE.items()}, "BiRefNet Swin-T"),
        (PVT, ""),
    ],
)
def test_a_background_model_is_told_from_its_header(tensors, family):
    shape = describe(tensors)
    assert (shape["kind"], shape["family"]) == ("background_models", family)


def test_background_models_are_listed_and_imported(tmp_path):
    ops = make_ops(tmp_path)
    put(tmp_path, "background_models/BiRefNet.safetensors", LARGE)
    folder = tmp_path / "data/models/background_models"
    (folder / "BiRefNet_lite-epoch_100.pth").write_bytes(make_pth(LITE, wrap=None))
    put(tmp_path, "depth_models/BiRefNet.safetensors", LARGE)
    listed = {m["name"]: m for m in asyncio.run(ops.local_models())["images"]}
    assert {k: (v["family"], v["misplaced"]) for k, v in listed.items() if "BiRefNet" in k} == {
        "background_models/BiRefNet.safetensors": ("BiRefNet Swin-L", False),
        "background_models/BiRefNet_lite-epoch_100.pth": ("BiRefNet Swin-T", False),
        "depth_models/BiRefNet.safetensors": ("BiRefNet Swin-L", True),
    }
    info = asyncio.run(ops.image_model_info("background_models/BiRefNet.safetensors"))
    assert info["runs"] and info["kind"] == "background_models" and info["why"] is None
    wrong = asyncio.run(ops.image_model_info("depth_models/BiRefNet.safetensors"))
    assert wrong["why"] == (
        "depth_models/BiRefNet.safetensors is a background model: it goes in background_models/"
    )
    files_folder = Path(ops.path("."))
    files_folder.mkdir(parents=True, exist_ok=True)
    (files_folder / "lite.pth").write_bytes(make_pth(LITE, wrap=None))
    got = asyncio.run(ops.import_model("lite.pth"))
    assert got["value"] == "jig:background_models/lite.pth"


# ── The nodes ───────────────────────────────────────────────────────────────


def _run(tmp_path, ops, picture: str):
    nodes = [
        node("model", "image.load_background_model", values={"file": "BiRefNet.safetensors"}),
        node("cut", "image.remove_background", values={"image": picture, "resolution": 1000}),
    ]
    links = [
        link("model", "background_model", "cut", "background_model"),
        link("cut", "image", "out", "image"),
        link("cut", "mask", "out", "mask"),
    ]
    outputs = [sock("image", "image"), sock("mask", "image")]
    plan = compile_workflow(
        workflow({"root": group([*nodes, OUT], links, outputs=outputs)}), default_registry()
    )
    assert plan.ok, plan.issues

    async def go():
        env = RunEnv(
            files=tmp_path / "files", settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops
        )
        out = await Executor(plan, lambda e: None, None, env).run()
        said = await asked(ops)
        loaded = dict(ops.pytorch.worker.parts)
        await ops.pytorch.stop()
        return out, said, loaded

    return asyncio.run(go())


def test_a_background_is_removed_through_the_nodes(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {"background_models/BiRefNet.safetensors": 1000})
    gpu(monkeypatch, 8 * GB)
    (tmp_path / "files").mkdir()
    Image.new("RGB", (40, 30), (10, 20, 30)).save(tmp_path / "files/cat.png")
    out, said, loaded = _run(tmp_path, ops, "cat.png")
    with Image.open(ops.image_file(out["image"])) as im:
        assert (im.size, im.mode) == ((40, 30), "RGBA")
        assert im.getpixel((5, 5)) == (10, 20, 30, 255)
        assert im.getpixel((35, 5)) == (10, 20, 30, 0)
    with Image.open(ops.image_file(out["mask"])) as im:
        # Seen at 1000 rounded to 32.
        assert (im.size, im.mode, im.getpixel((0, 0))) == ((40, 30), "L", 992 // 8)
    body = next(b for p, b in said if p == "/background")
    assert body["side"] == 992
    assert loaded["background_models/BiRefNet.safetensors"]["device"] == "gpu"
    assert not list((tmp_path / "cache/tmp").glob("background-*"))


def test_remove_background_refuses_what_isnt_its(tmp_path, monkeypatch):
    files = {"background_models/b.safetensors": 1000, "depth_models/d.safetensors": 1000}
    ops = parts(tmp_path, monkeypatch, files, None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    (tmp_path / "files").mkdir()
    Image.new("RGB", (8, 8)).save(tmp_path / "files/p.png")

    async def go():
        model = await ops.background_model("b.safetensors")
        assert model == {"file": "background_models/b.safetensors",
                         "family": "BiRefNet Swin-L", "weight": "stored"}  # fmt: skip
        depth = await ops.depth_model("d.safetensors")
        with pytest.raises(Invalid, match="d.safetensors isn't a background model"):
            await ops.remove_background(depth, "p.png")
        with pytest.raises(Invalid, match="link one from Load Background Model"):
            await ops.remove_background("nope", "p.png")
        with pytest.raises(Invalid, match="Choose a background model's file"):
            await ops.background_model("")
        with pytest.raises(Invalid, match="Resolution is from 256 to 2560"):
            await ops.remove_background(model, "p.png", 100)
        await ops.pytorch.stop()

    asyncio.run(go())
