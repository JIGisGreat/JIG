"""Generating images (docs/ai/models/generating-images.md): the loaders' descriptions, LoRAs, and
a picture made through the nodes, each step's part readied and the worker asked; conditionings
and latents as `tensor:<id>` references, swept as images are. A stand-in answers for PyTorch's
worker (`image_worker.py`); the real one is tried by hand."""

from __future__ import annotations

import asyncio
import json
import os
import time

import pytest
from helpers import OUT, group, link, make_ops, node, sock, workflow
from image_worker import asked, parts
from test_demand import GB, gpu
from test_files import SETTINGS
from test_image_files import FLUX1, FLUX2, SD15, SD_LORA, SDXL, make_safetensors
from test_images import no_states

from jig import images, references, tensors
from jig.compiler import compile_workflow
from jig.document import Workflow
from jig.executor import Executor, RunEnv
from jig.operations import Invalid, NotFound, Unavailable
from jig.registry import default_registry
from jig.sharing import DEFAULTS_DIR as DEFAULTS

FILES = {
    "diffusion_models/z.safetensors": 1000,
    "text_encoders/qwen.safetensors": 1000,
    "vae/ae.safetensors": 1000,
}


def test_a_loader_describes_its_file_and_refuses_what_jig_doesnt_run(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {**FILES, "diffusion_models/big.safetensors": 12 * GB})
    (tmp_path / "data/models/diffusion_models/flux.safetensors").write_bytes(
        make_safetensors(FLUX1)
    )
    (tmp_path / "data/models/diffusion_models/klein.safetensors").write_bytes(
        make_safetensors(FLUX2)
    )
    (tmp_path / "data/models/diffusion_models/klein-4b.safetensors").write_bytes(
        make_safetensors({**FLUX2, "txt_in.weight": ("BF16", [3072, 7680])})
    )
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])

    async def go():
        got = await ops.image_part("diffusion_models", "z.safetensors")
        assert got == {
            "file": "diffusion_models/z.safetensors",
            "family": "Z-Image",
            "weight": "stored",
        }
        vae = await ops.image_part("vae", "vae/ae.safetensors", "fp8")
        assert vae["family"] == "Flux.1" and vae["weight"] == "stored"
        with pytest.raises(Invalid, match="doesn't run Flux.1 diffusion models yet"):
            await ops.image_part("diffusion_models", "flux.safetensors")
        klein = await ops.image_part("diffusion_models", "klein.safetensors")
        assert klein["family"] == "Flux.2 Klein 9B"
        with pytest.raises(Invalid, match="doesn't run Flux.2 Klein 4B diffusion models yet"):
            await ops.image_part("diffusion_models", "klein-4b.safetensors")
        with pytest.raises(NotFound, match="no image model"):
            await ops.image_part("vae", "missing.safetensors")
        with pytest.raises(Invalid, match="Choose a text encoder"):
            await ops.image_part("text_encoders", " ")
        # Auto loads a bf16 file as fp8 when it fits on the GPU only that way.
        gpu(monkeypatch, 8 * GB)
        big = await ops.image_part("diffusion_models", "big.safetensors")
        assert big["weight"] == "fp8"
        assert (await ops.image_part("diffusion_models", "z.safetensors"))["weight"] == "stored"

    asyncio.run(go())


