"""Wan VACE (docs/ai/models/video.md#wan-vace): its files told from their headers, Wan VACE to
Video's conditionings carrying its control frames and its latent a reference picture's frame, which
Sample drops, its refusals, and Generate Video From Frames. A stand-in answers for PyTorch's worker
(`image_worker.py`); the real one is tried by hand."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from helpers import OUT, group, link, node, sock, workflow
from image_worker import asked, parts
from PIL import Image
from test_files import SETTINGS
from test_image_files import describe
from test_video_generation import consented
from wan_files import WAN_VACE_T2V

from jig import conditionings
from jig.compiler import compile_workflow
from jig.document import Workflow
from jig.executor import Executor, RunEnv
from jig.operations import Invalid
from jig.registry import default_registry
from jig.sharing import DEFAULTS_DIR as DEFAULTS

FILES = {
    "diffusion_models/wan_vace.safetensors": 1000,
    "diffusion_models/wan.safetensors": 1000,
    "text_encoders/umt5.safetensors": 1000,
    "text_encoders/qwen.safetensors": 1000,
    "vae/wan_vae.safetensors": 1000,
    "vae/wan22_vae.safetensors": 1000,
}
PATCH = "model.diffusion_model.patch_embedding.weight"


@pytest.mark.parametrize(
    ("tensors", "family"),
    [
        (WAN_VACE_T2V, "Wan 2.1 VACE 1.3B"),
        ({**WAN_VACE_T2V, PATCH: ("F16", [5120, 16, 1, 2, 2])}, "Wan 2.1 VACE 14B"),
        # diffusers' names.
        (
            {
                "patch_embedding.weight": ("BF16", [1536, 16, 1, 2, 2]),
                "condition_embedder.time_proj.weight": ("BF16", [9216, 1536]),
                "vace_blocks.0.proj_in.weight": ("BF16", [1536, 1536]),
            },
            "Wan 2.1 VACE 1.3B",
        ),
    ],
)
def test_vaces_files_are_told_from_their_headers(tensors, family):
    got = describe(tensors)
    assert (got["kind"], got["family"]) == ("diffusion_models", family)


def _pictures(tmp_path: Path, ops=None) -> None:
    """The control frames, their mask and a reference picture, its person said to have agreed
    for `ops` (#consent's ask)."""
    (tmp_path / "files").mkdir(exist_ok=True)
    for i in range(2):
        Image.new("RGB", (100, 60), (i * 200, 0, 0)).save(tmp_path / f"files/frame{i}.png")
    Image.new("L", (100, 60), 255).save(tmp_path / "files/mask.png")
    Image.new("RGB", (40, 40), (0, 0, 200)).save(tmp_path / "files/look.png")
    if ops is not None:
        consented(ops, tmp_path / "files/look.png")


GRAPH = [
    node("dm", "image.load_diffusion_model", values={"file": "wan_vace.safetensors"}),
    node("te", "image.load_text_encoder", values={"file": "umt5.safetensors"}),
    node("vae", "image.load_vae", values={"file": "wan_vae.safetensors"}),
    node("pos", "image.encode_prompt", values={"text": "A fox in the snow"}),
    node("neg", "image.encode_prompt", values={"text": "blurry"}),
    node(
        "vace",
        "image.wan_vace_to_video",
        values={
            "width": 320,
            "height": 192,
            "frames": 9,
            "strength": 0.8,
            "control_frames": ["frame0.png", "frame1.png"],
            "control_masks": ["mask.png"],
            "reference_image": "look.png",
        },
    ),
    node("noise", "image.random_noise", values={"seed": 5}),
    node("sched", "image.basic_scheduler", values={"steps": 3}),
    node("guide", "image.cfg_guider", values={"cfg": 6.0}),
    node("sample", "image.sample", values={"sampler": "euler"}),
    node("decode", "image.vae_decode"),
]
LINKS = [
    link("te", "text_encoder", "pos", "text_encoder"),
    link("te", "text_encoder", "neg", "text_encoder"),
    link("pos", "conditioning", "vace", "positive"),
    link("neg", "conditioning", "vace", "negative"),
    link("vae", "vae", "vace", "vae"),
    link("dm", "model", "sched", "model"),
    link("dm", "model", "guide", "model"),
    link("vace", "positive", "guide", "positive"),
    link("vace", "negative", "guide", "negative"),
    link("noise", "noise", "sample", "noise"),
    link("guide", "guider", "sample", "guider"),
    link("sched", "sigmas", "sample", "sigmas"),
    link("vace", "latent", "sample", "latent"),
    link("sample", "output", "decode", "latent"),
    link("vae", "vae", "decode", "vae"),
    link("decode", "images", "out", "frames"),
    link("sample", "output", "out", "latent"),
    link("vace", "positive", "out", "positive"),
]


def _run(tmp_path, monkeypatch, nodes=GRAPH, given=None):
    ops = parts(tmp_path, monkeypatch, FILES, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    _pictures(tmp_path, ops)
    outputs = [sock("frames", "image"), sock("latent", "latent"), sock("positive", "conditioning")]
    doc = workflow({"root": group([*nodes, OUT], LINKS, outputs=outputs)})
    plan = compile_workflow(doc, default_registry())
    assert plan.ok, plan.issues
    env = RunEnv(files=tmp_path / "files", settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops)

    async def go():
        out = await Executor(plan, lambda e: None, given, env).run()
        said = await asked(ops)
        await ops.pytorch.stop()
        return out, said

    return ops, *asyncio.run(go())


def test_a_video_follows_control_frames(tmp_path, monkeypatch):
    ops, out, said = _run(tmp_path, monkeypatch)
    # Wan 2.1's VAE is given the frames, the masks and the reference picture, at the video's size
    # and length...
    vace = next(body for path, body in said if path == "/vace")
    assert [Path(p).name for p in vace["frames"]] == ["frame0.png", "frame1.png"]
    assert len(vace["masks"]) == 1 and vace["reference"].endswith("look.png")
    assert (vace["width"], vace["height"], vace["length"]) == (320, 192, 9)
    # ...and the conditionings carry what it made, at Strength.
    data = Path(ops._tensor(out["positive"], "conditioning")).read_bytes()
    assert conditionings.vace(data) == {"strength": 0.8, "tensor": "vace"}
    assert conditionings.described(data)[0] == "umT5-XXL"
    # Sample makes the reference picture's frame before the video, and drops it.
    sample = next(body for path, body in said if path == "/sample")
    assert (sample["trim"], sample["frames"]) == (1, 9)
    assert out["latent"]["frames"] == 9 and "trim" not in out["latent"]
    assert len(out["frames"]) == 9
    # The worker's file of the context isn't kept once the conditionings carry it.
    kept = [f.read_bytes()[:64] for f in ops.tensors.folder.glob("*.safetensors")]
    assert kept and not any(b'{"context"' in d for d in kept)


def test_with_nothing_to_follow_the_conditionings_pass(tmp_path, monkeypatch):
    values = {"control_frames": [], "control_masks": [], "reference_image": ""}
    nodes = [{**n, "values": {**n["values"], **values}} if n["id"] == "vace" else n for n in GRAPH]
    ops, out, said = _run(tmp_path, monkeypatch, nodes)
    assert all(path != "/vace" for path, _ in said)
    data = Path(ops._tensor(out["positive"], "conditioning")).read_bytes()
    assert conditionings.vace(data) is None
    assert next(body for path, body in said if path == "/sample")["trim"] == 0


def test_wan_vace_to_video_refuses(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, FILES, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    _pictures(tmp_path, ops)

    async def go():
        te = await ops.image_part("text_encoders", "umt5.safetensors")
        qwen = await ops.image_part("text_encoders", "qwen.safetensors")
        vae = await ops.image_part("vae", "wan_vae.safetensors")
        wan22 = await ops.image_part("vae", "wan22_vae.safetensors")
        pos = await ops.encode_prompt(te, "A fox")
        other = await ops.encode_prompt(qwen, "A fox")
        frames = ["frame0.png"]
        with pytest.raises(Invalid, match="needs Wan 2.1's VAE"):
            await ops.wan_vace_to_video(pos, None, wan22, 64, 64, 5, control_frames=frames)
        with pytest.raises(Invalid, match="Strength is from 0 to 10"):
            await ops.wan_vace_to_video(pos, None, vae, 64, 64, 5, strength=11)
        with pytest.raises(Invalid, match="Positive is Qwen3 4B's conditioning"):
            await ops.wan_vace_to_video(other, None, vae, 64, 64, 5, control_frames=frames)
        made = await ops.wan_vace_to_video(pos, None, vae, 64, 64, 5, control_frames=frames)
        assert made["negative"] is None and "trim" not in made["latent"]
        with pytest.raises(Invalid, match="carries control frames already"):
            await ops.wan_vace_to_video(
                made["positive"], None, vae, 64, 64, 5, control_frames=frames
            )
        # Sample refuses them for a model that isn't VACE's.
        wan = await ops.image_part("diffusion_models", "wan.safetensors")
        guider = ops.guider(wan, made["positive"])
        sigmas = ops.image_sigmas(wan, "simple", 2, 1.0)
        with pytest.raises(Invalid, match="carries Wan VACE's control frames"):
            await ops.sample({"seed": 1}, guider, "euler", sigmas, made["latent"])
        await ops.pytorch.stop()

    asyncio.run(go())


def test_generate_video_from_frames(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, FILES, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    _pictures(tmp_path, ops)
    doc = Workflow.model_validate(
        json.loads((DEFAULTS / "workflows/default-generate-video.json").read_text())
    )
    plan = compile_workflow(doc, default_registry())
    assert plan.ok, plan.issues
    given = {
        "mode": "frames",
        "image": "look.png",
        "control_frames": ["frame0.png", "frame1.png"],
        "prompt": "A fox",
        "width": 64,
        "height": 64,
        "frames": 5,
        "steps": 4,
        "frames_model": "wan_vace.safetensors",
        "text_vae": "wan_vae.safetensors",
        "text_encoder": "umt5.safetensors",
    }
    env = RunEnv(files=tmp_path / "files", settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops)

    async def go():
        out = await Executor(plan, lambda e: None, given, env).run()
        said = await asked(ops)
        await ops.pytorch.stop()
        return out, said

    out, said = asyncio.run(go())
    # From Frames: VACE's model and Wan 2.1's VAE, Image its reference, 16 frames a second.
    assert out["video"]["frame_rate"] == 16.0 and len(out["video"]["images"]) == 5
    loaded = {body["path"].rpartition("/")[2] for path, body in said if path == "/load"}
    assert {"wan_vace.safetensors", "wan_vae.safetensors"} <= loaded
    vace = next(body for path, body in said if path == "/vace")
    assert len(vace["frames"]) == 2 and vace["reference"].endswith("look.png")
    sample = next(body for path, body in said if path == "/sample")
    assert sample["trim"] == 1 and sample["start"] is None


def test_only_the_first_frames_are_read(tmp_path, monkeypatch):
    # Control frames and masks past Frames aren't followed, so they're neither read nor sent: one
    # that's missing past them isn't found missing.
    ops = parts(tmp_path, monkeypatch, FILES, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    _pictures(tmp_path, ops)

    async def go():
        te = await ops.image_part("text_encoders", "umt5.safetensors")
        vae = await ops.image_part("vae", "wan_vae.safetensors")
        pos = await ops.encode_prompt(te, "A fox")
        frames = ["frame0.png", "frame1.png"] * 3 + ["missing.png"]
        masks = ["mask.png"] * 6 + ["missing.png"]
        await ops.wan_vace_to_video(
            pos, None, vae, 64, 64, 5, control_frames=frames, control_masks=masks
        )
        said = await asked(ops)
        await ops.pytorch.stop()
        return said

    vace = next(body for path, body in asyncio.run(go()) if path == "/vace")
    sent = [Path(p).name for p in vace["frames"]]
    assert sent == ["frame0.png", "frame1.png"] * 2 + ["frame0.png"]
    assert len(vace["masks"]) == 5 and vace["length"] == 5
