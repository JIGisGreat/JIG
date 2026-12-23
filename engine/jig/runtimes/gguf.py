"""A GGUF file's header (docs/ai/models/model-store.md): the metadata llama.cpp's files begin
with, read from the start of a download or from a file, for what a model is (its architecture,
size, quantization and trained context), what it's for, and the KV cache its context takes
(`memory.kv_cache` reads the same keys Ollama's /api/show gives).

Only the metadata and the tensors' list are read, not the tensors: their sizes, by layer, say
how a model's weights are shared out between the GPU and the CPU (`memory.split`). The
tokenizer's lists (megabytes of strings) are skipped: an array is kept only when it's short and
of numbers, as the per-layer figures are."""

from __future__ import annotations

import re
import struct
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Any

from ..messages import Said
from . import architectures

MAGIC = b"GGUF"
# The most of a file read for its header: a big vocabulary takes a few megabytes.
MAX_HEADER = 64 * 1024 * 1024
# An array longer than this, or of text, isn't kept.
MAX_ARRAY = 4096

# GGUF's value types: struct formats for the fixed-size ones.
_FIXED = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<?", 10: "<Q"}
_FIXED |= {11: "<q", 12: "<d"}
_STRING, _ARRAY = 8, 9

# llama.cpp's `general.file_type`: the quantization most of the weights are in.
FILE_TYPES = {
    0: "F32", 1: "F16", 2: "Q4_0", 3: "Q4_1", 7: "Q8_0", 8: "Q5_0", 9: "Q5_1", 10: "Q2_K",
    11: "Q3_K_S", 12: "Q3_K_M", 13: "Q3_K_L", 14: "Q4_K_S", 15: "Q4_K_M", 16: "Q5_K_S",
    17: "Q5_K_M", 18: "Q6_K", 19: "IQ2_XXS", 20: "IQ2_XS", 21: "Q2_K_S", 22: "IQ3_XS",
    23: "IQ3_XXS", 24: "IQ1_S", 25: "IQ4_NL", 26: "IQ3_S", 27: "IQ3_M", 28: "IQ2_S", 29: "IQ2_M",
    30: "IQ4_XS", 31: "IQ1_M", 32: "BF16", 36: "TQ1_0", 37: "TQ2_0", 38: "MXFP4",
}  # fmt: skip

# ggml's tensor types: values per block, and bytes per block, for a tensor's size.
GGML_TYPES = {
    0: (1, 4), 1: (1, 2), 2: (32, 18), 3: (32, 20), 6: (32, 22), 7: (32, 24), 8: (32, 34),
    9: (32, 36), 10: (256, 84), 11: (256, 110), 12: (256, 144), 13: (256, 176), 14: (256, 210),
    15: (256, 292), 16: (256, 66), 17: (256, 74), 18: (256, 98), 19: (256, 50), 20: (32, 18),
    21: (256, 110), 22: (256, 82), 23: (256, 136), 24: (1, 1), 25: (1, 2), 26: (1, 4),
    27: (1, 8), 28: (1, 8), 29: (256, 56), 30: (1, 2), 34: (256, 54), 35: (256, 66),
    39: (32, 17),
}  # fmt: skip

# A layer's tensors, and its experts' (what `--n-cpu-moe` keeps on the CPU, by its pattern).
_LAYER = re.compile(r"blk\.(\d+)\.")
_EXPERTS = re.compile(r"\.ffn_(up|down|gate|gate_up)_(ch|)exps")

# Architectures that only embed (BERT's family), besides any that says how it pools.
EMBEDDING_ARCHITECTURES = {"bert", "nomic-bert", "nomic-bert-moe", "jina-bert-v2", "jina-bert-v3"}
EMBEDDING_ARCHITECTURES |= {"neo-bert", "modern-bert", "t5encoder"}

# A file that's one part of a model split in several (Qwen3-235B-Q4_K_M-00001-of-00003.gguf).
SHARD = re.compile(r"-(\d{5})-of-(\d{5})\.gguf$", re.I)


class NotGGUF(Said, ValueError):
    pass