def test_load_lora_adds_a_lora_to_the_model_for_sample(tmp_path, monkeypatch):
    files = {**FILES, "loras/style.safetensors": 1000, "loras/other.safetensors": 1000}
    ops = parts(tmp_path, monkeypatch, files, card=None)
    (tmp_path / "data/models/loras/sd.safetensors").write_bytes(make_safetensors(SD_LORA))
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])

    async def go():
        model = await ops.image_part("diffusion_models", "z.safetensors")
        one = await ops.image_lora(model, "style.safetensors", 0.8)
        two = await ops.image_lora(one, "loras/other.safetensors", -1)
        assert two["loras"] == [
            {"file": "loras/style.safetensors", "strength": 0.8},
            {"file": "loras/other.safetensors", "strength": -1.0},
        ]
        # The model it was given is unchanged, and a strength of 0 leaves the LoRA out.
        assert "loras" not in model
        assert await ops.image_lora(model, "style.safetensors", 0) == model
        # One for another family is refused.
        with pytest.raises(Invalid, match="a LoRA for Stable Diffusion 1.5: .* is Z-Image"):
            await ops.image_lora(model, "sd.safetensors", 1)
        with pytest.raises(NotFound, match="no image model loras/gone"):
            await ops.image_lora(model, "gone.safetensors", 1)
        with pytest.raises(Invalid, match="isn't a diffusion model"):
            await ops.image_lora({"file": "vae/ae.safetensors"}, "style.safetensors", 1)
        # Sample gives the worker each LoRA's file and strength; the LoRA isn't a part loaded.
        cond = await ops.encode_prompt(
            await ops.image_part("text_encoders", "qwen.safetensors"), "x"
        )
        empty = ops.empty_latent(64, 64, 1)
        with_lora = await ops.sample({"seed": 1}, ops.guider(two, cond), "euler", [1, 0], empty)
        without = await ops.sample({"seed": 1}, ops.guider(model, cond), "euler", [1, 0], empty)
        assert with_lora["latent"] != without["latent"]
        said = await asked(ops)
        await ops.pytorch.stop()
        return said

    said = asyncio.run(go())
    samples = [body for path, body in said if path == "/sample"]
    folder = tmp_path / "data/models/loras"
    assert samples[0]["loras"] == [
        {"path": str(folder / "style.safetensors"), "strength": 0.8},
        {"path": str(folder / "other.safetensors"), "strength": -1.0},
    ]
    assert samples[1]["loras"] == []
    assert {body["name"] for path, body in said if path == "/load"} == {
        "text_encoders/qwen.safetensors",
        "diffusion_models/z.safetensors",
    }


def test_load_checkpoint_gives_its_three_parts_each_loaded_alone(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {}, card=None)
    folder = tmp_path / "data/models/checkpoints"
    (folder / "sd.safetensors").write_bytes(make_safetensors(SD15))
    (folder / "xl.safetensors").write_bytes(make_safetensors(SDXL))
    sd2 = {**SD15, SD2_KEY: ("F16", [320, 1024])}
    (folder / "sd2.safetensors").write_bytes(make_safetensors(sd2))
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])

    async def go():
        got = await ops.image_checkpoint("sd.safetensors")
        assert got == {
            "model": {
                "file": "checkpoints/sd.safetensors#model",
                "family": "Stable Diffusion 1.5",
                "weight": "stored",
            },
            "text_encoder": {
                "file": "checkpoints/sd.safetensors#text_encoder",
                "family": "CLIP-L",
                "weight": "stored",
            },
            "vae": {
                "file": "checkpoints/sd.safetensors#vae",
                "family": "Stable Diffusion",
                "weight": "stored",
            },
        }
        xl = await ops.image_checkpoint("checkpoints/xl.safetensors")
        assert xl["text_encoder"]["family"] == "CLIP-L and CLIP-G"
        with pytest.raises(Invalid, match="doesn't run Stable Diffusion 2 checkpoints yet: it"):
            await ops.image_checkpoint("sd2.safetensors")
        with pytest.raises(NotFound, match="no image model checkpoints/gone"):
            await ops.image_checkpoint("gone.safetensors")
        # Each part is taken where its kind is, and nowhere else.
        with pytest.raises(Invalid, match="#vae isn't a diffusion model"):
            ops.guider(got["vae"], "tensor:0")
        # Room is made for a part's own bytes: the VAE's, 512 × 4 × 3 × 3 at two bytes.
        assert await ops.pytorch.size(got["vae"]["file"]) == 512 * 4 * 9 * 2
        cond = await ops.encode_prompt(got["text_encoder"], "A fox")
        done = await ops.sample(
            {"seed": 1},
            ops.guider(got["model"], cond),
            "euler",
            [1, 0],
            ops.empty_latent(64, 64, 1),
        )
        await ops.vae_decode(got["vae"], done["latent"])
        said = await asked(ops)
        # Deleting the file unloads its parts.
        await ops.pytorch.delete_file("checkpoints/sd.safetensors")
        left = ops.pytorch.worker.parts if ops.pytorch.worker else {}
        return said, left

    said, left = asyncio.run(go())
    loads = {body["name"]: body["prefixes"] for path, body in said if path == "/load"}
    assert loads == {
        "checkpoints/sd.safetensors#text_encoder": ["cond_stage_model.", "conditioner.embedders."],
        "checkpoints/sd.safetensors#model": ["model.diffusion_model."],
        "checkpoints/sd.safetensors#vae": ["first_stage_model."],
    }
    assert left == {}


SD2_KEY = "model.diffusion_model.input_blocks.1.1.transformer_blocks.0.attn2.to_k.weight"

