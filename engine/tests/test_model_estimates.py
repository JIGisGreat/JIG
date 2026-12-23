"""Estimates from a JIG model's settings (docs/ai/models/model-settings.md): its weights shared
out by its tensors, read from the header, and its KV cache at its type, on the GPU or the CPU as
its settings put them."""

from __future__ import annotations

import asyncio

from test_model_sources import QWEN, chunked, make_gguf
from test_operations import client
from test_workers import installed

from jig import hardware
from jig.providers import memory
from jig.runtimes import gguf

GB = 1 << 30
F32, F16, Q4_0, Q8_0 = 0, 1, 2, 8

# Four layers of two KV heads, keys and values of 8: 64 bytes a token a layer at f16.
SMALL = {
    "general.architecture": "test",
    "test.block_count": 4,
    "test.context_length": 1000,
    "test.attention.head_count": 4,
    "test.attention.head_count_kv": 2,
    "test.attention.key_length": 8,
    "test.attention.value_length": 8,
}


def weights(tied: bool = False) -> dict:
    """Embeddings of 40 bytes, an output of 20, and four layers of 100 with experts of 50."""
    out = {"input": 40, "output": 20, "layers": [100] * 4, "experts": [50] * 4, "tied": tied}
    return {**SMALL, "gguf.weights": out}


