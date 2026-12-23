"""The preprocessors (docs/ai/models/controlnets.md#preprocessing): Canny, Line Art, Soft Edge,
Scribble and Estimate Pose through the nodes on a stand-in for PyTorch's worker (`image_worker.py`),
needing no part loaded, their models downloaded from a stand-in hub the first time and checked
against their pinned SHA-256. The real worker is tried by hand."""

from __future__ import annotations

import asyncio
import hashlib

import pytest
from helpers import OUT, group, hub_files, link, node, sock, workflow
from image_worker import asked, parts
from PIL import Image
from test_files import SETTINGS

from jig.compiler import compile_workflow
from jig.executor import Executor, RunEnv
from jig.operations import Invalid, Unavailable
from jig.operations.preprocess import seen_size
from jig.registry import default_registry
from jig.runtimes.pytorch import preprocessors

FINE, COARSE, HED = b"fine", b"coarse", b"hed"
DETECTOR, POSE = b"\x05yolox", b"\x07rtmpose"


def _hub(monkeypatch, wrong: bool = False, fails: bool = False) -> list[str]:
    """A stand-in for the hub, giving each preprocessor's model (the wrong bytes, with `wrong`);
    the addresses asked for."""
    files = {
        "sk_model.pth": FINE,
        "sk_model2.pth": COARSE,
        "ControlNetHED.pth": HED,
        "yolox_l.onnx": DETECTOR,
        "dw-ll_ucoco_384.onnx": POSE,
    }
    for key, (repo, file, name, _) in preprocessors.MODELS.items():
        pinned = (repo, file, name, hashlib.sha256(files[file]).hexdigest())
        monkeypatch.setitem(preprocessors.MODELS, key, pinned)
    return hub_files(
        monkeypatch, lambda url: b"else" if wrong else files[url.rsplit("/", 1)[1]], fails
    )


def _base(repo: tuple[str, str]) -> str:
    return "https://huggingface.co/{}/resolve/{}".format(*repo)


def _run(tmp_path, ops, kind: str, values: dict):
    outputs = {
        "image.line_art": "lines",
        "image.scribble": "lines",
        "image.estimate_pose": "figure",
    }
    nodes = [node("pre", kind, values={"image": "room.png", **values})]
    links = [link("pre", outputs.get(kind, "edges"), "out", "image")]
    socks = [sock("image", "image")]
    if kind == "image.estimate_pose":
        links.append(link("pre", "pose", "out", "pose"))
        socks.append(sock("pose", "json"))
    plan = compile_workflow(
        workflow({"root": group([*nodes, OUT], links, outputs=socks)}), default_registry()
    )
    assert plan.ok, plan.issues

    async def go():
        env = RunEnv(
            files=tmp_path / "files", settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops
        )
        out = await Executor(plan, lambda e: None, None, env).run()
        said = await asked(ops)
        await ops.pytorch.stop()
        return out, said

    return asyncio.run(go())


def _ops(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {})
    (tmp_path / "files").mkdir()
    Image.new("RGBA", (40, 30), (10, 20, 30, 128)).save(tmp_path / "files/room.png")
    return ops


def test_a_preprocessor_sees_a_picture_at_its_shorter_side_in_eights():
    assert seen_size(900, 600, 512) == (768, 512)
    assert seen_size(300, 451, 512) == (512, 768)
    assert seen_size(1000, 10, 64) == (6400, 64)


