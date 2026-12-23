"""What a model costs to run: the KV cache, and what fits when Ollama is on this machine
(docs/ai/models/README.md)."""

from __future__ import annotations

from test_agents import client


def ollama_server(monkeypatch, loaded: bool):
    """Ollama with one model, `tiny`, loaded or not; counts the /api/show calls."""
    import httpx2 as httpx

    from jig.providers import ollama

    calls = {"show": 0}
    info = {
        "general.architecture": "llama",
        "llama.block_count": 2,
        "llama.attention.head_count": 8,
        "llama.attention.head_count_kv": 2,
        "llama.embedding_length": 512,
        "llama.context_length": 8192,
    }

    def handle(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/tags":
            return httpx.Response(
                200, json={"models": [{"name": "tiny:latest", "size": 1 << 30, "digest": "d1"}]}
            )
        if path == "/api/show":
            calls["show"] += 1
            return httpx.Response(
                200,
                json={
                    "details": {
                        "family": "llama",
                        "parameter_size": "1B",
                        "quantization_level": "Q4_K_M",
                    },
                    "model_info": info,
                    "capabilities": ["completion", "tools"],
                },
            )
        if path == "/api/ps":
            running = [
                {
                    "name": "tiny:latest",
                    "size": 3 << 29,
                    "size_vram": 1 << 30,
                    "context_length": 4096,
                }
            ]
            return httpx.Response(200, json={"models": running if loaded else []})
        return httpx.Response(404, json={"error": "not found"})

    monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(handle))
    return calls


def test_kv_cache_counts_only_layers_that_keep_one():
    from jig.providers.memory import kv_cache

    KV_BYTES = 2  # f16

    plain = {
        "general.architecture": "llama",
        "llama.block_count": 2,
        "llama.attention.head_count": 8,
        "llama.attention.head_count_kv": 2,
        "llama.embedding_length": 512,
    }
    # Two layers, two KV heads, keys and values of 64 each.
    assert kv_cache(plain) == (2 * 2 * (64 + 64) * KV_BYTES, 0)
    hybrid = {
        "general.architecture": "qwen35",
        "qwen35.block_count": 4,
        "qwen35.attention.head_count": 16,
        "qwen35.attention.head_count_kv": [0, 0, 0, 4],
        "qwen35.attention.key_length": 256,
        "qwen35.attention.value_length": 256,
    }
    assert kv_cache(hybrid) == (4 * 512 * KV_BYTES, 0)
    # Without the per-layer list, the interval says which layers have full attention.
    interval = dict(hybrid, **{"qwen35.attention.head_count_kv": 4})
    interval["qwen35.full_attention_interval"] = 4
    assert kv_cache(interval) == kv_cache(hybrid)
    sliding = {
        "general.architecture": "gemma4",
        "gemma4.block_count": 2,
        "gemma4.attention.head_count": 16,
        "gemma4.attention.head_count_kv": [8, 1],
        "gemma4.attention.key_length": 512,
        "gemma4.attention.value_length": 512,
        "gemma4.attention.key_length_swa": 256,
        "gemma4.attention.value_length_swa": 256,
        "gemma4.attention.sliding_window": 1024,
        "gemma4.attention.sliding_window_pattern": [True, False],
    }
    # A window of 1024, and the micro-batch of 512 past it.
    assert kv_cache(sliding) == (1 * 1024 * KV_BYTES, 8 * 512 * KV_BYTES * (1024 + 512))
    assert kv_cache({"general.architecture": "bert"}) is None


def test_model_info_says_what_fits_only_when_ollama_is_on_this_machine(tmp_path, monkeypatch):
    from jig import hardware

    calls = ollama_server(monkeypatch, loaded=True)
    gb = 1 << 30
    monkeypatch.setattr(
        hardware, "gpus", lambda: [{"name": "GPU", "total": 8 * gb, "used": 2 * gb, "free": 6 * gb}]
    )
    monkeypatch.setattr(hardware, "memory", lambda: {"total": 32 * gb, "available": 16 * gb})
    with client(tmp_path, {"JIG_OLLAMA_LOCAL": "1"}) as c:
        got = c.get("/api/models/info", params={"model": "tiny"}).json()
        assert got["kind"] == "ollama"
        assert got["parameters"] == "1B" and got["context_length"] == 8192
        assert got["kv_per_token"] == 2 * 2 * 128 * 2
        assert got["loaded"] == {
            "size": 3 << 29,
            "vram": gb,
            "ram": gb // 2,
            "context": 4096,
            "until": None,
        }
        # 8 GB, 1 GB used by others (2 used, 1 of it its own), the 1 GB of weights and Ollama's
        # working memory leave the rest for context: more than its 8192 tokens.
        assert got["fit"]["whole"] and got["fit"]["context"] == 8192
        assert c.get("/api/models/info", params={"model": "tiny"}).status_code == 200
        assert calls["show"] == 1  # once per model version
        assert c.get("/api/models/info", params={"model": "huge"}).status_code == 404
        assert c.get("/api/models/loaded").json()["models"][0]["vram"] == gb
    with client(tmp_path, {"JIG_OLLAMA_LOCAL": "0"}) as c:
        got = c.get("/api/models/info", params={"model": "tiny"}).json()
        assert got["fit"] is None and got["gpus"] is None and "why_no_fit" in got


def test_ollama_is_on_this_machine_when_its_host_is():
    from jig.settings import Settings

    assert Settings.from_env({}).ollama_local
    assert not Settings.from_env({"OLLAMA_HOST": "http://ollama.lan"}).ollama_local
    assert Settings.from_env(
        {"OLLAMA_HOST": "http://ollama.lan", "JIG_OLLAMA_LOCAL": "1"}
    ).ollama_local
