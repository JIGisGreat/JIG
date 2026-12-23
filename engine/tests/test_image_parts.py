"""PyTorch's worker holding the image model parts loaded (docs/ai/models/image-runtime.md),
moved into system memory to make room on the GPU, or unloaded where the two are one pool. A small
Python server stands in for the worker's program, which needs PyTorch."""

from __future__ import annotations

import asyncio
import io
from typing import Any

import pytest
from helpers import make_ops
from image_worker import asked, parts
from test_demand import GB, gpu
from test_image_files import VAE, make_safetensors

from jig import hardware
from jig.operations import Unavailable
from jig.runtimes import pytorch


def held(ops: Any) -> int:
    """The GPU the parts on it hold."""
    w = ops.pytorch.worker
    return sum(p["size"] for p in w.parts.values() if p["device"] == "gpu") if w else 0


def test_a_part_loads_onto_the_gpu_and_the_last_unloaded_stops_the_worker(tmp_path, monkeypatch):
    ops = parts(
        tmp_path, monkeypatch, {"vae/ae.safetensors": 1000, "text_encoders/qwen.safetensors": 10}
    )
    gpu(monkeypatch, 8 * GB)

    async def go():
        assert await ops.load_model("jig:vae/ae.safetensors") == "jig:vae/ae.safetensors"
        w = ops.pytorch.worker
        [listed] = await ops.loaded_models("jig")
        assert listed["value"] == "jig:vae/ae.safetensors" and listed["device"] == "gpu"
        assert listed["vram"] == listed["size"] == 1000 and listed["context"] is None
        await ops.load_model("jig:text_encoders/qwen.safetensors")
        assert ops.pytorch.status(hardware.reading())["workers"] == 2
        await ops.unload_model("jig:vae/ae.safetensors")
        assert w.alive
        await ops.unload_model("jig:text_encoders/qwen.safetensors")
        assert not w.alive and await ops.loaded_models("jig") == []
        with pytest.raises(Unavailable, match="hasn't loaded"):
            await ops.unload_model("jig:vae/ae.safetensors")
        # A file that isn't there, or isn't in its kind's folder, isn't one.
        with pytest.raises(Unavailable, match="no image model"):
            await ops.load_model("jig:vae/missing.safetensors")
        with pytest.raises(Unavailable, match="no image model"):
            await ops.load_model("jig:vae/../text_encoders/qwen.safetensors")
        # One linked in from elsewhere is in its folder all the same.
        elsewhere = tmp_path / "elsewhere.safetensors"
        (tmp_path / "data/models/vae/ae.safetensors").rename(elsewhere)
        (tmp_path / "data/models/vae/ae.safetensors").symlink_to(elsewhere)
        assert await ops.load_model("jig:vae/ae.safetensors") == "jig:vae/ae.safetensors"
        await ops.pytorch.stop()

    asyncio.run(go())


def test_room_is_made_by_moving_a_part_into_system_memory(tmp_path, monkeypatch):
    ops = parts(
        tmp_path,
        monkeypatch,
        {"text_encoders/qwen.safetensors": 5 * GB, "vae/ae.safetensors": 4 * GB},
    )
    gpu(monkeypatch, 8 * GB, lambda: held(ops))

    async def go():
        await ops.load_model("jig:text_encoders/qwen.safetensors")
        await ops.load_model("jig:vae/ae.safetensors")
        devices = {m["name"]: m["device"] for m in await ops.loaded_models("jig")}
        assert devices == {"text_encoders/qwen.safetensors": "cpu", "vae/ae.safetensors": "gpu"}
        said = [e["message"] for e in ops.log.entries]
        moved = "Moved jig:text_encoders/qwen.safetensors into system memory to make room for "
        assert moved + "jig:vae/ae.safetensors" in said
        # In system memory it holds none of the GPU, so it's never moved again for room.
        assert await ops.demand.held("jig:other") == (4 * GB, 4 * GB)
        await ops.pytorch.stop()

    asyncio.run(go())


def one_pool(monkeypatch, ops: Any, total: int) -> None:
    """Apple's GPU, whose memory is the system's: every part loaded holds some of it, in system
    memory or on the GPU."""

    def read() -> list[dict[str, Any]]:
        w = ops.pytorch.worker
        used = sum(p["size"] for p in w.parts.values()) if w and w.alive else 0
        gpu = {"name": "Apple M4", "vendor": "apple", "unified": True}
        return [gpu | {"total": total, "used": used, "free": total - used}]

    monkeypatch.setattr(hardware, "gpus", read)
    monkeypatch.setattr(hardware, "memory", lambda: {"total": total, "available": total})


