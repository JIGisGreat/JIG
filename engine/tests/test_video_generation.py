"""Generating video (docs/ai/models/video.md): Wan's files told from their headers,
Empty Video Latent's frames and Start Image, and a video made through the image nodes, VAE Decode
giving its frames and Images to Video making them Media, as Generate Video ships, From Text or
From Image. A stand-in answers for PyTorch's worker (`image_worker.py`); the real one is tried by
hand."""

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
from wan_files import UMT5, WAN_T2V, WAN_VAE

from jig import images, references, types
from jig.compiler import compile_workflow
from jig.document import Workflow
from jig.executor import Executor, RunEnv
from jig.operations import Invalid
from jig.registry import default_registry
from jig.runtimes.pytorch import schedulers
from jig.sharing import DEFAULTS_DIR as DEFAULTS

FILES = {
    "diffusion_models/wan.safetensors": 1000,
    "text_encoders/umt5.safetensors": 1000,
    "vae/wan_vae.safetensors": 1000,
    "diffusion_models/wan22.safetensors": 1000,
    "vae/wan22_vae.safetensors": 1000,
    "vae/ae.safetensors": 1000,
}
PATCH = "model.diffusion_model.patch_embedding.weight"


@pytest.mark.parametrize(
    ("tensors", "kind", "family"),
    [
        (WAN_T2V, "diffusion_models", "Wan 2.1 T2V 1.3B"),
        ({**WAN_T2V, PATCH: ("BF16", [5120, 16, 1, 2, 2])}, "diffusion_models", "Wan 2.1 T2V 14B"),
        ({**WAN_T2V, PATCH: ("BF16", [3072, 48, 1, 2, 2])}, "diffusion_models", "Wan 2.2 TI2V 5B"),
        (
            {**WAN_T2V, "model.diffusion_model.img_emb.proj.1.weight": ("BF16", [5120, 1280])},
            "diffusion_models",
            "Wan I2V",
        ),
        # diffusers' names.
        (
            {
                "patch_embedding.weight": ("BF16", [1536, 16, 1, 2, 2]),
                "condition_embedder.time_proj.weight": ("BF16", [9216, 1536]),
            },
            "diffusion_models",
            "Wan 2.1 T2V 1.3B",
        ),
        (UMT5, "text_encoders", "umT5-XXL"),
        # T5's relative attention bias is in its first block alone.
        (
            {"encoder.block.0.layer.0.SelfAttention.q.weight": ("BF16", [4096, 4096])},
            "text_encoders",
            "T5-XXL",
        ),
        (WAN_VAE, "vae", "Wan 2.1"),
        (
            {**WAN_VAE, "decoder.conv1.weight": ("BF16", [1024, 48, 3, 3, 3])},
            "vae",
            "Wan 2.2",
        ),
        (
            {
                "decoder.conv_in.weight": ("BF16", [384, 16, 3, 3, 3]),
                "encoder.conv_in.weight": ("BF16", [96, 3, 3, 3, 3]),
            },
            "vae",
            "Wan 2.1",
        ),
    ],
)
def test_wans_files_are_told_from_their_headers(tensors, kind, family):
    got = describe(tensors)
    assert (got["kind"], got["family"]) == (kind, family)


def test_an_empty_video_latent_counts_its_frames_four_at_a_time(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, FILES, card=None)
    made = ops.empty_video_latent(830, 470, 30)
    assert made == {"tensor": None, "width": 832, "height": 464, "batch": 1, "frames": 29}
    assert ops.empty_video_latent(64, 64, 1)["frames"] == 1
    assert ops.empty_video_latent(64, 64, 32)["frames"] == 33
    with pytest.raises(Invalid, match="Frames is from 1"):
        ops.empty_video_latent(64, 64, 0)
    # Wan is shifted by 8, so its steps spend longer at high noise than Z-Image's 3.
    wan = schedulers.sigmas("Wan 2.1 T2V 1.3B", "simple", 4)
    z = schedulers.sigmas("Z-Image", "simple", 4)
    assert wan[0] == pytest.approx(1.0) and wan[2] > z[2] and wan[-1] == 0.0


