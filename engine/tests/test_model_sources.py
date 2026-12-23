"""Where models come from (docs/ai/models/model-store.md): GGUF headers read from a download
in pieces, what's pasted read as a hub's repository or a link, and whether a model fits this
machine. `make_gguf` and `QWEN` are the store's tests' too."""

from __future__ import annotations

import asyncio
import hashlib
import struct
from collections.abc import Sequence

import pytest

from jig.providers import memory
from jig.runtimes import gguf, hub

GB = 1 << 30

# ── GGUF headers ─────────────────────────────────────────────────────────────


def _string(s: str) -> bytes:
    b = s.encode()
    return struct.pack("<Q", len(b)) + b


def _value(v) -> tuple[int, bytes]:
    if isinstance(v, bool):
        return 7, struct.pack("<?", v)
    if isinstance(v, int):
        return 4, struct.pack("<I", v)
    if isinstance(v, float):
        return 6, struct.pack("<f", v)
    if isinstance(v, str):
        return 8, _string(v)
    inner = _value(v[0])[0]
    body = b"".join(_value(x)[1] for x in v)
    return 9, struct.pack("<IQ", inner, len(v)) + body


def make_gguf(meta: dict, tail: int = 1000, tensors: Sequence = ()) -> bytes:
    """A GGUF file: its header with `meta` and the list of `tensors` (`(name, dims, type)`),
    then `tail` bytes standing for the tensors."""
    out = b"GGUF" + struct.pack("<IQQ", 3, len(tensors), len(meta))
    for k, v in meta.items():
        kind, body = _value(v)
        out += _string(k) + struct.pack("<I", kind) + body
    for name, dims, kind in tensors:
        out += _string(name) + struct.pack(f"<I{len(dims)}QIQ", len(dims), *dims, kind, 0)
    return out + b"\x7f" * tail


QWEN = {
    "general.architecture": "qwen3",
    "general.size_label": "8B",
    "general.file_type": 15,
    "qwen3.block_count": 36,
    "qwen3.context_length": 40960,
    "qwen3.embedding_length": 4096,
    "qwen3.attention.head_count": 32,
    "qwen3.attention.head_count_kv": 8,
    "qwen3.attention.key_length": 128,
    "qwen3.attention.value_length": 128,
    # The tokenizer's lists, which aren't kept.
    "tokenizer.ggml.tokens": [f"tok{i}" for i in range(5000)],
    "tokenizer.ggml.token_type": [1] * 5000,
}


def chunked(data: bytes, size: int):
    async def gen():
        for i in range(0, len(data), size):
            yield data[i : i + size]

    return gen()


def test_a_header_is_read_from_a_download_in_pieces():
    meta = asyncio.run(gguf.read_stream(chunked(make_gguf(QWEN), 7)))
    assert meta["qwen3.block_count"] == 36 and meta["tokenizer.ggml.tokens"] is None
    assert meta["tokenizer.ggml.token_type"] is None
    assert gguf.describe(meta) == {
        "family": "qwen3",
        "parameters": "8B",
        "quantization": "Q4_K_M",
        "kind": "chat",
        "capabilities": ["completion"],
        "loads": True,
        "image": False,
    }
    # 36 layers × 8 KV heads × (128 + 128) × 2 bytes.
    assert memory.kv_cache(meta) == (36 * 8 * 256 * 2, 0)
    assert memory.context_length(meta) == 40960


def test_what_a_file_is_for_comes_from_its_header():
    assert gguf.kind({"general.architecture": "nomic-bert"}) == "embedding"
    assert gguf.kind({"general.architecture": "qwen3", "qwen3.pooling_type": 3}) == "embedding"
    assert gguf.kind({"general.architecture": "clip", "general.type": "mmproj"}) == "projector"
    assert gguf.kind({"general.architecture": "llama", "general.type": "adapter"}) == "adapter"


