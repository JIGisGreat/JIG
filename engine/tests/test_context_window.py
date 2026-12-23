"""The context window (docs/ai/context.md#the-context-window): what fits, sent to an Ollama on
this machine and chosen again when JIG's worker restarts, and Context Window's sources."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx2 as httpx
from helpers import make_ops
from test_demand import (
    GB,
    gpu,
    no_ollama,  # noqa: F401  (autouse: no real Ollama is reached)
    qwen,
)
from test_model_sources import QWEN

from jig import hardware
from jig.providers import ollama


def test_ollama_on_this_machine_is_sent_what_fits(tmp_path, monkeypatch):
    """Without a Context Length, a chat is sent the context that fits (docs/ai/context.md#the-
    context-window), not left to Ollama's default, and every call sends it, or Ollama reloads."""
    ops = make_ops(tmp_path)
    loaded: list[dict[str, Any]] = []
    sent: list[tuple[str, dict[str, Any]]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        body = json.loads(request.content) if request.content else {}
        sent.append((path, body))
        if path == "/api/ps":
            return httpx.Response(200, json={"models": loaded})
        if path == "/api/tags":
            listed = [{"name": "qwen3:8b", "size": 2 * GB, "digest": "d2"}]
            return httpx.Response(200, json={"models": listed})
        if path == "/api/show":
            return httpx.Response(200, json={"model_info": QWEN, "details": {}})
        if path == "/api/generate":
            n = body["options"]["num_ctx"]
            loaded[:] = [{"name": "qwen3:8b", "size": 3 * GB, "size_vram": 3 * GB}]
            loaded[0]["context_length"] = n
            return httpx.Response(200, json={"done": True})
        reply = {"message": {"role": "assistant", "content": "Hi"}, "done": True}
        return httpx.Response(200, text=json.dumps(reply) + "\n")

    monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(handle))
    gpu(monkeypatch, 5 * GB, lambda: 3 * GB * len(loaded))

    def asked(path: str) -> list[Any]:
        return [b.get("options", {}).get("num_ctx") for p, b in sent if p == path]

    async def go():
        chosen = await ops.model("ollama:qwen3:8b", "chat")
        hi = [{"role": "user", "content": "Hi"}]
        fits = await ops.context_window("ollama:qwen3:8b")
        assert fits["from"] == "fits" and 4096 < fits["window"] < 40960
        await chosen.provider.chat("qwen3:8b", hi)
        assert asked("/api/generate") == asked("/api/chat") == [fits["window"]]
        # Loaded with it, its own memory counted as free: the same, and no reload.
        assert await ops.context_window("ollama:qwen3:8b") == fits
        sent.clear()
        await chosen.provider.chat("qwen3:8b", hi)
        assert asked("/api/generate") == [] and asked("/api/chat") == [fits["window"]]
        # Set, it's reloaded with that; then not set, with what fits again.
        await chosen.provider.chat("qwen3:8b", hi, options={"context": 8192})
        assert loaded[0]["context_length"] == 8192
        sent.clear()
        await chosen.provider.chat("qwen3:8b", hi)
        assert asked("/api/generate") == [fits["window"]]

    asyncio.run(go())


def test_a_restart_for_new_settings_chooses_what_fits_again(tmp_path, monkeypatch):
    """F2af: a worker loaded with what fits is restarted for new settings with what fits then,
    and one loaded with a context a call set keeps it."""
    qwen(tmp_path, "qwen3-8b")
    free = [3 * GB]  # with it unloaded; loaded, its worker holds 1 GB more
    ops = make_ops(tmp_path)
    workers = ops.runtime.workers
    monkeypatch.setattr(
        hardware, "gpu_processes", lambda: {w.process.pid: GB for w in workers.alive()}
    )
    gpu(monkeypatch, 4 * GB, lambda: 4 * GB - free[0] + GB * len(workers.alive()))

    async def go():
        chosen = await ops.model("jig:qwen3-8b", "chat")
        jig = chosen.provider
        await jig.chat("qwen3-8b", [{"role": "user", "content": "Hi"}])
        assert await jig.window("qwen3-8b") == 17408
        free[0] = 2 * GB  # less room since it loaded
        await ops.runtime.change_settings("qwen3-8b", {"threads": 4})
        assert await jig.reload("qwen3-8b")
        assert await jig.window("qwen3-8b") == 10240
        await jig.chat("qwen3-8b", [{"role": "user", "content": "Hi"}], options={"context": 8192})
        await ops.runtime.change_settings("qwen3-8b", {"threads": 6})
        assert await jig.reload("qwen3-8b")
        assert await jig.window("qwen3-8b") == 8192
        await ops.runtime.workers.stop_all()

    asyncio.run(go())


def test_the_context_window_says_where_it_came_from(tmp_path, monkeypatch):
    window: list[int] = []

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/ps":
            loaded = [{"name": "qwen3:8b", "context_length": n} for n in window]
            return httpx.Response(200, json={"models": loaded})
        if request.url.path == "/api/tags":
            listed = [{"name": "qwen3:8b", "size": 2 * GB, "digest": "d3"}]
            return httpx.Response(200, json={"models": listed})
        return httpx.Response(200, json={"model_info": QWEN, "details": {}})

    monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(handle))
    ops = make_ops(tmp_path)

    async def go():
        # No GPU: Ollama's own window, as it said it ran; before that, the trained context.
        assert await ops.context_window("qwen3:8b", 2048) == {"window": 2048, "from": "set"}
        assert await ops.context_window("qwen3:8b") == {"window": 40960, "from": "trained"}
        window.append(4096)
        assert await ops.context_window("qwen3:8b") == {"window": 4096, "from": "runtime"}

    asyncio.run(go())
