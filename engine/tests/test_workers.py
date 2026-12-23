"""JIG's workers (docs/ai/models/runtime.md#workers): models loaded into them and unloaded, chat and
embeddings through them, and a restart waiting for the calls on one. A small Python server stands
in for llama-server."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest
from helpers import make_ops
from test_operations import client, one

from jig import hardware
from jig.providers import ProviderError

# Stands in for llama-server: chat streamed, its reply saying the flags it was started with and
# what it was sent (all but the messages), with a tool call when given tools, a second late when
# the message is "Slow"; Flash Attention off for a model named no-fa; embeddings only when
# started for them, of a text no longer than its batch (a token a character), saying the text's
# length, the batch and the context.
SERVER = """#!PYTHON
import http.server, json, os, sys, time
args = sys.argv[1:]
port, alias = int(args[args.index("--port") + 1]), args[args.index("--alias") + 1]
key = os.environ["LLAMA_ARG_API_KEY"]
if "broken" in alias:
    print("ggml_cuda: out of memory", flush=True)
    sys.exit(1)
if alias.startswith("arch-"):
    print("llama_model_load: error loading model: unknown model architecture: '"
          + alias[5:] + "'", flush=True)
    sys.exit(1)
# Flash Attention as llama.cpp says it came to: not on a GPU that can't run it.
no_fa = "no-fa" in alias
if no_fa:
    print("llama_context: WARNING: flash attention not supported by CUDA0", flush=True)
print("resolve_fused_ops: Flash Attention " + ("disabled" if no_fa else "enabled"), flush=True)

class Handler(http.server.BaseHTTPRequestHandler):
    def answer(self, status, body, kind="application/json"):
        self.send_response(status)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        if self.path != "/health" and self.headers.get("Authorization") != "Bearer " + key:
            return self.answer(401, "{}")
        n_ctx = int(args[args.index("--ctx-size") + 1]) if "--ctx-size" in args else 4096
        props = {"status": "ok", "default_generation_settings": {"n_ctx": n_ctx}}
        self.answer(200, json.dumps(props))

    def do_POST(self):
        if self.headers.get("Authorization") != "Bearer " + key:
            return self.answer(401, "{}")
        got = json.loads(self.rfile.read(int(self.headers["content-length"])))
        if self.path == "/tokenize":
            return self.answer(200, json.dumps({"tokens": [ord(c) for c in got["content"]]}))
        if self.path == "/detokenize":
            return self.answer(200, json.dumps({"content": "".join(map(chr, got["tokens"]))}))
        if self.path == "/v1/embeddings":
            if "--embeddings" not in args:
                refused = {"error": {"message": "start with --embeddings"}}
                return self.answer(501, json.dumps(refused))
            batch = int(args[args.index("--ubatch-size") + 1]) if "--ubatch-size" in args else 512
            n_ctx = int(args[args.index("--ctx-size") + 1]) if "--ctx-size" in args else 4096
            if len(got["input"]) + 2 > batch:
                too_big = {"error": {"message": "input is too large to process"}}
                return self.answer(500, json.dumps(too_big))
            vector = [float(len(got["input"])), float(batch), float(n_ctx)]
            return self.answer(200, json.dumps({"data": [{"embedding": vector}]}))
        if got["messages"][-1]["content"] == "Slow":
            time.sleep(1)
        said = json.dumps({"args": args, "body": {k: v for k, v in got.items() if k != "messages"}})
        events = [{"choices": [{"delta": {"reasoning_content": "Hmm."}}]}]
        events.append({"choices": [{"delta": {"content": said}}]})
        if got.get("tools"):
            name = got["tools"][0]["function"]["name"]
            call = {"index": 0, "id": "c1", "function": {"name": name, "arguments": '{"x": 1}'}}
            events.append({"choices": [{"delta": {"tool_calls": [call]}}]})
        finish = "tool_calls" if got.get("tools") else "stop"
        events.append({"choices": [{"delta": {}, "finish_reason": finish}]})
        events.append({"choices": [], "usage": {"completion_tokens": 7}})
        stream = "".join("data: " + json.dumps(e) + "\\n\\n" for e in events) + "data: [DONE]\\n\\n"
        self.answer(200, stream, "text/event-stream")

    def log_message(self, *a):
        pass