class _Reader:
    """Bytes as they come, `read(n)` waiting for more when it needs them."""

    def __init__(self, more: Callable[[], Awaitable[bytes]]):
        self.more = more
        self.buf = bytearray()
        self.at = 0
        self.taken = 0

    async def _have(self, n: int) -> None:
        """Wait until `n` bytes are there to read."""
        while len(self.buf) - self.at < n:
            got = await self.more()
            if not got:
                raise NotGGUF("The file ends inside its header")
            del self.buf[: self.at]
            self.at = 0
            self.buf += got
        if self.taken + n > MAX_HEADER:
            raise NotGGUF("Its header is longer than {most} MB", most=MAX_HEADER // 1048576)

    async def read(self, n: int) -> bytes:
        await self._have(n)
        out = bytes(self.buf[self.at : self.at + n])
        self.at += n
        self.taken += n
        return out

    async def skip_strings(self, count: int) -> None:
        """Pass over `count` strings, the tokenizer's: in a loop over what's there, waiting
        only when it runs out, as an await for each of 300,000 took most of a second."""
        buf, unpack = self.buf, struct.unpack_from
        while count:
            at, end = self.at, len(buf)
            while count and end - at >= 8:
                n = unpack("<Q", buf, at)[0]
                if end - at - 8 < n:
                    break
                at += 8 + n
                count -= 1
            self.taken += at - self.at
            self.at = at
            if count:
                await self._have(8)
                await self._have(8 + unpack("<Q", self.buf, self.at)[0])
                buf = self.buf

    async def fixed(self, fmt: str) -> Any:
        return struct.unpack(fmt, await self.read(struct.calcsize(fmt)))[0]

    async def string(self) -> str:
        return (await self.read(await self.fixed("<Q"))).decode("utf-8", "replace")


async def _value(r: _Reader, kind: int) -> Any:
    if kind in _FIXED:
        return await r.fixed(_FIXED[kind])
    if kind == _STRING:
        return await r.string()
    if kind != _ARRAY:
        raise NotGGUF("Its header has a value of unknown type {kind}", kind=kind)
    inner, count = await r.fixed("<I"), await r.fixed("<Q")
    keep = inner in _FIXED and count <= MAX_ARRAY
    if inner in _FIXED and not keep:
        await r.read(struct.calcsize(_FIXED[inner]) * count)
        return None
    if keep:
        return [await _value(r, inner) for _ in range(count)]
    if inner == _STRING:
        await r.skip_strings(count)
        return None
    for _ in range(count):
        await _value(r, inner)
    return None


async def read(more: Callable[[], Awaitable[bytes]]) -> dict[str, Any]:
    """The metadata of the GGUF file whose bytes `more()` gives in turn (b"" at its end), by
    key, with `gguf.version` and `gguf.tensors`. Raises `NotGGUF` for anything else."""
    r = _Reader(more)
    if await r.read(4) != MAGIC:
        raise NotGGUF("It isn't a GGUF file")
    version = await r.fixed("<I")
    if version not in (2, 3):
        raise NotGGUF(
            "It's GGUF version {version}, which llama.cpp no longer reads", version=version
        )
    tensors, count = await r.fixed("<Q"), await r.fixed("<Q")
    meta: dict[str, Any] = {"gguf.version": version, "gguf.tensors": tensors}
    for _ in range(count):
        key = await r.string()
        meta[key] = await _value(r, await r.fixed("<I"))
    meta["gguf.weights"] = await _weights(r, tensors)
    return meta


async def _weights(r: _Reader, count: int) -> dict[str, Any] | None:
    """The tensors' bytes, by where llama.cpp puts them: `input` (the token embeddings, kept on
    the CPU), each layer's (`layers`) and its experts' (`experts`), and the rest, `output`;
    `tied` when the output reuses the embeddings, which llama.cpp then copies to the output's
    device. None when a tensor's type isn't known, or the list ends with the file."""
    out: dict[str, Any] = {"input": 0, "output": 0, "layers": [], "experts": [], "tied": True}
    try:
        for _ in range(count):
            name = await r.string()
            values = 1
            for _ in range(await r.fixed("<I")):
                values *= await r.fixed("<Q")
            kind = await r.fixed("<I")
            await r.read(8)  # its offset in the data
            if kind not in GGML_TYPES:
                return None
            per, size = GGML_TYPES[kind]
            n = values // per * size
            if name.startswith("token_embd."):
                out["input"] += n
            elif layer := _LAYER.match(name):
                i = int(layer[1])
                group = out["experts" if _EXPERTS.search(name) else "layers"]
                group.extend([0] * (i + 1 - len(group)))
                group[i] += n
            else:
                out["output"] += n
                out["tied"] = out["tied"] and name != "output.weight"
    except NotGGUF:
        return None
    return out


def merge_weights(parts: list[dict[str, Any] | None]) -> dict[str, Any] | None:
    """A split model's `gguf.weights`, from each of its parts'; None when any part's is."""
    if not parts or any(p is None for p in parts):
        return None
    out: dict[str, Any] = {"input": 0, "output": 0, "layers": [], "experts": [], "tied": True}
    for p in parts:
        assert p is not None
        out["input"] += p["input"]
        out["output"] += p["output"]
        out["tied"] = out["tied"] and p["tied"]
        for group in ("layers", "experts"):
            mine, theirs = out[group], p[group]
            mine.extend([0] * (len(theirs) - len(mine)))
            for i, n in enumerate(theirs):
                mine[i] += n
    return out


async def read_stream(chunks: AsyncIterator[bytes]) -> dict[str, Any]:
    """The metadata from the start of a download, read no further than it ends."""

    async def more() -> bytes:
        return await anext(chunks, b"")

    return await read(more)


async def read_file(path: Path) -> dict[str, Any]:
    with path.open("rb") as f:

        async def more() -> bytes:
            return f.read(1024 * 1024)

        return await read(more)


def kind(meta: dict[str, Any]) -> str:
    """What a file is: `chat` or `embedding` for a model, `projector` for a vision model's part
    (mmproj), `adapter` for a LoRA."""
    arch = str(meta.get("general.architecture") or "")
    typ = str(meta.get("general.type") or "").lower()
    if typ == "mmproj" or arch == "clip":
        return "projector"
    if typ == "adapter" or "adapter.type" in meta:
        return "adapter"
    if arch in EMBEDDING_ARCHITECTURES or meta.get(f"{arch}.pooling_type"):
        return "embedding"
    return "chat"


# What a chat template that offers tools, or thinking, says: Ollama tells both from the template
# as well. Tools are the `tools` it's given; thinking is Qwen's and DeepSeek's think tags, or the
# switch for them.
_TOOLS = re.compile(r"\btools\b")
_THINKING = re.compile(r"</?think>|enable_thinking|reasoning_content")


def capabilities(meta: dict[str, Any]) -> list[str]:
    """What a model can do, in the words of Ollama's `capabilities`: `completion` or
    `embedding`, then `tools` and `thinking` when its chat templates handle them."""
    what = kind(meta)
    if what != "chat":
        return ["embedding"] if what == "embedding" else []
    templates = " ".join(
        str(v) for k, v in meta.items() if k.startswith("tokenizer.chat_template") and v
    )
    return [
        "completion",
        *(["tools"] if _TOOLS.search(templates) else []),
        *(["thinking"] if _THINKING.search(templates) else []),
    ]


def describe(meta: dict[str, Any]) -> dict[str, Any]:
    """What it is, in the fields a model's details have: its architecture (family), parameters
    (8B), quantization, what it's for and what it can do, and whether the llama.cpp JIG pins
    loads it (`loads`): a projector or an adapter is loaded with a model, not as one; and whether
    it's an image or video model's file (`image`), which llama.cpp never loads."""
    file_type = meta.get("general.file_type")
    family, what = str(meta.get("general.architecture") or ""), kind(meta)
    return {
        "family": family,
        "parameters": str(meta.get("general.size_label") or ""),
        "quantization": FILE_TYPES.get(file_type, "") if isinstance(file_type, int) else "",
        "kind": what,
        "capabilities": capabilities(meta),
        "loads": what in ("projector", "adapter") or architectures.loads(family),
        "image": architectures.image(family),
    }


def quantization(name: str) -> str:
    """The quantization a file's name says (Qwen3-8B-Q4_K_M.gguf: Q4_K_M), "" when it says none."""
    m = re.search(
        r"(?<![A-Za-z0-9])(I?Q\d(?:_[A-Z0-9]+)*|BF16|F16|F32|MXFP4(?:_MOE)?|TQ\d_\d)(?![A-Za-z0-9])",
        name,
        re.I,
    )
    return m[1].upper() if m else ""


def model_name(file: str) -> str:
    """The model a file is, or a part of: its name without `.gguf` or the split's suffix."""
    base = file.rsplit("/", 1)[-1]
    m = SHARD.search(base)
    return (
        base[: m.start()]
        if m
        else base[: -len(".gguf")]
        if base.lower().endswith(".gguf")
        else base
    )


# What a model's projector is named after its name, as the store saves it beside the model.
PROJECTOR = ".mmproj.gguf"


def is_projector(file: str) -> bool:
    return "mmproj" in file.rsplit("/", 1)[-1].lower()