GRAPH = [
    node("dm", "image.load_diffusion_model", values={"file": "wan.safetensors"}),
    node("te", "image.load_text_encoder", values={"file": "umt5.safetensors"}),
    node("vae", "image.load_vae", values={"file": "wan_vae.safetensors"}),
    node("pos", "image.encode_prompt", values={"text": "A fox in the snow"}),
    node("neg", "image.encode_prompt", values={"text": "blurry"}),
    node("empty", "image.empty_video_latent", values={"width": 320, "height": 192, "frames": 9}),
    node("noise", "image.random_noise", values={"seed": 5}),
    node("sched", "image.basic_scheduler", values={"steps": 3}),
    node("guide", "image.cfg_guider", values={"cfg": 6.0}),
    node("sample", "image.sample", values={"sampler": "euler"}),
    node("decode", "image.vae_decode"),
    node("video", "media.images_to_video", values={"frame_rate": 16.0}),
]
LINKS = [
    link("te", "text_encoder", "pos", "text_encoder"),
    link("te", "text_encoder", "neg", "text_encoder"),
    link("dm", "model", "sched", "model"),
    link("dm", "model", "guide", "model"),
    link("pos", "conditioning", "guide", "positive"),
    link("neg", "conditioning", "guide", "negative"),
    link("noise", "noise", "sample", "noise"),
    link("guide", "guider", "sample", "guider"),
    link("sched", "sigmas", "sample", "sigmas"),
    link("empty", "latent", "sample", "latent"),
    link("sample", "output", "decode", "latent"),
    link("vae", "vae", "decode", "vae"),
    link("decode", "images", "video", "images"),
    link("video", "media", "out", "video"),
    link("sample", "output", "out", "latent"),
]