http.server.HTTPServer(("127.0.0.1", port), Handler).serve_forever()
"""


def installed(tmp_path: Path, *models: str) -> None:
    """A runtime whose llama-server is the stand-in, and GGUF files for `models`."""
    folder = tmp_path / "data/runtimes/llama.cpp"
    folder.mkdir(parents=True)
    server = folder / "llama-server"
    server.write_text(SERVER.replace("PYTHON", sys.executable))
    server.chmod(0o755)
    (folder / "runtime.json").write_text(json.dumps({"build": "b1", "label": "CPU"}))
    (tmp_path / "data/models/llm").mkdir(parents=True, exist_ok=True)
    for m in models:
        (tmp_path / f"data/models/llm/{m}.gguf").write_bytes(b"GGUF" + b"\0" * 1000)


def test_a_model_loads_into_a_worker_and_unloading_stops_it(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "gpu_processes", lambda: {})
    installed(tmp_path, "qwen3-8b", "mmproj-qwen3")
    ops = make_ops(tmp_path)

    async def go():
        assert [m["value"] for m in await ops.list_models()] == ["jig:qwen3-8b"]
        # A bare name finds JIG's own once it has the model.
        assert await ops.load_model("qwen3-8b") == "jig:qwen3-8b"
        [w] = ops.runtime.workers.alive()
        # The task reading its output is held on it, as asyncio holds a task only weakly.
        assert w.reading is not None and not w.reading.done()
        [loaded] = await ops.loaded_models("jig")
        assert loaded["value"] == "jig:qwen3-8b" and loaded["context"] == 4096
        # Loading what's loaded is the same worker.
        await ops.load_model("jig:qwen3-8b")
        assert ops.runtime.workers.alive() == [w]
        assert await ops.unload_model("jig:qwen3-8b") == "jig:qwen3-8b"
        assert w.process.returncode is not None
        assert await ops.loaded_models("jig") == []

    asyncio.run(go())


def test_a_loaded_split_model_is_sized_by_all_its_files(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "gpu_processes", lambda: {})
    installed(tmp_path, "big-00001-of-00002", "big-00002-of-00002", "big.mmproj")
    ops = make_ops(tmp_path)

    async def go():
        await ops.load_model("jig:big")
        [loaded] = await ops.loaded_models("jig")
        assert loaded["size"] == 3 * 1004
        await ops.unload_model("jig:big")

    asyncio.run(go())


def test_a_worker_that_fails_to_load_says_why(tmp_path):
    installed(tmp_path, "broken-model")
    ops = make_ops(tmp_path)
    from jig.operations import Unavailable

    with pytest.raises(Unavailable, match="out of memory"):
        asyncio.run(ops.load_model("jig:broken-model"))
    assert ops.runtime.workers.alive() == []


def test_a_model_of_an_architecture_the_build_cant_load_says_so(tmp_path, monkeypatch):
    """An older build than JIG pins is to be updated, when the pinned one loads it (B93)."""
    from jig.operations import Unavailable
    from jig.runtimes import architectures, builds

    monkeypatch.setattr(architectures, "ARCHITECTURES", frozenset({"lfm3"}))
    installed(tmp_path, "arch-lfm3", "arch-newer", "arch-flux")
    ops = make_ops(tmp_path)
    with pytest.raises(Unavailable, match=r"llama\.cpp b1 can't load \(lfm3\): update llama"):
        asyncio.run(ops.load_model("jig:arch-lfm3"))
    with pytest.raises(Unavailable, match=r"JIG's llama\.cpp can't load yet \(newer\)$"):
        asyncio.run(ops.load_model("jig:arch-newer"))
    with pytest.raises(Unavailable, match=r"an image model's file \(flux\), which llama"):
        asyncio.run(ops.load_model("jig:arch-flux"))
    # The pinned build itself doesn't load it: updating wouldn't help.
    monkeypatch.setattr(builds, "BUILD", "b1")
    with pytest.raises(Unavailable, match="can't load yet"):
        asyncio.run(ops.load_model("jig:arch-lfm3"))

    # List Models and Model Info say so too, as the store does (rule 10).
    async def header(m):
        return {"general.architecture": m["name"][5:]}

    monkeypatch.setattr(ops.runtime, "header", header)
    listed = {m["name"]: m["loads"] for m in asyncio.run(ops.list_models("jig"))}
    assert listed == {"arch-flux": False, "arch-lfm3": True, "arch-newer": False}
    info = asyncio.run(ops.model_info("jig:arch-flux"))
    assert not info["loads"] and info["image"]


def test_without_a_runtime_jig_offers_nothing(tmp_path):
    ops = make_ops(tmp_path)

    async def go():
        assert await ops.list_models() == []
        # The picker lists JIG's own still, empty, to say where to add one.
        groups = await ops.model_catalogue()
        assert [(g["connection"], g["models"]) for g in groups][:2] == [("jig", []), ("ollama", [])]
        tested = await ops.test_connection("jig")
        assert not tested["ok"] and "install llama.cpp" in tested["message"]

    asyncio.run(go())


def test_chat_goes_through_the_worker_loaded_for_it(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "gpu_processes", lambda: {})
    installed(tmp_path, "qwen3-8b")
    ops = make_ops(tmp_path)
    tools = [{"type": "function", "function": {"name": "add", "parameters": {"type": "object"}}}]

    async def go():
        chosen = await ops.model("jig:qwen3-8b", "chat")
        streamed: list[tuple[str, str]] = []
        reply = await chosen.provider.chat(
            "qwen3-8b",
            [{"role": "user", "content": "Hi"}],
            options={
                "temperature": 0.2,
                "top_k": 20,
                "context": 8192,
                "effort": "low",
                "mirostat": 2,
                "dry_multiplier": 0.8,
                "logit_bias": [["hello", -2.0], ["the cat", False]],
            },
            think=True,
            on_chunk=lambda channel, text: streamed.append((channel, text)),
            tools=tools,
        )
        said = json.loads(reply["content"])
        # Loaded for the call, with its template; tool calls held to their schemas by it.
        assert "--jinja" in said["args"] and "--embeddings" not in said["args"]
        assert [w.model for w in ops.runtime.workers.alive()] == ["qwen3-8b"]
        body = said["body"]
        assert body["temperature"] == 0.2 and body["top_k"] == 20 and "context" not in body
        # llama.cpp's own settings, as it names them (docs/ai/models/model-settings.md).
        assert body["mirostat"] == 2 and body["dry_multiplier"] == 0.8
        assert body["logit_bias"] == [["hello", -2.0], ["the cat", False]]
        assert body["chat_template_kwargs"] == {"enable_thinking": True, "reasoning_effort": "low"}
        assert body["tools"] == tools and body["parallel_tool_calls"] is True
        assert reply["thinking"] == "Hmm." and streamed[0] == ("thinking", "Hmm.")
        assert reply["tool_calls"] == [
            {"id": "c1", "function": {"name": "add", "arguments": {"x": 1}}}
        ]
        assert reply["finish"] == "tool_calls" and reply["tokens"] == 7
        with pytest.raises(ProviderError, match="isn't an embedding model, so it can't embed"):
            await ops.embed("jig:qwen3-8b", "text")
        await ops.runtime.workers.stop_all()

    asyncio.run(go())


def test_a_prompt_bigger_than_the_worker_s_window_fails_saying_so(tmp_path, monkeypatch):
    from jig.nodes.ai.chat import check_fits, default_window

    monkeypatch.setattr(hardware, "gpu_processes", lambda: {})
    installed(tmp_path, "qwen3-8b")
    ops = make_ops(tmp_path)

    async def go():
        chosen = await ops.model("jig:qwen3-8b", "chat")
        await chosen.provider.chat("qwen3-8b", [{"role": "user", "content": "Hi"}])
        # The window is the one its worker runs with, asked only of a prompt past any default.
        assert await default_window(chosen.provider, "qwen3-8b", 5000) == 4096
        assert await default_window(chosen.provider, "qwen3-8b", 100) is None
        with pytest.raises(RuntimeError, match="more than the 4,096 JIG gives it .* to 8,192$"):
            check_fits(chosen.provider, "qwen3-8b", 5000, 4096, False)
        await ops.runtime.workers.stop_all()

    asyncio.run(go())


def test_a_worker_restarted_for_another_context_waits_for_the_calls_on_it(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "gpu_processes", lambda: {})
    installed(tmp_path, "qwen3-8b")
    ops = make_ops(tmp_path)

    async def go():
        chosen = await ops.model("jig:qwen3-8b", "chat")

        def ask(content: str, context: int):
            messages = [{"role": "user", "content": content}]
            return chosen.provider.chat("qwen3-8b", messages, options={"context": context})

        first = asyncio.create_task(ask("Slow", 8192))
        while not ops.runtime.workers.in_use("qwen3-8b"):
            await asyncio.sleep(0.05)
        second = await ask("Hi", 16384)
        # The first's reply came whole from the worker it began on, which restarted after it.
        assert first.done()
        args = [json.loads(r["content"])["args"] for r in (first.result(), second)]
        assert [a[a.index("--ctx-size") + 1] for a in args] == ["8192", "16384"]
        said = [e["message"] for e in ops.log.entries]
        assert "Restarting jig:qwen3-8b once the call on it is done" in said
        # Calls asking for the context it runs with share it.
        both = await asyncio.gather(ask("Slow", 16384), ask("Hi", 0))
        assert {json.loads(r["content"])["args"][-1] for r in both} == {"16384"}
        await ops.runtime.workers.stop_all()

    asyncio.run(go())


def test_a_cancelled_restart_leaves_its_worker_taking_calls(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "gpu_processes", lambda: {})
    installed(tmp_path, "qwen3-8b")
    ops = make_ops(tmp_path)

    async def go():
        chosen = await ops.model("jig:qwen3-8b", "chat")
        workers = ops.runtime.workers

        def ask(content: str, context: int):
            messages = [{"role": "user", "content": content}]
            return chosen.provider.chat("qwen3-8b", messages, options={"context": context})

        first = asyncio.create_task(ask("Slow", 8192))
        while not workers.in_use("qwen3-8b"):
            await asyncio.sleep(0.05)
        w = workers.running["qwen3-8b"]
        restarts = [asyncio.create_task(ask("Hi", 16384)) for _ in range(2)]
        while w.retiring < 2:
            await asyncio.sleep(0.01)
        # Another restart still waiting keeps calls off it; with none, it takes them again.
        restarts[0].cancel()
        await asyncio.sleep(0.05)
        assert w.retiring == 1
        restarts[1].cancel()
        await asyncio.gather(*restarts, return_exceptions=True)
        assert not w.retiring
        await first
        await ask("Hi", 0)
        assert workers.running["qwen3-8b"] is w
        await workers.stop_all()

    asyncio.run(go())


def test_an_embedding_model_embeds_in_a_worker_started_for_it(tmp_path, monkeypatch):
    from test_model_sources import make_gguf

    monkeypatch.setattr(hardware, "gpu_processes", lambda: {})
    installed(tmp_path)
    meta = {"general.architecture": "nomic-bert", "nomic-bert.pooling_type": 1}
    (tmp_path / "data/models/llm/nomic-embed.gguf").write_bytes(make_gguf(meta))
    ops = make_ops(tmp_path)

    async def go():
        assert await ops.embed("jig:nomic-embed", "text") == [4.0, 512.0, 4096.0]
        chosen = await ops.model("jig:nomic-embed", "embedding")
        with pytest.raises(ProviderError, match="isn't a chat model, so it can't chat"):
            await chosen.provider.chat("nomic-embed", [{"role": "user", "content": "Hi"}])
        await ops.runtime.workers.stop_all()

    asyncio.run(go())


def test_an_embedding_model_runs_with_its_context_as_its_batch_and_long_texts_are_cut(
    tmp_path, monkeypatch
):
    from test_model_sources import make_gguf

    monkeypatch.setattr(hardware, "gpu_processes", lambda: {})
    installed(tmp_path)
    meta = {"general.architecture": "nomic-bert", "nomic-bert.context_length": 2048}
    (tmp_path / "data/models/llm/nomic-embed.gguf").write_bytes(make_gguf(meta))
    long = {"general.architecture": "qwen3", "qwen3.context_length": 32768, "qwen3.pooling_type": 3}
    (tmp_path / "data/models/llm/qwen3-embedding.gguf").write_bytes(make_gguf(long))
    ops = make_ops(tmp_path)

    async def go():
        # A text that fits is embedded whole, in one batch of its context.
        cuts: list[int] = []
        vector = await ops.embed("jig:nomic-embed", "x" * 1000, on_cut=cuts.append)
        assert vector == [1000.0, 2048.0, 2048.0] and cuts == []
        # One past it is cut to the context, less its start and end tokens, as Ollama cuts it,
        # and said.
        vector = await ops.embed("jig:nomic-embed", "x" * 5137, on_cut=cuts.append)
        assert vector == [2046.0, 2048.0, 2048.0] and cuts == [2046]
        # A model trained for more runs with no more than EMBEDDING_CONTEXT.
        assert await ops.embed("jig:qwen3-embedding", "x" * 9000) == [8190.0, 8192.0, 8192.0]
        await ops.runtime.workers.stop_all()

    asyncio.run(go())


def test_the_nodes_load_and_unload(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "gpu_processes", lambda: {})
    installed(tmp_path, "tiny")
    with client(tmp_path) as c:
        loaded = one(c, "ai.load_model", {"model": "jig:tiny"}, "loaded", "model")
        assert loaded["outputs"]["r"] == "jig:tiny"
        listed = c.get("/api/models/loaded?connection=jig").json()["models"]
        assert [m["name"] for m in listed] == ["tiny"]
        one(c, "ai.unload_model", {"model": "jig:tiny"}, "unloaded", "model")
        assert c.get("/api/models/loaded?connection=jig").json()["models"] == []
        listed = one(c, "ai.runtimes", {}, "installed", "bool")
        assert listed["outputs"]["r"] is True
