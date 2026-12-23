"""Model settings (docs/ai/models/model-settings.md): everything llama.cpp lets a model be loaded
with, kept on the model in `models/llm/settings.json` by its name, so every call using it gets the
same and its worker never restarts because two callers asked differently.

`offered.py` is the table of them; only the settings changed are saved, and `args` makes them
the worker's flags. What JIG sets itself (the file, host, port, key, context) isn't among them."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from .offered import BY_ID, SETTINGS, Setting, SettingError

__all__ = ["BY_ID", "SETTINGS", "Setting", "SettingError", "Store", "applies", "args", "together"]

FILE = "settings.json"

# The cache types llama.cpp keeps unquantized; any other in the V cache needs Flash Attention.
UNQUANTIZED = ("f32", "f16", "bf16")


def applies(s: Setting, experts: bool, gpus: int, values: Mapping[str, Any]) -> bool:
    """Whether `s` applies to a model with experts or not, on a machine with `gpus` GPUs, with
    its `values`."""
    return {
        "experts": experts,
        "gpus": gpus > 1,
        "draft": bool(values.get("draft_model")),
    }.get(s.applies, True)


def together(values: Mapping[str, Any]) -> None:
    """A SettingError when `values` can't go together, which llama.cpp would refuse to start
    with."""
    v = values.get("cache_type_v") or values.get("cache_type")
    if values.get("flash_attention") == "off" and v and v not in UNQUANTIZED:
        raise SettingError(
            "A {kind} cache needs Flash Attention: set it to Auto or On, or the cache to f16",
            kind=v,
        )


def args(values: Mapping[str, Any], path: Callable[[str], Path]) -> list[str]:
    """The worker's flags for a model's `values`; `path` finds one of JIG's models' files by
    name (a draft model, an adapter), raising when there's none."""
    out: list[str] = []
    v = values.get

    def flag(name: str, value: Any) -> None:
        out.extend([name, str(value)])

    if "gpu_layers" in values:
        flag("--n-gpu-layers", v("gpu_layers"))
    if v("cpu_experts") == "all":
        out.append("--cpu-moe")
    elif v("cpu_experts"):
        flag("--n-cpu-moe", v("cpu_experts"))
    if "flash_attention" in values:
        flag("--flash-attn", v("flash_attention"))
    k = v("cache_type_k") or v("cache_type")
    val = v("cache_type_v") or v("cache_type")
    if k:
        flag("--cache-type-k", k)
    if val:
        flag("--cache-type-v", val)
    for key, name in (
        ("threads", "--threads"),
        ("threads_batch", "--threads-batch"),
        ("reasoning_budget", "--reasoning-budget"),
        ("split_mode", "--split-mode"),
        ("tensor_split", "--tensor-split"),
        ("main_gpu", "--main-gpu"),
        ("batch_size", "--batch-size"),
        ("ubatch_size", "--ubatch-size"),
        ("load_mode", "--load-mode"),
        ("rope_scaling", "--rope-scaling"),
        ("rope_scale", "--rope-scale"),
        ("rope_freq_base", "--rope-freq-base"),
        ("rope_freq_scale", "--rope-freq-scale"),
        ("yarn_context", "--yarn-orig-ctx"),
        ("chat_template", "--chat-template-file"),
    ):
        if key in values:
            flag(name, v(key))
    if v("context_on_cpu"):
        out.append("--no-kv-offload")
    if draft := values.get("draft_model"):
        flag("--model-draft", path(draft))
        for key, name in (
            ("draft_gpu_layers", "--gpu-layers-draft"),
            ("draft_max", "--spec-draft-n-max"),
            ("draft_min", "--spec-draft-n-min"),
        ):
            if key in values:
                flag(name, v(key))
    if adapters := values.get("adapters"):
        flag("--lora-scaled", ",".join(f"{path(a['model'])}:{a['scale']}" for a in adapters))
    return out


class Store:
    """The settings of every model, in `<models>/settings.json` by model name, read once."""

    def __init__(self, folder: Path):
        self.file = folder / FILE
        self._all: dict[str, dict[str, Any]] | None = None

    def _read(self) -> dict[str, dict[str, Any]]:
        if self._all is None:
            try:
                got = json.loads(self.file.read_text())
            except (OSError, ValueError):
                got = {}
            self._all = {
                k: {i: x for i, x in v.items() if i in BY_ID}
                for k, v in (got.items() if isinstance(got, dict) else ())
                if isinstance(v, dict)
            }
        return self._all

    def get(self, model: str) -> dict[str, Any]:
        return dict(self._read().get(model, {}))

    def set(self, model: str, values: Mapping[str, Any]) -> None:
        """Keep `values` as `model`'s, none forgetting it; the file is gone once none has any."""
        everything = self._read()
        if dict(values) == everything.get(model, {}):
            return
        if values:
            everything[model] = dict(values)
        else:
            everything.pop(model, None)
        if not everything:
            self.file.unlink(missing_ok=True)
            return
        self.file.parent.mkdir(parents=True, exist_ok=True)
        part = self.file.with_name(FILE + ".part")
        part.write_text(json.dumps(everything, indent=2) + "\n")
        part.replace(self.file)
