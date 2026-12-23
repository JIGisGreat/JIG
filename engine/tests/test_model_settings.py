"""Model settings (docs/ai/models/model-settings.md): which apply to a model, checked and kept
on the model, the flags its worker starts with, and a loaded one restarting for a change. The
workers are `test_workers.py`'s stand-in llama-server."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from helpers import make_ops
from test_model_sources import QWEN, make_gguf
from test_operations import client, one
from test_workers import installed

from jig import hardware
from jig.operations import Invalid
from jig.runtimes import settings

ONE_GPU = [{"name": "RTX 4090", "vendor": "nvidia", "total": 24 << 30}]


def models(tmp_path: Path) -> None:
    """A dense chat model, one with experts, an embedding model and an adapter."""
    installed(tmp_path, "qwen3-8b", "qwen3-0.6b")
    folder = tmp_path / "data/models/llm"
    (folder / "qwen3-8b.gguf").write_bytes(make_gguf(QWEN))
    moe = {"general.architecture": "qwen3moe", "qwen3moe.expert_count": 128}
    (folder / "qwen3-30b-a3b.gguf").write_bytes(make_gguf(moe))
    embed = {"general.architecture": "nomic-bert", "nomic-bert.pooling_type": 1}
    (folder / "nomic-embed.gguf").write_bytes(make_gguf(embed))
    (folder / "style-lora.gguf").write_bytes(
        make_gguf({"general.type": "adapter", "general.architecture": "qwen3"})
    )
    llama = {"general.type": "adapter", "general.architecture": "llama"}
    (folder / "llama-lora.gguf").write_bytes(make_gguf(llama))


def ids(got: dict) -> set[str]:
    return {s["id"] for s in got["settings"]}


def test_only_the_settings_that_apply_are_offered(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "gpus", lambda: ONE_GPU)
    models(tmp_path)
    ops = make_ops(tmp_path)

    async def go():
        dense = await ops.model_settings("jig:qwen3-8b")
        assert "gpu_layers" in ids(dense) and "cache_type_k" in ids(dense)
        # No experts, one GPU, no draft model.
        assert not ids(dense) & {"cpu_experts", "split_mode", "main_gpu", "draft_max"}
        assert all(s["value"] is None for s in dense["settings"])
        assert "cpu_experts" in ids(await ops.model_settings("qwen3-30b-a3b"))
        # An embedding model has none: JIG runs it as embeddings need.
        assert (await ops.model_settings("nomic-embed"))["settings"] == []
        monkeypatch.setattr(hardware, "gpus", lambda: ONE_GPU * 2)
        await ops.set_model_settings("qwen3-8b", {"draft_model": "jig:qwen3-0.6b"})
        both = ids(await ops.model_settings("qwen3-8b"))
        assert {"split_mode", "tensor_split", "draft_max", "draft_gpu_layers"} <= both

    asyncio.run(go())


def test_settings_are_checked_and_only_those_changed_are_kept(tmp_path):
    models(tmp_path)
    ops = make_ops(tmp_path)
    file = tmp_path / "data/models/llm/settings.json"

    async def go():
        got = await ops.set_model_settings(
            "qwen3-8b",
            {
                "gpu_layers": 20,
                "cache_type": "q8_0",
                "flash_attention": "auto",  # its default: not kept
                "adapters": [{"model": "style-lora", "scale": 0.5}],
            },
        )
        assert got["settings"] == {
            "gpu_layers": 20,
            "cache_type": "q8_0",
            "adapters": [{"model": "style-lora", "scale": 0.5}],
        }
        assert json.loads(file.read_text()) == {"qwen3-8b": got["settings"]}
        # Null puts one back to its default.
        got = await ops.set_model_settings("qwen3-8b", {"gpu_layers": None, "adapters": None})
        assert got["settings"] == {"cache_type": "q8_0"}
        values = {s["id"]: s["value"] for s in (await ops.model_settings("qwen3-8b"))["settings"]}
        assert values["cache_type"] == "q8_0" and values["gpu_layers"] is None

        for wrong, why in [
            ({"cache_type": "q3"}, "one of f16, q8_0, q4_0"),
            ({"gpu_layers": "most"}, "auto, all or a whole number"),
            ({"gpu_layers": -1}, "at least 0"),
            ({"threads": 0}, "at least 1"),
            ({"context_on_cpu": "yes"}, "true or false"),
            ({"ctx_size": 4096}, "no setting 'ctx_size'"),
            ({"draft_model": "nope"}, "none named 'nope'"),
            ({"draft_model": "nomic-embed"}, "a chat model"),
            ({"draft_model": "qwen3-8b"}, "its own draft model"),
            ({"adapters": [{"model": "qwen3-0.6b", "scale": 1}]}, "an adapter"),
            # What llama.cpp would refuse to start with.
            ({"adapters": [{"model": "llama-lora", "scale": 1}]}, "for llama models"),
            ({"flash_attention": "off"}, "q8_0 cache needs Flash Attention"),
            ({"flash_attention": "off", "cache_type_v": "q4_0"}, "q4_0 cache needs"),
        ]:
            with pytest.raises(Invalid, match=why):
                await ops.set_model_settings("qwen3-8b", wrong)
        with pytest.raises(Invalid, match="isn't a chat model"):
            await ops.set_model_settings("nomic-embed", {"threads": 4})
        # Nothing wrong was kept.
        assert json.loads(file.read_text()) == {"qwen3-8b": {"cache_type": "q8_0"}}
        # Deleting a model deletes its settings.
        await ops.delete_model("qwen3-8b")
        assert not file.exists()

    asyncio.run(go())


def test_the_settings_are_the_workers_flags():
    paths = {"draft": Path("/m/draft.gguf"), "lora": Path("/m/lora.gguf")}
    flags = settings.args(
        {
            "gpu_layers": "all",
            "cpu_experts": "all",
            "cache_type": "q8_0",
            "cache_type_v": "q4_0",
            "context_on_cpu": True,
            "draft_model": "draft",
            "draft_max": 8,
            "adapters": [{"model": "lora", "scale": 0.5}],
        },
        paths.__getitem__,
    )
    assert " ".join(flags) == (
        "--n-gpu-layers all --cpu-moe --cache-type-k q8_0 --cache-type-v q4_0 --no-kv-offload "
        "--model-draft /m/draft.gguf --spec-draft-n-max 8 --lora-scaled /m/lora.gguf:0.5"
    )
    assert settings.args({"cpu_experts": 12}, paths.__getitem__) == ["--n-cpu-moe", "12"]
    assert settings.args({}, paths.__getitem__) == []


def test_a_loaded_model_restarts_with_its_new_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "gpu_processes", lambda: {})
    installed(tmp_path, "qwen3-8b")
    ops = make_ops(tmp_path)
    hi = [{"role": "user", "content": "Hi"}]

    async def started_with() -> list[str]:
        chosen = await ops.model("jig:qwen3-8b")
        reply = await chosen.provider.chat("qwen3-8b", hi)
        return json.loads(reply["content"])["args"]

    async def go():
        await ops.load_model("jig:qwen3-8b")
        [before] = ops.runtime.workers.alive()
        await ops.set_model_settings("qwen3-8b", {"cache_type": "q8_0", "threads": 4})
        await asyncio.gather(*ops.background)
        [after] = ops.runtime.workers.alive()
        assert after is not before and before.process.returncode is not None
        args = await started_with()
        assert args[args.index("--cache-type-k") + 1] == "q8_0"
        assert args[args.index("--threads") + 1] == "4"
        assert "Restarting jig:qwen3-8b for its new settings" in [
            e["message"] for e in ops.log.entries
        ]
        # Not loaded, it loads with them on the next call.
        await ops.unload_model("jig:qwen3-8b")
        await ops.set_model_settings("qwen3-8b", {"threads": None})
        await asyncio.gather(*ops.background)
        assert ops.runtime.workers.alive() == []
        assert "--threads" not in await started_with()
        await ops.runtime.workers.stop_all()

    asyncio.run(go())


def test_what_flash_attention_came_to_is_kept_from_the_last_load(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "gpu_processes", lambda: {})
    installed(tmp_path, "qwen3-8b", "no-fa")
    ops = make_ops(tmp_path)

    async def found(name: str):
        got = (await ops.model_settings(name))["settings"]
        return next(s for s in got if s["id"] == "flash_attention").get("found")

    async def go():
        # Not known until the model loads, and kept once it's unloaded.
        assert await found("qwen3-8b") is None
        await ops.load_model("jig:qwen3-8b")
        await ops.load_model("jig:no-fa")
        await ops.runtime.workers.stop_all()
        assert await found("qwen3-8b") == {"on": True, "device": None}
        assert await found("no-fa") == {"on": False, "device": "CUDA0"}

    asyncio.run(go())


def test_the_endpoints_and_nodes_read_and_change_settings(tmp_path):
    installed(tmp_path, "qwen3-8b")
    with client(tmp_path) as c:
        url = "/api/store/models/qwen3-8b/settings"
        assert c.get(url).json()["settings"][0]["id"] == "gpu_layers"
        changed = c.patch(url, json={"cache_type": "q4_0"}).json()
        assert changed["settings"] == {"cache_type": "q4_0"}
        assert c.patch(url, json={"cache_type": "q2"}).status_code == 400
        assert c.get("/api/store/models/nope/settings").status_code == 404

        got = one(c, "ai.model_settings", {"model": "jig:qwen3-8b"}, "settings", "json")
        every = got["outputs"]["r"]
        assert every["cache_type"] == "q4_0" and every["gpu_layers"] == "auto"
        set_ = one(
            c,
            "ai.set_model_settings",
            {"model": "jig:qwen3-8b", "settings": {"cache_type": None, "batch_size": 1024}},
            "changed",
            "json",
        )
        assert set_["outputs"]["r"] == {"batch_size": 1024}
        refused = one(
            c, "ai.set_model_settings", {"model": "ollama:qwen3", "settings": {}}, "changed"
        )
        assert "isn't one of JIG's models" in json.dumps(refused)
