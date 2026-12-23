"""Depth models (docs/ai/models/controlnets.md#estimating-depth): Depth Anything V2's files in
`depth_models/`, as transformers saves them or as its authors' `.pth` files have them, told apart by
size and listed; a repository's `model.safetensors` saved by the repository's name; and Load Depth
Model and Estimate Depth run on a stand-in for PyTorch's worker (`image_worker.py`), which the real
one is tried against by hand, as Upscale Image is."""

from __future__ import annotations

import asyncio
from pathlib import Path

import httpx2 as httpx
import pytest
from helpers import OUT, group, link, make_ops, node, sock, workflow
from image_worker import HEADERS, asked, parts
from model_hub import Hub
from PIL import Image
from test_demand import GB, gpu
from test_files import SETTINGS
from test_image_files import describe, make_safetensors, put
from test_upscale_models import make_pth

from jig import hardware, web
from jig.compiler import compile_workflow
from jig.executor import Executor, RunEnv
from jig.operations import Invalid
from jig.operations.depth import seen_at
from jig.registry import default_registry
from jig.runtimes import hub, hub_images

SMALL = HEADERS["depth_models"]
# Its authors' Large, as `depth_anything_v2_vitl.pth` has it.
ORIGINAL_LARGE = {
    "pretrained.patch_embed.proj.weight": ("F32", [1024, 3, 14, 14]),
    "pretrained.blocks.0.attn.qkv.weight": ("F32", [3072, 1024]),
    "depth_head.scratch.output_conv2.2.weight": ("F32", [1, 32, 1, 1]),
}


@pytest.mark.parametrize(
    ("tensors", "family"),
    [
        (SMALL, "Depth Anything V2 Small"),
        ({k: ("F32", [768, *v[1][1:]]) if "patch" in k else v for k, v in SMALL.items()},
         "Depth Anything V2 Base"),
        (ORIGINAL_LARGE, "Depth Anything V2 Large"),
        ({f"module.{k}": v for k, v in ORIGINAL_LARGE.items()}, "Depth Anything V2 Large"),
        # A Giant's, which isn't released, so JIG pins no configuration for it.
        ({k: ("F32", [1536, *v[1][1:]]) if "patch" in k else v for k, v in SMALL.items()}, ""),
    ],
)  # fmt: skip
def test_a_depth_model_is_told_from_its_header(tensors, family):
    shape = describe(tensors)
    assert (shape["kind"], shape["family"]) == ("depth_models", family)


def test_depth_models_are_listed_and_imported(tmp_path):
    ops = make_ops(tmp_path)
    put(tmp_path, "depth_models/small.safetensors", SMALL)
    folder = tmp_path / "data/models/depth_models"
    (folder / "depth_anything_v2_vitl.pth").write_bytes(make_pth(ORIGINAL_LARGE, wrap=None))
    put(tmp_path, "upscale_models/small.safetensors", SMALL)
    listed = {m["name"]: m for m in asyncio.run(ops.local_models())["images"]}
    assert {k: (v["family"], v["misplaced"]) for k, v in listed.items() if "small" in k or
            "vitl" in k} == {
        "depth_models/depth_anything_v2_vitl.pth": ("Depth Anything V2 Large", False),
        "depth_models/small.safetensors": ("Depth Anything V2 Small", False),
        "upscale_models/small.safetensors": ("Depth Anything V2 Small", True),
    }  # fmt: skip
    info = asyncio.run(ops.image_model_info("depth_models/small.safetensors"))
    assert info["runs"] and info["kind"] == "depth_models" and info["why"] is None
    wrong = asyncio.run(ops.image_model_info("upscale_models/small.safetensors"))
    assert (
        wrong["why"]
        == "upscale_models/small.safetensors is a depth model: it goes in depth_models/"
    )
    files_folder = Path(ops.path("."))
    files_folder.mkdir(parents=True, exist_ok=True)
    (files_folder / "vits.pth").write_bytes(make_pth(SMALL, wrap=None))
    got = asyncio.run(ops.import_model("vits.pth"))
    assert got["value"] == "jig:depth_models/vits.pth"


def test_a_repositorys_model_safetensors_is_saved_by_the_repositorys_name(tmp_path, monkeypatch):
    data = make_safetensors(SMALL, data=2000)
    served = Hub({"depth-anything/Depth-Anything-V2-Small-hf": {"model.safetensors": data,
                                                                "config.json": b"{}"}})  # fmt: skip
    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(served))
    monkeypatch.setattr(hardware, "gpus", lambda: [])
    monkeypatch.setattr(hardware, "memory", lambda: {"total": 32 * GB, "available": 24 * GB})
    ops = make_ops(tmp_path)
    repo = "hf.co/depth-anything/Depth-Anything-V2-Small-hf"
    got = asyncio.run(ops.browse_models(repo))
    name = "depth_models/Depth-Anything-V2-Small-hf.safetensors"
    assert [i["name"] for i in got["images"]] == [name]
    assert asyncio.run(ops.pull_model(repo))["value"] == f"jig:{name}"
    assert (tmp_path / "data/models" / name).read_bytes() == data