GRAPH = [
    node("dm", "image.load_diffusion_model", values={"file": "z.safetensors"}),
    node("te", "image.load_text_encoder", values={"file": "qwen.safetensors"}),
    node("vae", "image.load_vae", values={"file": "ae.safetensors"}),
    node("prompt", "image.encode_prompt", values={"text": "A fox"}),
    node("empty", "image.empty_latent", values={"width": 1000, "height": 512, "batch_size": 2}),
    node("noise", "image.random_noise", values={"seed": 7}),
    node("sched", "image.basic_scheduler", values={"steps": 4}),
    node("guide", "image.basic_guider"),
    node("sample", "image.sample", values={"sampler": "res_multistep"}),
    node("decode", "image.vae_decode"),
]
LINKS = [
    link("te", "text_encoder", "prompt", "text_encoder"),
    link("dm", "model", "sched", "model"),
    link("dm", "model", "guide", "model"),
    link("prompt", "conditioning", "guide", "conditioning"),
    link("noise", "noise", "sample", "noise"),
    link("guide", "guider", "sample", "guider"),
    link("sched", "sigmas", "sample", "sigmas"),
    link("empty", "latent", "sample", "latent"),
    link("sample", "output", "decode", "latent"),
    link("vae", "vae", "decode", "vae"),
    link("decode", "image", "out", "image"),
    link("decode", "images", "out", "images"),
    link("sample", "output", "out", "latent"),
]
OUTPUTS = [sock("image", "image"), sock("images", "image"), sock("latent", "latent")]


async def run(ops, tmp_path, nodes=GRAPH, links=LINKS, outputs=OUTPUTS):
    plan = compile_workflow(
        workflow({"root": group([*nodes, OUT], links, outputs=outputs)}), default_registry()
    )
    assert plan.ok, plan.issues
    events: list = []
    env = RunEnv(files=tmp_path / "files", settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops)
    out = await Executor(plan, events.append, None, env).run()
    return out, events


def test_a_picture_is_made_through_the_nodes(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, FILES)
    gpu(monkeypatch, 8 * GB)

    async def go():
        out, events = await run(ops, tmp_path)
        said = await asked(ops)
        await ops.pytorch.stop()
        return out, events, said

    out, events, said = asyncio.run(go())
    # Two pictures, the batch's, kept as images; the first as Image.
    assert len(out["images"]) == 2 and out["image"] == out["images"][0]
    assert all(images.image_id(i) for i in out["images"])
    assert ops.image_file(out["image"]).is_file()
    # The latent is a reference to a file in the cache, its size rounded to a multiple of 16.
    latent = out["latent"]
    assert (latent["width"], latent["height"], latent["batch"]) == (1008, 512, 2)
    assert ops.tensors.path(latent["tensor"], "latent").is_file()
    # Each step had its part loaded and on the GPU, and was given what it needs as files.
    steps = {path: body for path, body in said if path in ("/encode", "/sample", "/decode")}
    assert steps["/encode"]["text"] == "A fox"
    sample = steps["/sample"]
    assert sample["model"] == "diffusion_models/z.safetensors" and sample["seed"] == 7
    assert sample["sampler"] == "res_multistep" and sample["latent"] is None
    assert sample["sigmas"] == pytest.approx([1.0, 0.9, 0.75, 0.5, 0.0])
    assert sample["positive"].endswith(".safetensors") and os.path.isfile(sample["positive"])
    assert steps["/decode"]["latent"] == str(ops.tensors.path(latent["tensor"], "latent"))
    loads = [body["name"] for path, body in said if path == "/load"]
    assert sorted(loads) == sorted(FILES)
    # Sample's progress, a step at a time, and VAE Decode's a picture at a time.
    shown = [e for e in events if e.get("type") == "node_progress" and e["node"] == "sample"]
    assert shown and shown[-1]["message"] == "Step 4 of 4" and shown[-1]["fraction"] == 1.0
    shown = [e for e in events if e.get("type") == "node_progress" and e["node"] == "decode"]
    assert [e["message"] for e in shown] == ["1 of 2", "2 of 2"]
    # Its leftovers go: the decoded files were kept as images and removed.
    assert not list((tmp_path / "cache/tmp").glob("decoded-*"))