def test_a_video_is_made_through_the_nodes(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, FILES, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    outputs = [sock("video", "media"), sock("latent", "latent")]
    plan = compile_workflow(
        workflow({"root": group([*GRAPH, OUT], LINKS, outputs=outputs)}), default_registry()
    )
    assert plan.ok, plan.issues
    events: list = []
    env = RunEnv(files=tmp_path / "files", settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops)

    async def go():
        out = await Executor(plan, events.append, None, env).run()
        said = await asked(ops)
        await ops.pytorch.stop()
        return out, said

    out, said = asyncio.run(go())
    # The latent is a video's, its frames kept; the worker was told them.
    assert out["latent"]["frames"] == 9 and out["latent"]["width"] == 320
    sample = next(body for path, body in said if path == "/sample")
    assert (sample["frames"], sample["cfg"], sample["negative"] is not None) == (9, 6.0, True)
    # Each frame decoded is a picture, in order, made Media a frame at 16 a second.
    video = out["video"]
    assert video["frame_rate"] == 16.0 and len(video["images"]) == 9
    assert all(p.startswith(str(tmp_path / "cache")) for p in video["images"])
    # VAE Decode's progress, a frame at a time.
    shown = [e for e in events if e.get("type") == "node_progress" and e.get("node") == "decode"]
    assert shown and shown[-1]["message"] == "9 of 9"


def test_pictures_link_into_images_to_video():
    assert types.can_convert("image", "json")
    assert types.convert(["image:0123456789abcdef"], "image", "json") == ["image:0123456789abcdef"]


def test_generate_video_ships_as_a_group_of_the_nodes(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, FILES, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    doc = Workflow.model_validate(
        json.loads((DEFAULTS / "workflows/default-generate-video.json").read_text())
    )
    plan = compile_workflow(doc, default_registry())
    assert plan.ok, plan.issues
    given = {
        "prompt": "A fox",
        "width": 64,
        "height": 64,
        "frames": 5,
        "seed": 3,
        "steps": 4,
        "text_model": "wan.safetensors",
        "text_vae": "wan_vae.safetensors",
        "image_model": "wan22.safetensors",
        "image_vae": "wan22_vae.safetensors",
        "text_encoder": "umt5.safetensors",
    }
    env = RunEnv(files=tmp_path / "files", settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops)

    async def go():
        out = await Executor(plan, lambda e: None, given, env).run()
        said = await asked(ops)
        await ops.pytorch.stop()
        return out, said

    out, said = asyncio.run(go())
    assert out["video"]["frame_rate"] == 16.0 and len(out["video"]["images"]) == 5
    assert len(out["frames"]) == 5 and all(images.image_id(f) for f in out["frames"])
    encoded = [body["text"] for path, body in said if path == "/encode"]
    assert encoded[0] == "A fox" or encoded[1] == "A fox"
    assert any("worst quality" in t for t in encoded)
    sample = next(body for path, body in said if path == "/sample")
    assert (sample["cfg"], sample["seed"], len(sample["sigmas"])) == (5.0, 3, 5)
    # From Text: Wan 2.1's files, no picture.
    loaded = {body["path"].rpartition("/")[2] for path, body in said if path == "/load"}
    assert {"wan.safetensors", "wan_vae.safetensors"} <= loaded
    assert not loaded & {"wan22.safetensors", "wan22_vae.safetensors"}
    assert sample["start"] is None and all(path != "/encode_image" for path, _ in said)


def consented(ops, path) -> None:
    """The person in `path`'s picture said to have agreed, as Go On would (#consent's ask)."""
    ops.likeness_given.add(references.content_id(Path(path).read_bytes()))


def _start(tmp_path, ops=None):
    (tmp_path / "files").mkdir(exist_ok=True)
    Image.new("RGB", (100, 40), (200, 90, 30)).save(tmp_path / "files/start.png")
    if ops is not None:
        consented(ops, tmp_path / "files/start.png")


def test_a_video_starts_from_a_picture(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, FILES, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    _start(tmp_path, ops)
    changed = {
        "dm": {"file": "wan22.safetensors"},
        "vae": {"file": "wan22_vae.safetensors"},
        "empty": {"start_image": "start.png"},
    }
    nodes = [{**n, "values": {**n.get("values", {}), **changed.get(n["id"], {})}} for n in GRAPH]
    plan = compile_workflow(
        workflow(
            {
                "root": group(
                    [*nodes, OUT],
                    [*LINKS, link("vae", "vae", "empty", "vae")],
                    outputs=[sock("video", "media"), sock("latent", "latent")],
                )
            }
        ),
        default_registry(),
    )
    assert plan.ok, plan.issues
    env = RunEnv(files=tmp_path / "files", settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops)

    async def go():
        out = await Executor(plan, lambda e: None, None, env).run()
        said = await asked(ops)
        await ops.pytorch.stop()
        return out, said

    out, said = asyncio.run(go())
    # The picture is encoded by the video's VAE at the video's size, as its first frame...
    encoded = next(body for path, body in said if path == "/encode_image")
    assert (encoded["width"], encoded["height"]) == (320, 192)
    assert encoded["vae"].endswith("wan22_vae.safetensors")
    # ...which Sample is given to keep, and the latent it makes is done with it.
    sample = next(body for path, body in said if path == "/sample")
    assert sample["start"] and sample["start"].endswith(".safetensors")
    assert "start" not in out["latent"] and out["latent"]["frames"] == 9


def test_a_start_image_needs_a_video_models_vae(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, FILES, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    _start(tmp_path)
    latent = ops.empty_video_latent(64, 64, 5)

    async def go():
        with pytest.raises(Invalid, match="needs a VAE"):
            await ops.start_video_latent(latent, None, "start.png")
        vae = await ops.image_part("vae", "ae.safetensors")
        with pytest.raises(Invalid, match="a video model's VAE"):
            await ops.start_video_latent(latent, vae, "start.png")
        await ops.pytorch.stop()

    asyncio.run(go())


@pytest.mark.parametrize("mode", ["image", "From Image"])
def test_generate_video_from_an_image(tmp_path, monkeypatch, mode):
    ops = parts(tmp_path, monkeypatch, FILES, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    _start(tmp_path, ops)
    doc = Workflow.model_validate(
        json.loads((DEFAULTS / "workflows/default-generate-video.json").read_text())
    )
    plan = compile_workflow(doc, default_registry())
    given = {
        "mode": mode,
        "image": "start.png",
        "prompt": "A fox",
        "width": 64,
        "height": 64,
        "frames": 5,
        "steps": 4,
        "text_model": "wan.safetensors",
        "text_vae": "wan_vae.safetensors",
        "image_model": "wan22.safetensors",
        "image_vae": "wan22_vae.safetensors",
        "text_encoder": "umt5.safetensors",
    }
    env = RunEnv(files=tmp_path / "files", settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops)

    async def go():
        out = await Executor(plan, lambda e: None, given, env).run()
        said = await asked(ops)
        await ops.pytorch.stop()
        return out, said

    out, said = asyncio.run(go())
    # From Image: Wan 2.2's files, the picture its first frame, 24 frames a second.
    assert out["video"]["frame_rate"] == 24.0 and len(out["video"]["images"]) == 5
    loaded = {body["path"].rpartition("/")[2] for path, body in said if path == "/load"}
    assert {"wan22.safetensors", "wan22_vae.safetensors"} <= loaded
    assert not loaded & {"wan.safetensors", "wan_vae.safetensors"}
    encoded = next(body for path, body in said if path == "/encode_image")
    assert (encoded["width"], encoded["height"]) == (64, 64)
    assert next(body for path, body in said if path == "/sample")["start"]
