"""What a model costs to run (docs/editors/agents.md#sidebar-n): the KV cache its context takes,
from the figures a GGUF file's header holds (as Ollama's /api/show gives them), where its memory
goes by its settings (`split`), and roughly how many tokens a chat sends
(docs/ai/models/replies-and-embeddings.md#context-length)."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

# Bytes per value of the KV cache by its type (`--cache-type-k`, `-v`): f16 is llama.cpp's
# default, and so Ollama's (OLLAMA_KV_CACHE_TYPE, set on its server, can make it q8_0 or q4_0,
# which isn't visible here); a quantized one keeps blocks of 32 values with their scale.
CACHE_BYTES = {"f32": 4, "f16": 2, "bf16": 2, "q8_0": 34 / 32, "q4_0": 18 / 32}
CACHE_BYTES |= {"q4_1": 20 / 32, "iq4_nl": 18 / 32, "q5_0": 22 / 32, "q5_1": 24 / 32}
# The micro-batch llama.cpp reads a prompt in, by default (Ollama's too): a sliding window's
# cache holds that many tokens past the window.
UBATCH = 512
# A runtime's working memory beside the weights and the KV cache (the compute graph), roughly.
OVERHEAD = 512 * 1024 * 1024


def kv_layers(info: dict[str, Any]) -> list[tuple[int, int, int]] | None:
    """Each layer's KV cache, from a model's metadata (Ollama's /api/show `model_info`, asked
    with `verbose`, which gives the per-layer lists, or a GGUF file's header): the keys' and the
    values' numbers it keeps per token, and the window it keeps them for, 0 for the whole
    context. Each layer keeps keys and values per KV head. Layers with no KV heads (linear
    attention, convolutions) keep none; sliding-window layers keep only their window, a fixed
    amount. None when the figures aren't there (an embedding model, or an architecture that
    doesn't give them)."""
    arch = info.get("general.architecture")
    if not arch:
        return None

    def get(name: str) -> Any:
        return info.get(f"{arch}.{name}")

    layers = int(get("block_count") or 0)
    heads = get("attention.head_count")
    head_count = heads[0] if isinstance(heads, list) else heads
    if not layers or not head_count:
        return None
    kv_heads = get("attention.head_count_kv")
    if isinstance(kv_heads, list):
        per_layer = [int(h or 0) for h in kv_heads]
    else:
        per_layer = [int(kv_heads or head_count)] * layers
        # Hybrid models that only say how often a layer has full attention.
        if every := get("full_attention_interval"):
            per_layer = [h if (i + 1) % int(every) == 0 else 0 for i, h in enumerate(per_layer)]
    embed = get("embedding_length")
    key = int(get("attention.key_length") or (embed // head_count if embed else 0))
    value = int(get("attention.value_length") or key)
    if not key:
        return None
    window = int(get("attention.sliding_window") or 0)
    pattern = get("attention.sliding_window_pattern")
    sliding = pattern if isinstance(pattern, list) else [False] * len(per_layer)
    key_swa = int(get("attention.key_length_swa") or key)
    value_swa = int(get("attention.value_length_swa") or value)
    out: list[tuple[int, int, int]] = []
    for i, h in enumerate(per_layer):
        if window and i < len(sliding) and sliding[i]:
            out.append((h * key_swa, h * value_swa, window))
        else:
            out.append((h * key, h * value, 0))
    return out


def kv_cache(
    info: dict[str, Any],
    keys: str = "f16",
    values: str = "f16",
    which: Callable[[int], bool] | None = None,
    ubatch: int = UBATCH,
) -> tuple[int, int] | None:
    """What the KV cache takes (`kv_layers`), its keys and values at their types: bytes for each
    token of context, and bytes that don't grow with it, a sliding window's with the `ubatch`
    past it; of only the layers `which` says when it's given. None without the figures."""
    layers = kv_layers(info)
    if layers is None:
        return None
    k, v = CACHE_BYTES.get(keys, 2), CACHE_BYTES.get(values, 2)
    per_token = fixed = 0.0
    for i, (key, value, window) in enumerate(layers):
        if which is None or which(i):
            if window:
                fixed += (key * k + value * v) * (window + ubatch)
            else:
                per_token += key * k + value * v
    return round(per_token), round(fixed)


@dataclass(frozen=True)
class Split:
    """Where a loaded model's memory goes (docs/ai/models/model-settings.md): its weights and
    KV cache on the GPU (`kv` as `kv_cache` gives it, None when it isn't known), and what's kept
    in system memory. Ollama's models are all on the GPU as far as JIG can tell."""

    gpu: int
    kv: tuple[int, int] | None
    cpu: int = 0
    cpu_kv: tuple[int, int] = (0, 0)
    # The cache's type, its keys' and its values' when they differ (`q8_0/q4_0`).
    kv_type: str = "f16"

    @property
    def whole_kv(self) -> tuple[int, int] | None:
        """The KV cache wherever it's kept."""
        return (self.kv[0] + self.cpu_kv[0], self.kv[1] + self.cpu_kv[1]) if self.kv else None


def split(info: dict[str, Any], size: int, values: Mapping[str, Any]) -> Split:
    """Where one of JIG's models' memory goes, loaded with its settings' `values`: its files'
    `size` shared out as its tensors are (`gguf.weights`), as llama.cpp places them. The token
    embeddings stay on the CPU; GPU Layers puts the last so many layers on the GPU, the output
    first (Auto counted as all); Experts on the CPU keeps the first so many layers' experts
    back; each layer's KV cache is where the layer is, unless Context on the CPU keeps it all
    there; a sliding window's holds Micro-Batch Size past it. Without the tensors' sizes, the
    weights are shared by layers."""
    arch = info.get("general.architecture")
    n = int(info.get(f"{arch}.block_count") or 0)
    layers = values.get("gpu_layers", "auto")
    on = n + 1 if layers in ("auto", "all") else max(0, int(layers))
    start = n + 1 - on  # the first layer on the GPU; layer n is the output

    def gpu(i: int) -> bool:
        return on > 0 and min(i, n) >= start

    experts = values.get("cpu_experts") or 0
    experts = n if experts == "all" else int(experts)
    w = info.get("gguf.weights")
    total = w and w["input"] + w["output"] + sum(w["layers"]) + sum(w["experts"])
    if w and total:
        here = (w["output"] + (w["input"] if w["tied"] else 0)) if gpu(n) else 0
        here += sum(b for i, b in enumerate(w["layers"]) if gpu(i))
        here += sum(b for i, b in enumerate(w["experts"]) if gpu(i) and i >= experts)
        on_gpu = round(size * here / total)
        copied = round(size * w["input"] / total) if w["tied"] and gpu(n) else 0
    else:
        on_gpu, copied = (size * min(on, n + 1) // (n + 1) if n else size), 0
    k = values.get("cache_type_k") or values.get("cache_type") or "f16"
    v = values.get("cache_type_v") or values.get("cache_type") or "f16"
    offload = not values.get("context_on_cpu")
    ubatch = int(values.get("ubatch_size") or UBATCH)
    kv = kv_cache(info, k, v, lambda i: offload and gpu(i), ubatch)
    cpu_kv = kv_cache(info, k, v, lambda i: not (offload and gpu(i)), ubatch)
    return Split(on_gpu, kv, size + copied - on_gpu, cpu_kv or (0, 0), k if k == v else f"{k}/{v}")


def in_ram(s: Split, context: int, gpu: bool) -> int:
    """What of a model split as `s` and loaded with `context` is kept in system memory: what its
    settings keep on the CPU, and all of it, with its working memory, when none is on a GPU."""
    if not gpu:
        per_token, fixed = s.whole_kv or (0, 0)
        return s.gpu + s.cpu + per_token * context + fixed + OVERHEAD
    per_token, fixed = s.cpu_kv
    return s.cpu + per_token * context + fixed


def context_length(info: dict[str, Any]) -> int | None:
    """The context a model was trained for, from its metadata."""
    arch = info.get("general.architecture")
    n = info.get(f"{arch}.context_length") if arch else None
    return int(n) if n else None


# The least context a model is counted as running with, when its trained one is longer.
LEAST_CONTEXT = 4096


# Other programs limit a model when they cost it more than a tenth of the context it would have
# with the GPU to itself, its whole context, or room for its weights.
LIMITED = 0.9


def fit(
    s: Split,
    trained: int | None,
    gpus: list[dict[str, Any]],
    free: int = 0,
    ram: dict[str, int] | None = None,
    own_ram: int = 0,
) -> dict[str, Any] | None:
    """The largest context that fits beside a model split as `s` says
    (docs/editors/agents.md#sidebar-n): in the GPUs' memory, their total less what other
    programs use (`free` is what's in use but free for it: its own memory when it's loaded, and
    the models that could be unloaded for it, as loading by demand counts them), the weights,
    the sliding window and working memory, divided by the KV cache per token; and in system
    memory (`ram`, with `own_ram`, its own there when it's loaded), what's kept there. The less
    of the two, `limit` saying which; a model without a GPU, or with none of it on one, is
    counted in system memory alone (`on_cpu`). `alone` is the same with the GPU to itself, and
    `limited` says other programs make a difference that matters. None without the figures.
    With a GPU whose memory is the system's (`unified`, Apple's), the two are one pool."""
    if not s.kv or not s.whole_kv or not s.whole_kv[0] or not (gpus or ram):
        return None
    room = ram["available"] + own_ram if ram else None
    total = sum(g["total"] for g in gpus)
    others = max(0, sum(g["used"] for g in gpus) - free)
    one = unified(gpus)
    now = _fits(s, trained, total - others if gpus else None, room, one)
    alone = _fits(s, trained, total if gpus else None, room, one)
    return {**now, "alone": alone, "limited": _limited(now, alone)}


def unified(gpus: list[dict[str, Any]]) -> bool:
    """Whether the GPU's memory is the system's (Apple's chips), so the two are one pool."""
    return any(g.get("unified") for g in gpus)


def on_cpu(s: Split, gpu: int | None) -> bool:
    """Whether a model runs all on the CPU: there's no GPU, or its settings put none of it there."""
    return gpu is None or (not s.gpu and not (s.kv and any(s.kv)))


def _fits(
    s: Split, trained: int | None, gpu: int | None, ram: int | None, one: bool = False
) -> dict[str, Any]:
    """What fits (`fit`) in `gpu` bytes of the GPU, None without one, and `ram` bytes of system
    memory, None when it can't be read, its KV cache known. A part whose cache is all elsewhere
    limits no context once its weights fit. With `one` pool, all of it is counted in the GPU's
    room, which is the system's memory already."""
    assert s.kv is not None and s.whole_kv is not None
    cpu = on_cpu(s, gpu)
    # Each place: its room, the weights there, the cache there, and working memory.
    places: list[tuple[str, int, int, tuple[int, int], int]] = []
    if cpu:
        if ram is not None:
            places.append(("ram", ram, s.gpu + s.cpu, s.whole_kv, OVERHEAD))
    elif one:
        assert gpu is not None
        places.append(("gpu", gpu, s.gpu + s.cpu, s.whole_kv, OVERHEAD))
    else:
        assert gpu is not None
        places.append(("gpu", gpu, s.gpu, s.kv, OVERHEAD))
        if ram is not None:
            places.append(("ram", ram, s.cpu, s.cpu_kv, 0))
    budgets: dict[str, int] = {}
    contexts: dict[str, int] = {}
    for name, room, weights, (per_token, fixed), overhead in places:
        budget = room - weights - fixed - overhead
        budgets[name] = budget
        if per_token:
            contexts[name] = max(0, budget // per_token)
        elif budget < 0:
            contexts[name] = 0
    limit = min(contexts, key=lambda k: contexts[k]) if contexts else None
    context = contexts[limit] if limit else (trained or 0)
    return {
        "budget": max(0, next(iter(budgets.values()), 0)),
        "context": min(context, trained) if trained else context,
        "whole": bool(trained and context >= trained),
        "weights_fit": all(room >= w for _, room, w, _, _ in places),
        "on_cpu": cpu,
        "limit": limit,
    }


def _limited(now: dict[str, Any], alone: dict[str, Any]) -> bool:
    """Whether other programs cost a model what `LIMITED` says matters."""
    return (
        now.get("weights_fit") != alone.get("weights_fit")
        or now["whole"] != alone["whole"]
        or (now["context"] or 0) < (alone["context"] or 0) * LIMITED
    )


def need(s: Split, context: int | None) -> int:
    """The GPU memory a model takes loaded with `context` tokens: its weights, its KV cache and
    working memory there (its weights and working memory when its KV cache isn't known)."""
    return s.gpu + OVERHEAD + (s.kv[1] + s.kv[0] * context if s.kv and context else 0)


def place(
    s: Split,
    trained: int | None,
    gpus: list[dict[str, Any]],
    ram: dict[str, int] | None,
    free: int = 0,
) -> dict[str, Any]:
    """Whether a model runs on this machine before it's downloaded (docs/ai/models/model-store.md):
    `where` is `gpu` (it fits there, with `context`, the largest that does), `partly`
    (some of it on the CPU, slower), `cpu` (no GPU, or none of it on the GPU by its settings,
    with the context that fits in system memory) or `none` (it won't fit), counting it with
    `LEAST_CONTEXT` of context, or its trained context when that's less, and what's in use but
    could be unloaded for it (`free`) as free. When other programs make a difference that
    matters (`limited`), `alone` is where it would run with the GPU to itself."""
    used = sum(g["used"] for g in gpus)
    now = _place(s, trained, gpus, ram, max(0, used - free))
    alone = _place(s, trained, gpus, ram, 0)
    limited = now["where"] != alone["where"] or (now["where"] == "gpu" and _limited(now, alone))
    return {**now, "limited": limited, "alone": alone if limited else None}


def _place(
    s: Split,
    trained: int | None,
    gpus: list[dict[str, Any]],
    ram: dict[str, int] | None,
    others: int,
) -> dict[str, Any]:
    """`place`, with `others` bytes of the GPU taken by other programs. What's kept in system
    memory counts there, and the GPU's part on the GPU."""
    least = min(trained or LEAST_CONTEXT, LEAST_CONTEXT)
    kv = s.whole_kv
    whole = s.gpu + s.cpu + OVERHEAD + (kv[1] + kv[0] * least if kv else 0)
    free_gpu = max(0, sum(g["total"] for g in gpus) - others) if gpus else None
    free_ram = ram["available"] if ram else None
    one = unified(gpus)
    fits = _fits(s, trained, free_gpu, free_ram, one) if kv and kv[0] else None
    known = fits and (ram or not fits["on_cpu"])
    if fits and known and fits["context"] >= least and fits["weights_fit"]:
        where = "cpu" if fits["on_cpu"] else "gpu"
        return {"where": where, "context": fits["context"], "whole": fits["whole"]}
    if fits and fits["on_cpu"]:
        return {"where": "none" if ram else "unknown", "context": None, "whole": False}
    if gpus and kv is None and s.gpu + OVERHEAD <= (free_gpu or 0):
        return {"where": "gpu", "context": None, "whole": False}
    # What's past the GPU's room is in system memory, which with one pool is the same memory.
    either = (free_ram or 0) if one else (free_gpu or 0) + (free_ram or 0)
    if gpus and whole <= either:
        return {"where": "partly", "context": None, "whole": False}
    if not gpus and ram and whole <= ram["available"]:
        return {"where": "cpu", "context": None, "whole": False}
    return {"where": "none" if gpus or ram else "unknown", "context": None, "whole": False}


# What a picture in a message counts as: models differ (Gemma's 256 a picture, Qwen's thousands
# for a big one), so a figure near Claude's for a picture at the size it's sent, about 1,600.
PICTURE_TOKENS = 1500


def prompt_tokens(messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None) -> int:
    """Roughly the tokens a chat sends: its messages and tool calls and the tools' schemas, at
    about four characters a token for English and JSON alike, as Agent Size counts, and
    `PICTURE_TOKENS` a picture (docs/ai/models/replies-and-embeddings.md#context-length)."""
    chars = len(json.dumps(tools)) if tools else 0
    pictures = 0
    for m in messages:
        chars += len(str(m.get("content") or ""))
        if m.get("tool_calls"):
            chars += len(json.dumps(m["tool_calls"]))
        pictures += len(m.get("images") or [])
    return round(chars / 4) + pictures * PICTURE_TOKENS