def test_a_steps_failure_and_a_reference_thats_gone_are_said(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, FILES, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])

    async def go():
        model = await ops.image_part("diffusion_models", "z.safetensors")
        vae = await ops.image_part("vae", "ae.safetensors")
        guider = ops.guider(model, "tensor:" + "0" * 16)
        empty = ops.empty_latent(64, 64, 1)
        with pytest.raises(NotFound, match="conditioning tensor:0+ is gone"):
            await ops.sample({"seed": 1}, guider, "euler", [1.0, 0.0], empty)
        cond = await ops.encode_prompt(
            await ops.image_part("text_encoders", "qwen.safetensors"), "x"
        )
        with pytest.raises(Unavailable, match="It went wrong"):
            await ops.sample({"seed": 1}, ops.guider(model, cond), "heun", [1.0, 0.0], empty)
        with pytest.raises(Invalid, match="There's no sampler"):
            await ops.sample({"seed": 1}, ops.guider(model, cond), "nope", [1.0, 0.0], empty)
        with pytest.raises(Invalid, match="latent is empty"):
            await ops.vae_decode(vae, empty)
        with pytest.raises(Invalid, match="isn't a VAE"):
            await ops.vae_decode(model, empty)
        await ops.pytorch.stop()

    asyncio.run(go())


def test_a_picture_to_start_from_is_encoded(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, FILES, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    from PIL import Image

    (tmp_path / "files").mkdir()
    Image.new("RGB", (100, 40)).save(tmp_path / "files/start.png")

    async def go():
        vae = await ops.image_part("vae", "ae.safetensors")
        got = await ops.vae_encode(vae, "start.png")
        await ops.pytorch.stop()
        return got

    got = asyncio.run(go())
    assert (got["width"], got["height"], got["batch"]) == (96, 32, 1)
    assert tensors.tensor_id(got["tensor"])
    (tmp_path / "files/notes.png").write_text("not a picture")

    async def not_a_picture():
        vae = await ops.image_part("vae", "ae.safetensors")
        with pytest.raises(Invalid, match="isn't a picture JIG reads"):
            await ops.vae_encode(vae, "notes.png")

    asyncio.run(not_a_picture())


def test_random_noise_and_empty_latent(tmp_path):
    ops = make_ops(tmp_path)
    assert ops.random_noise(5) == {"seed": 5}
    assert ops.random_noise(0)["seed"] > 0
    assert ops.empty_latent(1, 1030, 1) == {"tensor": None, "width": 16, "height": 1024, "batch": 1}
    with pytest.raises(Invalid, match="Batch Size"):
        ops.empty_latent(64, 64, 0)


def test_tensors_nothing_uses_are_swept(tmp_path, monkeypatch):
    ops = make_ops(tmp_path)
    no_states(ops, monkeypatch)
    folder = ops.tensors.folder
    folder.mkdir(parents=True)
    old = time.time() - 2 * 60 * 60
    for name in ("0123456789abcdef", "fedcba9876543210"):
        (folder / f"{name}.safetensors").write_bytes(b"x")
        os.utime(folder / f"{name}.safetensors", (old, old))
    # The result cache notes them as it notes images, so what it holds is kept.
    assert references.refs_in('{"tensor": "tensor:0123456789abcdef"}') == {
        "tensor:0123456789abcdef"
    }
    assert ops.tensors.sweep({"0123456789abcdef"}) == 1
    assert [p.stem for p in folder.iterdir()] == ["0123456789abcdef"]
    os.utime(folder / "0123456789abcdef.safetensors", (old, old))
    assert asyncio.run(ops.sweep_tensors()) == 1


def test_generate_image_ships_as_a_group_of_the_nodes(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, FILES, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    doc = Workflow.model_validate(
        json.loads((DEFAULTS / "workflows/default-generate-image.json").read_text())
    )
    plan = compile_workflow(doc, default_registry())
    assert plan.ok, plan.issues
    given = {
        "prompt": "A fox",
        "width": 64,
        "height": 64,
        "seed": 3,
        "diffusion_model": "z.safetensors",
        "text_encoder": "qwen.safetensors",
        "vae": "ae.safetensors",
    }
    env = RunEnv(files=tmp_path / "files", settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops)

    async def go():
        out = await Executor(plan, lambda e: None, given, env).run()
        said = await asked(ops)
        await ops.pytorch.stop()
        return out, said

    out, said = asyncio.run(go())
    assert images.image_id(out["image"])
    sample = next(body for path, body in said if path == "/sample")
    assert (sample["sampler"], sample["seed"], len(sample["sigmas"])) == ("res_multistep", 3, 9)