def test_in_one_pool_room_is_made_before_loading_by_unloading(tmp_path, monkeypatch):
    ops = parts(
        tmp_path,
        monkeypatch,
        {"text_encoders/qwen.safetensors": 5 * GB, "vae/ae.safetensors": 4 * GB},
    )
    one_pool(monkeypatch, ops, 8 * GB)

    async def go():
        await ops.load_model("jig:text_encoders/qwen.safetensors")
        await ops.load_model("jig:vae/ae.safetensors")
        # Moving the encoder into system memory would have freed nothing: it's unloaded, before
        # the VAE's loaded.
        devices = {m["name"]: m["device"] for m in await ops.loaded_models("jig")}
        assert devices == {"vae/ae.safetensors": "gpu"}
        said = [e["message"] for e in ops.log.entries]
        assert (
            "Unloaded jig:text_encoders/qwen.safetensors to make room for jig:vae/ae.safetensors"
            in said
        )
        loads = [body["name"] for path, body in await asked(ops) if path == "/load"]
        assert loads == ["vae/ae.safetensors"]  # the worker restarted with the VAE alone
        # One loaded already needs no room again for its weights.
        await ops.load_model("jig:vae/ae.safetensors")
        assert {m["name"] for m in await ops.loaded_models("jig")} == {"vae/ae.safetensors"}
        await ops.pytorch.stop()

    asyncio.run(go())


def test_in_one_pool_an_fp8_file_is_counted_at_twice_its_size(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {"vae/ae.safetensors": 4 * GB})
    name = "vae/ae.safetensors"

    async def shaped(_name: str) -> dict[str, Any]:
        return {"kind": "vae", "family": "Flux", "precision": "fp8"}

    monkeypatch.setattr(ops.pytorch, "shape", shaped)

    async def go():
        # Apart, the GPU loads it as stored; Apple's has no fp8, so it's made bf16.
        gpu(monkeypatch, 16 * GB)
        assert await ops.pytorch.held(name) == 4 * GB
        one_pool(monkeypatch, ops, 16 * GB)
        assert await ops.pytorch.held(name) == 8 * GB

    asyncio.run(go())


async def picture_latent(ops: Any, vae: dict[str, Any], side: int) -> Any:
    """A latent of `side` × `side` pixels to decode, from a small picture encoded."""
    from PIL import Image

    data = io.BytesIO()
    Image.new("RGB", (32, 32)).save(data, "PNG")
    latent = await ops.vae_encode(vae, ops.keep_image(data.getvalue()))
    return {**latent, "width": side, "height": side, "batch": 1}


def test_room_is_made_for_a_steps_working_memory_beside_its_part(tmp_path, monkeypatch):
    files = {"text_encoders/qwen.safetensors": 4 * GB, "vae/ae.safetensors": GB}
    ops = parts(tmp_path, monkeypatch, files)
    gpu(monkeypatch, 8 * GB, lambda: held(ops))

    async def go():
        await ops.load_model("jig:text_encoders/qwen.safetensors")
        vae = await ops.image_part("vae", "ae.safetensors")
        latent = await picture_latent(ops, vae, 1024)
        # Both fit, but the VAE on the GPU already still needs room to decode beside them.
        assert held(ops) == 5 * GB
        assert len(await ops.vae_decode(vae, latent)) == 2
        said = [e["message"] for e in ops.log.entries]
        moved = "Moved jig:text_encoders/qwen.safetensors into system memory to make room for "
        assert moved + "jig:vae/ae.safetensors" in said
        # What it said it took is asked for next time, for the picture's pixels.
        pixels = 1024 * 1024
        assert ops.pytorch.working.need("vae/ae.safetensors", "/decode", pixels) == int(
            2**30 * pytorch.MARGIN
        )
        await ops.pytorch.stop()

    asyncio.run(go())


