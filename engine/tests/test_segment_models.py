"""Segment models (docs/ai/models/editing-images.md#segmenting): SAM 2's files in `segment_models/`,
as Hugging Face's repositories save them or as its authors' `.pt` files have them, told apart by
their backbone and listed; the Marks value; and Load Segment Model and Segment run on a stand-in for
PyTorch's worker (`image_worker.py`), which the real one is tried against by hand, as Upscale
Image is."""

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

from jig import marks, types
from jig.compiler import compile_workflow
from jig.executor import Executor, RunEnv
from jig.operations import Invalid
from jig.registry import default_registry
from jig.runtimes.pytorch.serving.marking import objects

TINY = HEADERS["segment_models"]
# SAM 2.1 Large's, as transformers saves it: 144 wide, 48 blocks.
LARGE = {
    "vision_encoder.backbone.patch_embed.projection.weight": ("F32", [144, 3, 7, 7]),
    "vision_encoder.backbone.blocks.47.layer_norm1.weight": ("F32", [1152]),
    "mask_decoder.iou_token.weight": ("F32", [1, 256]),
}
# A Hiera of a size none of SAM 2's are.
ODD = LARGE | {"vision_encoder.backbone.blocks.50.layer_norm1.weight": ("F32", [1152])}


@pytest.mark.parametrize(
    ("tensors", "family"),
    [(TINY, "SAM 2 Tiny"), (LARGE, "SAM 2 Large"), (ODD, "")],
)
def test_a_segment_model_is_told_from_its_header(tensors, family):
    shape = describe(tensors)
    assert (shape["kind"], shape["family"]) == ("segment_models", family)


def test_segment_models_are_listed_and_imported(tmp_path):
    ops = make_ops(tmp_path)
    put(tmp_path, "segment_models/sam2.1-hiera-large.safetensors", LARGE)
    folder = tmp_path / "data/models/segment_models"
    # Its authors' `.pt`, the state dict under "model".
    (folder / "sam2.1_hiera_tiny.pt").write_bytes(make_pth(TINY, wrap="model"))
    listed = {m["name"]: m for m in asyncio.run(ops.local_models())["images"]}
    assert {k: v["family"] for k, v in listed.items() if k.startswith("segment_models/")} == {
        "segment_models/sam2.1-hiera-large.safetensors": "SAM 2 Large",
        "segment_models/sam2.1_hiera_tiny.pt": "SAM 2 Tiny",
    }
    files_folder = Path(ops.path("."))
    files_folder.mkdir(parents=True, exist_ok=True)
    (files_folder / "tiny.pt").write_bytes(make_pth(TINY, wrap="model"))
    got = asyncio.run(ops.import_model("tiny.pt"))
    assert got["value"] == "jig:segment_models/tiny.pt"
    # Only SAM 2's are taken as a `.pt`.
    (files_folder / "lite.pt").write_bytes(make_pth(HEADERS["background_models"], wrap=None))
    with pytest.raises(Invalid, match="SAM 2's as .pt"):
        asyncio.run(ops.import_model("lite.pt"))


def test_marks_are_read_from_json():
    given = {"points": [[10, 20], [30, 40, 0]], "boxes": [[50, 60, 5, 6]]}
    assert marks.normalize(given) == {
        "points": [[10.0, 20.0, 1.0], [30.0, 40.0, 0.0]],
        "boxes": [[5.0, 6.0, 50.0, 60.0]],
    }
    assert types.convert('{"boxes": [[1, 2, 3, 4]]}', "json", "marks")["boxes"] == [
        [1.0, 2.0, 3.0, 4.0]
    ]
    assert marks.normalize(None) == marks.default()
    with pytest.raises(TypeError):
        marks.normalize({"points": [[1]]})
    with pytest.raises(ValueError):
        marks.normalize({"points": [[1, float("nan")]]})
    # From the bottom left to the top left of a picture 100 high.
    top = marks.from_top({"points": [[1.0, 10.0, 1.0]], "boxes": [[0.0, 0.0, 5.0, 20.0]]}, 100)
    assert top == {"points": [[1.0, 90.0, 1.0]], "boxes": [[0.0, 80.0, 5.0, 100.0]]}