def test_only_a_file_named_for_what_it_is_is_named_by_its_repository():
    src = hub.Source(hub="https://huggingface.co", repo="black-forest-labs/FLUX.1-dev")
    assert hub_images.image_file_name(src, "ae.safetensors") == "ae.safetensors"
    assert hub_images.image_file_name(src, "vae/diffusion_pytorch_model.safetensors") == (
        "FLUX.1-dev-vae.safetensors"
    )
    assert hub_images.image_file_name(hub.Source(url="https://x.example/model.safetensors"),
                               "model.safetensors") == "model.safetensors"  # fmt: skip


def test_a_picture_is_seen_at_its_shorter_side_in_patches():
    assert seen_at(451, 300, 518) == (784, 518)
    assert seen_at(300, 451, 518) == (518, 784)
    # Never below the resolution: a side rounding down is rounded up instead.
    assert seen_at(1000, 1000, 520) == (532, 532)


# ── The nodes ───────────────────────────────────────────────────────────────


def _run(tmp_path, ops, picture: str):
    nodes = [
        node("model", "image.load_depth_model", values={"file": "small.safetensors"}),
        node("depth", "image.estimate_depth", values={"image": picture, "resolution": 700}),
    ]
    links = [
        link("model", "depth_model", "depth", "depth_model"),
        link("depth", "depth", "out", "image"),
    ]
    plan = compile_workflow(
        workflow({"root": group([*nodes, OUT], links, outputs=[sock("image", "image")])}),
        default_registry(),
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


def test_depth_is_estimated_through_the_nodes(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {"depth_models/small.safetensors": 1000})
    gpu(monkeypatch, 8 * GB)
    (tmp_path / "files").mkdir()
    Image.new("RGBA", (40, 30), (10, 20, 30, 128)).save(tmp_path / "files/room.png")
    out, said, loaded = _run(tmp_path, ops, "room.png")
    with Image.open(ops.image_file(out["image"])) as im:
        # Of the picture's size, grey, and seen at 700 on its shorter side, rounded to 14.
        assert (im.size, im.mode) == ((40, 30), "L")
        assert im.getpixel((0, 0)) == 938 // 14
    body = next(b for p, b in said if p == "/depth")
    assert (body["width"], body["height"]) == (938, 700)
    assert loaded["depth_models/small.safetensors"]["device"] == "gpu"
    assert not list((tmp_path / "cache/tmp").glob("depth-*"))


def test_a_photo_is_seen_turned_as_its_exif_says(tmp_path, monkeypatch):
    """As the worker reads a picture's pixels as they're stored, a photo turned by its EXIF is
    given it turned, as it's shown (`images.turned`), as every image step's picture is."""
    ops = parts(tmp_path, monkeypatch, {"depth_models/small.safetensors": 1000})
    gpu(monkeypatch, 8 * GB)
    (tmp_path / "files").mkdir()
    exif = Image.Exif()
    exif[0x0112] = 6  # turned a quarter clockwise to be shown
    Image.new("RGB", (40, 30), (200, 10, 10)).save(tmp_path / "files/phone.jpg", exif=exif)
    out, said, _ = _run(tmp_path, ops, "phone.jpg")
    body = next(b for p, b in said if p == "/depth")
    assert (body["width"], body["height"]) == (700, 938)
    with Image.open(body["image"]) as given:
        assert given.size == (30, 40) and given.getexif().get(0x0112, 1) == 1
    with Image.open(ops.image_file(out["image"])) as im:
        assert im.size == (30, 40)


def test_estimate_depth_refuses_what_isnt_its(tmp_path, monkeypatch):
    files = {"depth_models/small.safetensors": 1000, "upscale_models/2x.safetensors": 1000}
    ops = parts(tmp_path, monkeypatch, files, None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    (tmp_path / "files").mkdir()
    Image.new("RGB", (8, 8)).save(tmp_path / "files/p.png")

    async def go():
        model = await ops.depth_model("small.safetensors")
        assert model == {"file": "depth_models/small.safetensors",
                         "family": "Depth Anything V2 Small", "weight": "stored"}  # fmt: skip
        upscaler = await ops.upscale_model("2x.safetensors")
        with pytest.raises(Invalid, match="2x.safetensors isn't a depth model"):
            await ops.estimate_depth(upscaler, "p.png")
        with pytest.raises(Invalid, match="link one from Load Depth Model"):
            await ops.estimate_depth("nope", "p.png")
        with pytest.raises(Invalid, match="Choose a depth model's file"):
            await ops.depth_model("")
        with pytest.raises(Invalid, match="Resolution is from 140 to 2044"):
            await ops.estimate_depth(model, "p.png", 100)
        await ops.pytorch.stop()

    asyncio.run(go())