def test_a_step_out_of_memory_is_tried_again_with_the_other_parts_moved_off(tmp_path, monkeypatch):
    files = {"text_encoders/qwen.safetensors": GB, "vae/tight.safetensors": GB}
    ops = parts(tmp_path, monkeypatch, files)
    gpu(monkeypatch, 64 * GB, lambda: held(ops))

    async def go():
        await ops.load_model("jig:text_encoders/qwen.safetensors")
        vae = await ops.image_part("vae", "tight.safetensors")
        assert len(await ops.vae_decode(vae, await picture_latent(ops, vae, 64))) == 2
        devices = {m["name"]: m["device"] for m in await ops.loaded_models("jig")}
        assert devices == {"text_encoders/qwen.safetensors": "cpu", "vae/tight.safetensors": "gpu"}
        await ops.pytorch.stop()

    asyncio.run(go())


def test_a_part_out_of_memory_moving_onto_the_gpu_is_moved_again_with_the_others_off(
    tmp_path, monkeypatch
):
    # What's free reads as room for both, but moving the second runs out of memory (a chat
    # model's context filled the GPU, or another program took some meanwhile).
    files = {"text_encoders/qwen.safetensors": GB, "vae/snug.safetensors": GB}
    ops = parts(tmp_path, monkeypatch, files)
    gpu(monkeypatch, 64 * GB, lambda: held(ops))

    async def go():
        await ops.load_model("jig:text_encoders/qwen.safetensors")
        await ops.load_model("jig:vae/snug.safetensors")
        devices = {m["name"]: m["device"] for m in await ops.loaded_models("jig")}
        assert devices == {"text_encoders/qwen.safetensors": "cpu", "vae/snug.safetensors": "gpu"}
        said = [e["message"] for e in ops.log.entries]
        assert (
            "Moved jig:text_encoders/qwen.safetensors into system memory to make room for "
            "jig:vae/snug.safetensors" in said
        )
        await ops.pytorch.stop()

    asyncio.run(go())


def test_without_a_gpu_parts_stay_in_system_memory(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {"vae/ae.safetensors": 1000}, card=None)
    monkeypatch.setattr(hardware, "gpus", lambda: [])

    async def go():
        await ops.load_model("jig:vae/ae.safetensors")
        [listed] = await ops.loaded_models("jig")
        assert listed["device"] == "cpu" and listed["vram"] == 0
        await ops.pytorch.stop()

    asyncio.run(go())


def test_a_part_that_doesnt_fit_says_so_and_stays_in_system_memory(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {"diffusion_models/huge.safetensors": 1000})
    gpu(monkeypatch, 8 * GB)

    async def go():
        with pytest.raises(Unavailable, match="ran out of memory"):
            await ops.load_model("jig:diffusion_models/huge.safetensors")
        [listed] = await ops.loaded_models("jig")
        assert listed["device"] == "cpu"
        await ops.pytorch.stop()

    asyncio.run(go())


def test_a_part_system_memory_has_no_room_for_isnt_loaded(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {"vae/ae.safetensors": 3 * GB}, card=None)
    monkeypatch.setattr(hardware, "memory", lambda: {"total": 4 * GB, "available": 2 * GB})

    async def go():
        with pytest.raises(Unavailable, match=r"it takes 3\.2 GB, and 2\.1 GB is available"):
            await ops.load_model("jig:vae/ae.safetensors")
        assert await ops.loaded_models("jig") == []
        await ops.pytorch.stop()

    asyncio.run(go())


def test_a_part_left_unused_is_unloaded_after_keep_models_loaded(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {"vae/ae.safetensors": 1000})
    monkeypatch.setattr(ops.demand, "keep", lambda: 0.2)
    gpu(monkeypatch, 8 * GB)

    async def go():
        await ops.load_model("jig:vae/ae.safetensors")
        w = ops.pytorch.worker
        [listed] = await ops.loaded_models("jig")
        assert listed["until"]
        for _ in range(50):
            if not w.alive:
                break
            await asyncio.sleep(0.05)
        assert not w.alive and ops.pytorch.worker is None

    asyncio.run(go())


def test_without_pytorch_a_part_cant_load(tmp_path):
    ops = make_ops(tmp_path)
    (tmp_path / "data/models/vae/ae.safetensors").write_bytes(make_safetensors(VAE))
    with pytest.raises(Unavailable, match="PyTorch isn't installed"):
        asyncio.run(ops.load_model("jig:vae/ae.safetensors"))
