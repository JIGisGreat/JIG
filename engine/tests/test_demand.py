"""Loading by demand (docs/ai/models/runtime.md#loading-by-demand): the models on this machine share
its GPU, the least recently used unloaded to make room, and those left unused unloaded after Keep
Models Loaded. JIG's workers are the stand-in llama-server (`test_workers.py`), and the GPU is
patched in."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx2 as httpx
import pytest
from helpers import make_ops
from test_model_sources import QWEN, make_gguf
from test_workers import installed

from jig import hardware
from jig.providers import ProviderError, memory, ollama
from jig.providers.base import Provider
from jig.providers.demand import Demand

GB = 1024**3


@pytest.fixture(autouse=True)
def no_ollama(monkeypatch):
    """An Ollama on this machine with nothing loaded, so these tests never reach a real one."""
    none = lambda _: httpx.Response(200, json={"models": []})  # noqa: E731
    monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(none))


def gpu(monkeypatch, total: int, used: int | Callable[[], int] = 0) -> None:
    """A GPU of `total` bytes, `used` of them (a number, or a function for what's loaded now)."""

    def read() -> list[dict[str, Any]]:
        u = used() if callable(used) else used
        return [{"name": "GPU", "total": total, "used": u, "free": total - u}]

    monkeypatch.setattr(hardware, "gpus", read)


class Loaded(Provider):
    """A connection with models loaded, each holding `held` bytes of the GPU."""

    kind = "ollama"
    manages = True

    def __init__(self, held: dict[str, int]):
        super().__init__("Fake", "")
        self.connection = "fake"
        self.held = held
        self.unloaded: list[str] = []

    async def loaded(self) -> list[dict[str, Any]]:
        return [
            {"name": n, "size": b, "vram": b, "context": None, "until": None}
            for n, b in self.held.items()
        ]

    async def unload(self, model: str) -> None:
        if model == "stuck":
            raise ProviderError("can't")
        del self.held[model]
        self.unloaded.append(model)


def test_the_least_recently_used_are_unloaded_until_the_model_fits(monkeypatch):
    p = Loaded({"a": 3 * GB, "b": 3 * GB, "c": 3 * GB, "stuck": 1 * GB})
    gpu(monkeypatch, 12 * GB, lambda: sum(p.held.values()))
    said: list[str] = []
    demand = Demand(lambda: [p], lambda: 300.0, said.append)

    async def go():
        for value in ("fake:c", "fake:a", "fake:b"):  # c is the least recently used, b the most
            async with demand.using(value):
                pass
        async with demand.loading():
            await demand.room("fake:new", 2 * GB)  # 2 GB free: nothing to unload
        assert p.unloaded == []
        # c in use: never unloaded for another. A model JIG hasn't used ("stuck") counts as the
        # least recently used, and one that can't be unloaded is passed over.
        async with demand.using("fake:c"), demand.loading():
            await demand.room("fake:new", 7 * GB)
        assert p.unloaded == ["a", "b"]
        assert said == ["Unloaded fake:a to make room for fake:new"] + [
            "Unloaded fake:b to make room for fake:new"
        ]

    asyncio.run(go())


def test_without_a_gpu_nothing_is_unloaded_for_room():
    p = Loaded({"a": 3 * GB})
    demand = Demand(lambda: [p], lambda: 300.0)

    async def go():
        assert not await demand.shared()
        await demand.room("fake:new", 100 * GB)
        assert p.unloaded == []

    asyncio.run(go())


def test_a_model_left_unused_is_unloaded_after_keep_models_loaded():
    keep = [0.05]
    demand = Demand(lambda: [], lambda: keep[0])
    unloaded: list[str] = []

    async def unload() -> None:
        unloaded.append("m")

    async def go():
        async with demand.using("jig:m", unload):
            assert demand.until_iso("jig:m") is None  # in use
        assert demand.until_iso("jig:m") is not None
        async with demand.using("jig:m", unload):  # used again: its time starts over
            await asyncio.sleep(0.1)
        assert unloaded == []
        await asyncio.sleep(0.1)
        assert unloaded == ["m"] and demand.until_iso("jig:m") is None
        keep[0] = 0  # until another needs the room
        async with demand.using("jig:m", unload):
            pass
        await asyncio.sleep(0.1)
        assert unloaded == ["m"] and demand.until_iso("jig:m") is None

    asyncio.run(go())


def test_the_context_is_what_fits_beside_the_weights(monkeypatch):
    kv = memory.kv_cache(QWEN)
    assert kv == (147456, 0)
    p = Loaded({"other": 2 * GB})
    ceiling = [0]
    demand = Demand(lambda: [p], lambda: 300.0, ceiling=lambda: ceiling[0])

    async def context(total: int, used: int) -> int | None:
        gpu(monkeypatch, total, used)
        return await demand.context("jig:qwen", memory.Split(GB, kv), 40960)

    async def go():
        assert await demand.held("jig:qwen") == (2 * GB, 2 * GB)
        assert await context(24 * GB, 2 * GB) == 40960  # room for more: its trained context
        ceiling[0] = 32768  # Context When Not Set
        assert await context(24 * GB, 2 * GB) == 32768
        ceiling[0] = 0
        # What the other model holds counts as free, since it can be unloaded.
        assert await context(4 * GB, 2 * GB) == 17408
        assert await context(4 * GB, 3 * GB) == 10240  # 1 GB used by another program
        assert await context(2 * GB, 2 * GB) == 4096  # at least 4k, partly on the CPU
        # Its own memory counts as free too, so a model loaded counts what fits as it did.
        p.held = {"qwen": 2 * GB}
        assert await context(4 * GB, 2 * GB) == 17408
        monkeypatch.setattr(hardware, "gpus", lambda: [])
        # No GPU: its trained context; without the figures, llama.cpp's own.
        assert await demand.context("jig:qwen", memory.Split(GB, kv), 8192) == 8192
        assert await demand.context("jig:qwen", memory.Split(GB, None), 8192) is None

    asyncio.run(go())


def qwen(tmp_path, *names: str) -> None:
    installed(tmp_path)
    for name in names:
        (tmp_path / f"data/models/llm/{name}.gguf").write_bytes(make_gguf(QWEN))


def test_a_worker_runs_with_the_context_asked_for_or_what_fits(tmp_path, monkeypatch):
    qwen(tmp_path, "qwen3-8b")
    gpu(monkeypatch, 4 * GB, 1 * GB)
    ops = make_ops(tmp_path)

    async def chat(context: int = 0) -> list[str]:
        chosen = await ops.model("jig:qwen3-8b", "chat")
        options = {"context": context} if context else {}
        reply = await chosen.provider.chat(
            "qwen3-8b", [{"role": "user", "content": "Hi"}], options=options
        )
        return json.loads(reply["content"])["args"]

    async def go():
        args = await chat()
        assert args[args.index("--ctx-size") + 1] == "17408"  # what fits in the 3 GB free
        [w] = ops.runtime.workers.alive()
        assert await chat() and ops.runtime.workers.alive() == [w]  # the same worker
        args = await chat(8192)  # asked for another: restarted with it, as Ollama reloads
        assert args[args.index("--ctx-size") + 1] == "8192"
        [w2] = ops.runtime.workers.alive()
        assert w2 is not w and w.process.returncode is not None
        assert await (await ops.model("jig:qwen3-8b")).provider.window("qwen3-8b") == 8192
        [listed] = await ops.loaded_models("jig")
        assert listed["context"] == 8192 and listed["until"]  # unloaded in 5 minutes if unused
        await ops.runtime.workers.stop_all()

    asyncio.run(go())


def test_a_jig_model_makes_room_by_unloading_another(tmp_path, monkeypatch):
    qwen(tmp_path, "one", "two")
    ops = make_ops(tmp_path)
    workers = ops.runtime.workers
    # Each worker holds 3 GB of an 8 GB GPU.
    monkeypatch.setattr(
        hardware, "gpu_processes", lambda: {w.process.pid: 3 * GB for w in workers.alive()}
    )
    gpu(monkeypatch, 8 * GB, lambda: 3 * GB * len(workers.alive()))

    async def go():
        await ops.load_model("jig:one")
        # Two needs its 32k context's 4.5 GB: one, unused, is unloaded for it.
        await ops.load_model("jig:two")
        assert [w.model for w in workers.alive()] == ["two"]
        said = [e["message"] for e in ops.log.entries]
        assert "Unloaded jig:one to make room for jig:two" in said
        # In use, it isn't.
        async with ops.demand.using("jig:two"):
            await ops.load_model("jig:one")
        assert sorted(w.model for w in workers.alive()) == ["one", "two"]
        await workers.stop_all()

    asyncio.run(go())


def test_an_embedding_model_runs_on_the_cpu_rather_than_unload_another(tmp_path, monkeypatch):
    qwen(tmp_path, "one")
    meta = {"general.architecture": "nomic-bert", "nomic-bert.pooling_type": 1}
    (tmp_path / "data/models/llm/nomic-embed.gguf").write_bytes(make_gguf(meta))
    ops = make_ops(tmp_path)
    workers = ops.runtime.workers
    monkeypatch.setattr(
        hardware, "gpu_processes", lambda: {w.process.pid: 3 * GB for w in workers.alive()}
    )
    full = [False]
    gpu(monkeypatch, 8 * GB, lambda: 8 * GB if full[0] else 3 * GB * len(workers.alive()))

    async def go():
        # With room, on the GPU.
        await ops.embed("jig:nomic-embed", "text")
        assert workers.running["nomic-embed"].args == ()
        await workers.stop("nomic-embed")
        # With the GPU full, the chat model stays and the embedding model runs on the CPU,
        # and stays there while it's loaded.
        await ops.load_model("jig:one")
        full[0] = True
        await ops.embed("jig:nomic-embed", "text")
        assert sorted(w.model for w in workers.alive()) == ["nomic-embed", "one"]
        cpu = workers.running["nomic-embed"]
        assert cpu.args == ("--n-gpu-layers", "0")
        full[0] = False
        await ops.embed("jig:nomic-embed", "more")
        assert workers.running["nomic-embed"] is cpu
        said = [e["message"] for e in ops.log.entries]
        assert "Loaded jig:nomic-embed on the CPU: the GPU has no room" in said
        await workers.stop_all()

    asyncio.run(go())


def test_ollama_on_this_machine_makes_room_and_keeps_models_as_set(tmp_path, monkeypatch):
    qwen(tmp_path, "one")
    ops = make_ops(tmp_path)
    workers = ops.runtime.workers
    loaded: list[dict[str, Any]] = []
    sent: list[tuple[str, dict[str, Any]]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        body = json.loads(request.content) if request.content else {}
        sent.append((path, body))
        if path == "/api/ps":
            return httpx.Response(200, json={"models": loaded})
        if path == "/api/tags":
            listed = [{"name": "qwen3:8b", "size": 5 * GB, "digest": "d1"}]
            return httpx.Response(200, json={"models": listed})
        if path == "/api/show":
            return httpx.Response(200, json={"model_info": {}, "details": {}})
        if path == "/api/generate":
            loaded.append({"name": "qwen3:8b", "size": 5 * GB, "size_vram": 5 * GB})
            return httpx.Response(200, json={"done": True})
        reply = {"message": {"role": "assistant", "content": "Hi"}, "done": True}
        return httpx.Response(200, text=json.dumps(reply) + "\n")

    monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(handle))
    monkeypatch.setattr(
        hardware, "gpu_processes", lambda: {w.process.pid: 3 * GB for w in workers.alive()}
    )
    gpu(monkeypatch, 8 * GB, lambda: 3 * GB * len(workers.alive()) + 5 * GB * len(loaded))

    async def go():
        await ops.load_model("jig:one")
        chosen = await ops.model("ollama:qwen3:8b", "chat")
        reply = await chosen.provider.chat("qwen3:8b", [{"role": "user", "content": "Hi"}])
        assert reply["content"] == "Hi"
        # JIG's model was unloaded for Ollama's, which was loaded before the chat.
        assert workers.alive() == []
        paths = [p for p, _ in sent]
        assert paths.index("/api/generate") < paths.index("/api/chat")
        assert all(b["keep_alive"] == 300 for p, b in sent if p in ("/api/generate", "/api/chat"))
        # Loaded already, nothing more is asked of it but what fits (its figures unknown) and
        # the chat.
        sent.clear()
        await chosen.provider.chat("qwen3:8b", [{"role": "user", "content": "Hi"}])
        assert [p for p, _ in sent] == ["/api/ps", "/api/tags", "/api/chat"]

    asyncio.run(go())


def test_an_ollama_embedding_model_is_loaded_through_embed(tmp_path, monkeypatch):
    """Ollama refuses `/api/generate` for a model that only embeds, so one is loaded through
    `/api/embed` with no input, after room is made for it."""
    qwen(tmp_path, "one")
    ops = make_ops(tmp_path)
    workers = ops.runtime.workers
    loaded: list[dict[str, Any]] = []
    sent: list[tuple[str, dict[str, Any]]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        body = json.loads(request.content) if request.content else {}
        sent.append((path, body))
        if path == "/api/ps":
            return httpx.Response(200, json={"models": loaded})
        if path == "/api/tags":
            listed = [{"name": "nomic-embed-text:latest", "size": 5 * GB, "digest": "e1"}]
            return httpx.Response(200, json={"models": listed})
        if path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["embedding"], "model_info": {}})
        if path == "/api/generate":
            said = {"error": '"nomic-embed-text" does not support generate'}
            return httpx.Response(400, json=said)
        loaded[:] = [{"name": "nomic-embed-text:latest", "size": 5 * GB, "size_vram": 5 * GB}]
        return httpx.Response(200, json={"embeddings": [[0.5]] if body.get("input") else []})

    monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(handle))
    monkeypatch.setattr(
        hardware, "gpu_processes", lambda: {w.process.pid: 3 * GB for w in workers.alive()}
    )
    gpu(monkeypatch, 8 * GB, lambda: 3 * GB * len(workers.alive()) + 5 * GB * len(loaded))

    async def go():
        await ops.load_model("jig:one")
        chosen = await ops.model("ollama:nomic-embed-text", "embedding")
        assert await chosen.provider.embed("nomic-embed-text", "Hi") == [0.5]
        # JIG's model was unloaded for it, and it was loaded with no input before the call.
        assert workers.alive() == []
        embeds = [b for p, b in sent if p == "/api/embed"]
        assert [b.get("input") for b in embeds] == [None, "Hi"]
        assert "/api/generate" not in [p for p, _ in sent]
        # Loading it by hand (Load Model) goes the same way.
        loaded.clear()
        sent.clear()
        await chosen.provider.load("nomic-embed-text")
        assert "/api/generate" not in [p for p, _ in sent]
        assert loaded

    asyncio.run(go())


def test_two_calls_at_once_load_one_worker(tmp_path, monkeypatch):
    qwen(tmp_path, "qwen3-8b")
    ops = make_ops(tmp_path)
    workers = ops.runtime.workers
    monkeypatch.setattr(
        hardware, "gpu_processes", lambda: {w.process.pid: 1.5 * GB for w in workers.alive()}
    )
    # Counted after the first had loaded, the second would choose a smaller context.
    gpu(monkeypatch, 4 * GB, lambda: int(1.5 * GB) * len(workers.alive()))

    async def go():
        chosen = await ops.model("jig:qwen3-8b", "chat")
        hi = [{"role": "user", "content": "Hi"}]
        await asyncio.gather(*(chosen.provider.chat("qwen3-8b", hi) for _ in range(2)))
        # The second waited for the first's load, and used its worker as it was.
        [w] = workers.alive()
        assert w.process.returncode is None and w.context == 24576
        said = [e["message"] for e in ops.log.entries]
        assert not any("to make room" in m for m in said)
        await workers.stop_all()

    asyncio.run(go())