def test_canny_finds_edges_through_the_nodes(tmp_path, monkeypatch):
    ops = _ops(tmp_path, monkeypatch)
    out, said = _run(tmp_path, ops, "image.canny", {"low": 50, "high": 150})
    with Image.open(ops.image_file(out["image"])) as im:
        assert (im.size, im.mode, im.getpixel((0, 0))) == ((40, 30), "L", 200 // 8)
    body = next(b for p, b in said if p == "/canny")
    assert (body["low"], body["high"]) == (50, 150)
    # No part is loaded for it.
    assert [p for p, _ in said] == ["/canny"]
    assert not list((tmp_path / "cache/tmp").glob("preprocess-*"))


def test_line_art_downloads_its_model_once(tmp_path, monkeypatch):
    ops = _ops(tmp_path, monkeypatch)
    hub = _hub(monkeypatch)
    out, said = _run(tmp_path, ops, "image.line_art", {"resolution": 300})
    with Image.open(ops.image_file(out["image"])) as im:
        assert (im.size, im.getpixel((0, 0)), im.getpixel((1, 1))) == ((40, 30), 400 // 8, 0)
    body = next(b for p, b in said if p == "/line_art")
    assert (body["width"], body["height"]) == (400, 304)
    assert body["model"] == str(ops.paths.cache / "preprocessors/sk_model.pth")
    base = _base(preprocessors.ANNOTATORS)
    assert hub == [f"{base}/sk_model.pth"]
    _run(tmp_path, ops, "image.line_art", {"resolution": 200})
    assert len(hub) == 1
    # Coarse is its other model.
    out, said = _run(tmp_path, ops, "image.line_art", {"coarse": True})
    with Image.open(ops.image_file(out["image"])) as im:
        assert im.getpixel((1, 1)) == 255
    assert hub[-1] == f"{base}/sk_model2.pth"


def test_soft_edge_and_scribble_share_their_models(tmp_path, monkeypatch):
    ops = _ops(tmp_path, monkeypatch)
    hub = _hub(monkeypatch)
    out, said = _run(tmp_path, ops, "image.soft_edge", {"safe": True})
    with Image.open(ops.image_file(out["image"])) as im:
        assert (im.size, im.getpixel((0, 0)), im.getpixel((1, 0))) == ((40, 30), 680 // 8, 1)
        assert im.getpixel((2, 0)) == HED[0]
    body = next(b for p, b in said if p == "/soft_edge")
    assert (body["kind"], body["width"], body["height"]) == ("hed", 680, 512)
    assert body["model"] == str(ops.paths.cache / "preprocessors/ControlNetHED.pth")
    # Scribble is HED's too, thinned.
    out, said = _run(tmp_path, ops, "image.scribble", {"resolution": 64})
    with Image.open(ops.image_file(out["image"])) as im:
        assert (im.getpixel((0, 0)), im.getpixel((1, 0))) == (88 // 8, 2)
    assert [u.rsplit("/", 1)[1] for u in hub] == ["ControlNetHED.pth"]


def test_estimate_pose_downloads_dwposes_two_models(tmp_path, monkeypatch):
    ops = _ops(tmp_path, monkeypatch)
    hub = _hub(monkeypatch)
    out, said = _run(tmp_path, ops, "image.estimate_pose", {"hands": False, "resolution": 256})
    with Image.open(ops.image_file(out["image"])) as im:
        assert (im.size, im.mode, im.getpixel((0, 0))) == ((40, 30), "RGB", (5, 32, 12))
    assert out["pose"]["people"][0]["pose_keypoints_2d"] == [1.5, 2.5, 0.9]
    assert (out["pose"]["canvas_width"], out["pose"]["canvas_height"]) == (40, 30)
    body = next(b for p, b in said if p == "/pose")
    folder = ops.paths.cache / "preprocessors"
    assert (body["detector"], body["model"]) == tuple(
        str(folder / f) for f in ("yolox_l.onnx", "dw-ll_ucoco_384.onnx")
    )
    # The picture's seen as it is: only the lines' thickness follows Resolution.
    assert "width" not in body
    base = _base(preprocessors.DWPOSE)
    assert hub == [f"{base}/yolox_l.onnx", f"{base}/dw-ll_ucoco_384.onnx"]
    assert sorted(p.name for p in folder.iterdir()) == ["dw-ll_ucoco_384.onnx", "yolox_l.onnx"]
    _run(tmp_path, ops, "image.estimate_pose", {})
    assert len(hub) == 2


def test_the_preprocessors_refuse_what_isnt_theirs(tmp_path, monkeypatch):
    ops = _ops(tmp_path, monkeypatch)

    async def go():
        with pytest.raises(Invalid, match="Low and High are from 0 to 1000"):
            await ops.canny("room.png", 200, 100)
        with pytest.raises(Invalid, match="Low and High are from 0 to 1000"):
            await ops.canny("room.png", 0, 1001)
        with pytest.raises(Invalid, match="Resolution is from 64 to 2048"):
            await ops.line_art("room.png", False, 32)
        with pytest.raises(Invalid, match="Resolution is from 64 to 2048"):
            await ops.scribble("room.png", 4096)
        _hub(monkeypatch, wrong=True)
        with pytest.raises(Unavailable, match="Line Art's model downloaded isn't the one JIG pins"):
            await ops.line_art("room.png")
        _hub(monkeypatch, fails=True)
        with pytest.raises(Unavailable, match="Line Art's coarse model couldn't be downloaded"):
            await ops.line_art("room.png", True)
        with pytest.raises(Unavailable, match="HED's model couldn't be downloaded"):
            await ops.soft_edge("room.png")
        with pytest.raises(Unavailable, match="DWPose's person detector couldn't be downloaded"):
            await ops.estimate_pose("room.png")
        with pytest.raises(Invalid, match="Resolution is from 64 to 2048"):
            await ops.estimate_pose("room.png", resolution=63)
        # Nothing's left of what was downloaded and refused.
        assert not list((ops.paths.cache / "preprocessors").glob("*"))

    asyncio.run(go())


def test_the_preprocessors_say_when_pytorch_isnt_installed(tmp_path):
    from helpers import make_ops

    ops = make_ops(tmp_path)
    (tmp_path / "files").mkdir()
    Image.new("RGB", (8, 8)).save(tmp_path / "files/p.png")
    with pytest.raises(Unavailable, match="PyTorch isn't installed"):
        asyncio.run(ops.canny("p.png"))