def test_a_model_the_pinned_llama_cpp_cant_load_is_said_to_be():
    """Its architecture isn't one the build knows (B93); a projector's or an adapter's is loaded
    with a model, and a file that gives none isn't doubted."""
    assert gguf.describe({"general.architecture": "lfm3"})["loads"]
    unknown = {"general.architecture": "nothing-yet"}
    assert not gguf.describe(unknown)["loads"]
    assert gguf.describe({**unknown, "general.type": "mmproj"})["loads"]
    assert gguf.describe({**unknown, "general.type": "adapter"})["loads"]
    assert gguf.describe({})["loads"]
    # An image model's file is one llama.cpp never loads, not one waiting on a newer build.
    assert not gguf.describe(unknown)["image"]
    flux = gguf.describe({"general.architecture": "flux"})
    assert not flux["loads"] and flux["image"]


def test_what_a_model_can_do_comes_from_its_chat_template():
    def can(template: str | None, **more) -> list[str]:
        meta = {"general.architecture": "qwen3", "tokenizer.chat_template": template, **more}
        return gguf.capabilities(meta)

    qwen = "{%- if tools %}<tools>{% endif %}{%- if enable_thinking %}<think>{% endif %}"
    assert can(qwen) == ["completion", "tools", "thinking"]
    assert can("{{ messages[0].content }}</think>") == ["completion", "thinking"]
    # A message from a tool isn't being offered tools.
    assert can("{% if message.role == 'tool' %}{% endif %}") == ["completion"]
    assert can(None) == ["completion"]
    # Command R and Hermes keep the tools in a template of their own.
    assert can("{{ x }}", **{"tokenizer.chat_template.tool_use": "{{ tools }}"}) == [
        "completion",
        "tools",
    ]
    assert gguf.capabilities({"general.architecture": "nomic-bert"}) == ["embedding"]
    assert gguf.capabilities({"general.architecture": "clip", "general.type": "mmproj"}) == []


def test_anything_else_isnt_a_gguf_file():
    with pytest.raises(gguf.NotGGUF, match="isn't a GGUF"):
        asyncio.run(gguf.read_stream(chunked(b"<html>nope</html>", 100)))
    with pytest.raises(gguf.NotGGUF, match="ends inside"):
        asyncio.run(gguf.read_stream(chunked(make_gguf(QWEN)[:300], 100)))


def test_names_say_the_quantization_and_the_model():
    assert gguf.quantization("Qwen3-8B-Q4_K_M.gguf") == "Q4_K_M"
    assert gguf.quantization("Qwen3-8B-UD-IQ2_XXS.gguf") == "IQ2_XXS"
    assert gguf.quantization("model-bf16.gguf") == "BF16"
    assert gguf.quantization("Qwen3-8B.gguf") == ""
    assert gguf.model_name("Q8_0/Big-Q8_0-00002-of-00003.gguf") == "Big-Q8_0"
    assert gguf.model_name("tiny.gguf") == "tiny"


# ── What's pasted ────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "hub_", "repo", "path", "tag", "url"),
    [
        ("unsloth/Qwen3-8B-GGUF", hub.HUB, "unsloth/Qwen3-8B-GGUF", "", "", ""),
        ("hf.co/unsloth/Qwen3-8B-GGUF:Q4_K_M", hub.HUB, "unsloth/Qwen3-8B-GGUF", "", "Q4_K_M", ""),
        (
            "https://huggingface.co/unsloth/Qwen3-8B-GGUF/blob/main/Qwen3-8B-Q4_K_M.gguf",
            hub.HUB,
            "unsloth/Qwen3-8B-GGUF",
            "Qwen3-8B-Q4_K_M.gguf",
            "",
            "",
        ),
        (
            "https://huggingface.co/o/r/tree/main/Q8_0",
            hub.HUB,
            "o/r",
            "Q8_0",
            "",
            "",
        ),
        ("https://hf-mirror.com/o/r", "https://hf-mirror.com", "o/r", "", "", ""),
        (
            "https://github.com/o/r/releases/download/v1/tiny.gguf",
            "",
            "",
            "",
            "",
            "https://github.com/o/r/releases/download/v1/tiny.gguf",
        ),
        ("example.com/tiny.gguf", "", "", "", "", "https://example.com/tiny.gguf"),
    ],
)
def test_whats_pasted_is_a_repository_or_a_link(text, hub_, repo, path, tag, url):
    src = hub.parse(text)
    assert (src.hub, src.repo, src.path, src.tag, src.url) == (hub_, repo, path, tag, url)