def test_a_headers_tensors_are_its_weights_by_layer():
    tensors = (
        ("token_embd.weight", (64, 100), F16),
        ("blk.0.attn_q.weight", (64, 64), Q8_0),
        ("blk.1.ffn_up_exps.weight", (64, 32, 4), Q4_0),
        ("blk.1.ffn_gate_inp_shexp.weight", (64,), F32),
        ("output_norm.weight", (64,), F32),
    )
    meta = asyncio.run(gguf.read_stream(chunked(make_gguf(QWEN, tensors=tensors), 7)))
    assert meta["gguf.weights"] == {
        "input": 64 * 100 * 2,
        "output": 64 * 4,
        "layers": [64 * 64 // 32 * 34, 64 * 4],
        "experts": [0, 64 * 32 * 4 // 32 * 18],
        # No output.weight: the output is the embeddings.
        "tied": True,
    }
    unknown = asyncio.run(gguf.read_stream(chunked(make_gguf(QWEN, tensors=[("x", (4,), 99)]), 7)))
    assert unknown["gguf.weights"] is None
    parts = [meta["gguf.weights"], {**meta["gguf.weights"], "tied": False, "layers": [1, 1, 1]}]
    merged = gguf.merge_weights(parts)
    assert merged and merged["layers"] == [64 * 64 // 32 * 34 + 1, 64 * 4 + 1, 1]
    assert not merged["tied"] and gguf.merge_weights([None, merged]) is None


def test_its_settings_split_a_models_memory_between_the_gpu_and_the_cpu():
    meta = weights()
    every = memory.split(meta, 660, {})
    # The embeddings stay on the CPU; the rest, and every layer's cache, go on the GPU.
    assert (every.gpu, every.cpu, every.kv, every.cpu_kv) == (620, 40, (256, 0), (0, 0))
    assert every.kv_type == "f16" and every.whole_kv == (256, 0)
    # Two layers on the GPU: the output and the last layer, with its cache.
    two = memory.split(meta, 660, {"gpu_layers": 2})
    assert (two.gpu, two.cpu, two.kv, two.cpu_kv) == (170, 490, (64, 0), (192, 0))
    none = memory.split(meta, 660, {"gpu_layers": 0})
    assert (none.gpu, none.kv, none.cpu_kv) == (0, (0, 0), (256, 0))
    assert memory.split(meta, 660, {"cpu_experts": 2}).gpu == 520
    assert memory.split(meta, 660, {"cpu_experts": "all"}).gpu == 420
    # Scaled to the file's size, as another quantization's would be.
    assert memory.split(meta, 1320, {}).gpu == 1240
    # A tied output copies the embeddings to the GPU, and they stay on the CPU too.
    tied = memory.split(weights(tied=True), 660, {})
    assert (tied.gpu, tied.cpu) == (660, 40)


def test_the_kv_cache_is_counted_at_its_type_where_its_kept():
    meta = weights()
    q8 = memory.split(meta, 660, {"cache_type": "q8_0"})
    assert q8.kv == (round(256 * 34 / 64), 0) and q8.kv_type == "q8_0"
    apart = memory.split(meta, 660, {"cache_type": "q8_0", "cache_type_v": "q4_0"})
    assert apart.kv == (round(4 * 2 * 8 * (34 + 18) / 32), 0) and apart.kv_type == "q8_0/q4_0"
    on_cpu = memory.split(meta, 660, {"context_on_cpu": True})
    assert on_cpu.kv == (0, 0) and on_cpu.cpu_kv == (256, 0)
    # With its cache on the CPU, the GPU limits no context: the whole of it, once the weights fit.
    gpus = [{"total": GB, "used": 0}]
    fits = memory.fit(on_cpu, 1000, gpus)
    assert fits and fits["whole"] and fits["context"] == 1000
    # A sliding window holds the micro-batch past it, as Micro-Batch Size sets.
    window = {"test.attention.sliding_window": 100}
    sliding = {**meta, **window, "test.attention.sliding_window_pattern": [True] * 3 + [False]}
    assert memory.split(sliding, 660, {}).kv == (64, 3 * 64 * (100 + 512))
    assert memory.split(sliding, 660, {"ubatch_size": 128}).kv == (64, 3 * 64 * (100 + 128))
    # Without the tensors' sizes, the weights are shared by layers, the output one of five.
    assert memory.split(SMALL, 500, {"gpu_layers": 2}).gpu == 200


def test_model_info_counts_a_jig_model_with_its_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "gpu_processes", lambda: {})
    monkeypatch.setattr(hardware, "gpus", lambda: [{"name": "GPU", "total": 4 * GB, "used": 0}])
    monkeypatch.setattr(hardware, "memory", lambda: {"total": 32 * GB, "available": 16 * GB})
    installed(tmp_path)
    tensors = [("token_embd.weight", (250,), F32), ("output.weight", (250,), F32)]
    tensors += [(f"blk.{i}.attn_q.weight", (250,), F32) for i in range(36)]
    (tmp_path / "data/models/llm/qwen3-8b.gguf").write_bytes(make_gguf(QWEN, tensors=tensors))
    with client(tmp_path) as c:
        info = lambda: c.get("/api/models/info", params={"model": "jig:qwen3-8b"}).json()  # noqa: E731
        f16 = info()
        assert f16["kind"] == "jig"
        assert f16["kv_type"] == "f16" and f16["kv_per_token"] == 147456
        # The embeddings, one tensor of 38, stay on the CPU.
        assert f16["gpu_size"] == round(f16["size"] * 37 / 38)
        settings = "/api/store/models/qwen3-8b/settings"
        c.patch(settings, json={"cache_type": "q8_0"})
        q8 = info()
        assert q8["kv_type"] == "q8_0" and q8["kv_per_token"] == round(147456 * 34 / 64)
        # Half the memory a token: its whole context fits in 4 GB, where f16's doesn't.
        assert not f16["fit"]["whole"] and q8["fit"]["whole"]
        # No layers on the GPU: neither weights nor cache there, so all of it fits.
        c.patch(settings, json={"gpu_layers": 0})
        none = info()
        assert none["gpu_size"] == 0 and none["fit"]["whole"]


def test_what_runs_on_the_cpu_is_counted_against_system_memory():
    meta = weights()
    o = memory.OVERHEAD
    # No GPU: all of it in system memory, weights, cache and working memory.
    ram = {"total": 2 * GB, "available": o + 660 + 256 * 500}
    alone = memory.fit(memory.split(meta, 660, {}), 1000, [], ram=ram)
    assert alone and alone["on_cpu"] and alone["limit"] == "ram" and alone["context"] == 500
    assert not alone["limited"] and alone["alone"]["context"] == 500
    # Its own memory, once it's loaded, is free for it.
    loaded = memory.fit(memory.split(meta, 660, {}), 1000, [], ram=ram, own_ram=256 * 500)
    assert loaded and loaded["whole"]
    # None of it on the GPU: the same, the GPU not counted.
    gpus = [{"total": GB, "used": 0}]
    none = memory.fit(memory.split(meta, 660, {"gpu_layers": 0}), 1000, gpus, ram=ram)
    assert none and none["on_cpu"] and none["context"] == 500
    # Two layers on the GPU: the cache of the other two in system memory limits the context.
    ram = {"total": 2 * GB, "available": 490 + 192 * 300}
    two = memory.fit(memory.split(meta, 660, {"gpu_layers": 2}), 1000, gpus, ram=ram)
    assert two and not two["on_cpu"] and two["limit"] == "ram" and two["context"] == 300
    # With the GPU's limit the lower, it's the GPU's, and without system memory read, only it.
    small = [{"total": o + 170 + 64 * 200, "used": 0}]
    gpu = memory.fit(memory.split(meta, 660, {"gpu_layers": 2}), 1000, small, ram=ram)
    assert gpu and gpu["limit"] == "gpu" and gpu["context"] == 200
    unread = memory.fit(memory.split(meta, 660, {"gpu_layers": 2}), 1000, small)
    assert unread and unread["context"] == 200
    assert memory.fit(memory.split(meta, 660, {}), 1000, []) is None


def test_the_store_says_a_model_on_the_cpu_runs_there_with_the_context_that_fits():
    meta = weights()
    o = memory.OVERHEAD
    ram = {"total": 2 * GB, "available": o + 660 + 256 * 5000}
    cpu = memory.place(memory.split(meta, 660, {}), 10000, [], ram)
    assert cpu["where"] == "cpu" and cpu["context"] == 5000 and not cpu["whole"]
    gpus = [{"total": GB, "used": 0}]
    none = memory.place(memory.split(meta, 660, {"gpu_layers": 0}), 10000, gpus, ram)
    assert none["where"] == "cpu" and none["context"] == 5000
    # Less than the least context it's counted with: it won't fit.
    short = {"total": GB, "available": o + 660 + 256 * 100}
    assert memory.place(memory.split(meta, 660, {}), 10000, [], short)["where"] == "none"
    assert memory.place(memory.split(meta, 660, {}), 10000, [], None)["where"] == "unknown"


def test_model_info_counts_a_model_without_a_gpu_in_system_memory(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "memory", lambda: {"total": 32 * GB, "available": 2 * GB})
    installed(tmp_path)
    (tmp_path / "data/models/llm/qwen3-8b.gguf").write_bytes(make_gguf(QWEN))
    with client(tmp_path) as c:
        info = c.get("/api/models/info", params={"model": "jig:qwen3-8b"}).json()
        fit = info["fit"]
        assert fit["on_cpu"] and fit["limit"] == "ram" and not info["gpus"]
        room = 2 * GB - info["size"] - memory.OVERHEAD
        assert fit["context"] == room // info["kv_per_token"]


def test_a_loaded_jig_models_system_memory_is_what_its_settings_keep_there():
    meta = weights()
    # Two layers on the GPU: the other two's weights and their cache at its context.
    two = memory.split(meta, 660, {"gpu_layers": 2})
    assert memory.in_ram(two, 100, True) == 490 + 192 * 100
    # Its VRAM's cache and working memory aren't counted again in system memory.
    assert memory.in_ram(memory.split(meta, 660, {}), 100, True) == 40
    # None on a GPU: all of it, with its working memory.
    assert memory.in_ram(two, 100, False) == 660 + 256 * 100 + memory.OVERHEAD


def test_model_info_counts_a_loaded_jig_model_by_its_settings(tmp_path, monkeypatch):
    from jig.providers import jig

    monkeypatch.setattr(hardware, "gpus", lambda: [{"name": "GPU", "total": 4 * GB, "used": 0}])
    monkeypatch.setattr(hardware, "memory", lambda: {"total": 32 * GB, "available": 16 * GB})
    installed(tmp_path)
    tensors = [("token_embd.weight", (250,), F32), ("output.weight", (250,), F32)]
    tensors += [(f"blk.{i}.attn_q.weight", (250,), F32) for i in range(36)]
    (tmp_path / "data/models/llm/qwen3-8b.gguf").write_bytes(make_gguf(QWEN, tensors=tensors))
    vram = 2 * GB

    async def loaded(self):
        size = (tmp_path / "data/models/llm/qwen3-8b.gguf").stat().st_size
        # As `Workers.describe` gives it: the VRAM, cache and all, is more than the file.
        return [{"name": "qwen3-8b", "size": max(size, vram), "vram": vram, "context": 1000}]

    monkeypatch.setattr(jig.Jig, "loaded", loaded)
    with client(tmp_path) as c:
        info = c.get("/api/models/info", params={"model": "jig:qwen3-8b"}).json()
        # Only the embeddings are in system memory, not `size - vram`, which is 0 here.
        assert info["loaded"]["ram"] == info["size"] - info["gpu_size"] > 0