def test_marks_are_objects_and_a_loose_point_left_out_makes_none():
    box, small = [0, 0, 100, 100], [10, 10, 30, 30]
    inside, outside = [20, 20, 1], [200, 200, 1]
    # The smallest box holding a point has it; points to include in no box are one more.
    assert objects([inside, outside], [box, small]) == [
        {"box": box, "points": []},
        {"box": small, "points": [inside]},
        {"box": None, "points": [outside]},
    ]
    # One to leave out in no box is left out of every object, never one of its own.
    left_out = [300, 300, 0]
    assert objects([left_out], [box]) == [{"box": box, "points": [left_out]}]
    assert objects([outside, left_out], []) == [{"box": None, "points": [outside, left_out]}]
    assert objects([left_out], []) == []


# ── The nodes ───────────────────────────────────────────────────────────────


def _run(tmp_path, ops, picture: str, given: dict):
    nodes = [
        node("model", "image.load_segment_model", values={"file": "sam.safetensors"}),
        node("seg", "image.segment", values={"image": picture, "marks": given}),
    ]
    links = [
        link("model", "segment_model", "seg", "segment_model"),
        link("seg", "image", "out", "image"),
        link("seg", "mask", "out", "mask"),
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


def test_marked_objects_are_segmented_through_the_nodes(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {"segment_models/sam.safetensors": 1000})
    gpu(monkeypatch, 8 * GB)
    (tmp_path / "files").mkdir()
    Image.new("RGB", (40, 30), (10, 20, 30)).save(tmp_path / "files/cat.png")
    # A box over the bottom half's left, counted from the bottom left.
    given = {"points": [[5, 5, 1], [6, 6, 0]], "boxes": [[2, 0, 20, 15]]}
    out, said, loaded = _run(tmp_path, ops, "cat.png", given)
    body = next(b for p, b in said if p == "/segment")
    assert body["boxes"] == [[2.0, 15.0, 20.0, 30.0]]
    assert body["points"] == [[5.0, 25.0, 1.0], [6.0, 24.0, 0.0]]
    with Image.open(ops.image_file(out["mask"])) as im:
        assert (im.size, im.mode, im.getpixel((0, 0))) == ((40, 30), "L", 2)
        assert im.getpixel((10, 25)) == 255
        assert im.getpixel((10, 5)) == 0
    with Image.open(ops.image_file(out["image"])) as im:
        assert im.getpixel((10, 25)) == (10, 20, 30, 255)
        assert im.getpixel((30, 5)) == (10, 20, 30, 0)
    assert loaded["segment_models/sam.safetensors"]["device"] == "gpu"
    assert not list((tmp_path / "cache/tmp").glob("segment-*"))


def test_segment_refuses_what_isnt_its(tmp_path, monkeypatch):
    files = {"segment_models/s.safetensors": 1000, "depth_models/d.safetensors": 1000}
    ops = parts(tmp_path, monkeypatch, files, None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    (tmp_path / "files").mkdir()
    Image.new("RGB", (8, 8)).save(tmp_path / "files/p.png")
    box = {"boxes": [[1, 1, 4, 4]]}

    async def go():
        model = await ops.segment_model("s.safetensors")
        assert model == {"file": "segment_models/s.safetensors",
                         "family": "SAM 2 Tiny", "weight": "stored"}  # fmt: skip
        depth = await ops.depth_model("d.safetensors")
        with pytest.raises(Invalid, match="d.safetensors isn't a segment model"):
            await ops.segment(depth, "p.png", box)
        with pytest.raises(Invalid, match="link one from Load Segment Model"):
            await ops.segment("nope", "p.png", box)
        with pytest.raises(Invalid, match="Mark what to segment"):
            await ops.segment(model, "p.png", {"points": [[1, 1, 0]]})
        with pytest.raises(Invalid, match="Those marks can't be read"):
            await ops.segment(model, "p.png", {"boxes": [[1]]})
        await ops.pytorch.stop()

    asyncio.run(go())