def test_a_hub_link_goes_through_the_hub_set():
    src = hub.parse("hf.co/o/r", "https://hf-mirror.com")
    assert src.hub == "https://hf-mirror.com"
    assert src.file_url("a b.gguf") == "https://hf-mirror.com/o/r/resolve/main/a%20b.gguf"


def test_a_pinned_file_is_written_off_the_event_loop(tmp_path, monkeypatch):
    """`hub.pinned` writes and hashes each piece in a thread (H100), and a file that isn't the
    one pinned leaves nothing behind."""
    from helpers import hub_files, written_on_loop

    data = b"x" * 3000
    hub_files(monkeypatch, lambda url: data)
    on_loop = written_on_loop(monkeypatch)

    async def fetch(sha256: str, target):
        await hub.pinned({}, "o/r", "abc", "m.onnx", sha256, target)

    target = tmp_path / "models" / "m.onnx"
    asyncio.run(fetch(hashlib.sha256(data).hexdigest(), target))
    assert target.read_bytes() == data
    assert on_loop and not any(on_loop)
    with pytest.raises(ValueError):
        asyncio.run(fetch("0" * 64, tmp_path / "other" / "m.onnx"))
    assert list((tmp_path / "other").iterdir()) == []


def test_whether_a_model_fits_counts_the_gpu_and_the_cpu():
    kv = (100_000, 0)
    gpu = [{"total": 8 * GB, "used": 0}]
    ram = {"total": 32 * GB, "available": 16 * GB}
    assert memory.place(memory.Split(4 * GB, kv), 40960, gpu, ram)["where"] == "gpu"
    assert memory.place(memory.Split(12 * GB, kv), 40960, gpu, ram)["where"] == "partly"
    assert memory.place(memory.Split(40 * GB, kv), 40960, gpu, ram)["where"] == "none"
    assert memory.place(memory.Split(4 * GB, kv), 40960, [], ram)["where"] == "cpu"


def test_models_that_could_be_unloaded_are_free_and_other_programs_are_said():
    """What could be unloaded counts as free (70ef); what other programs use, which JIG can't
    free, is counted too, and said when it makes a difference that matters."""
    kv = (100_000, 0)
    ram = {"total": 32 * GB, "available": 16 * GB}
    gpu = [{"total": 8 * GB, "used": 6 * GB}]
    # 6 GB used, all of it models that could be unloaded: as good as the GPU to itself.
    free = memory.place(memory.Split(4 * GB, kv), 40960, gpu, ram, 6 * GB)
    assert free["where"] == "gpu" and not free["limited"] and free["alone"] is None
    # Other programs' 6 GB leave too little: it would fit with the GPU to itself.
    limited = memory.place(memory.Split(4 * GB, kv), 40960, gpu, ram)
    assert limited["where"] == "partly" and limited["limited"]
    assert limited["alone"]["where"] == "gpu"
    # A little less context isn't worth saying; a lot less is.
    assert not memory.place(
        memory.Split(4 * GB, kv), 40960, [{"total": 8 * GB, "used": GB // 5}], ram
    )["limited"]
    fits = memory.fit(memory.Split(4 * GB, kv), 40960, [{"total": 8 * GB, "used": 2 * GB}])
    assert fits is not None and fits["weights_fit"] and fits["limited"]
    assert fits["context"] < fits["alone"]["context"] * memory.LIMITED
    freed = memory.fit(memory.Split(4 * GB, kv), 40960, [{"total": 8 * GB, "used": 2 * GB}], 2 * GB)
    assert freed is not None and not freed["limited"]
