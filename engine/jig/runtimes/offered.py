"""The model settings offered (docs/ai/models/model-settings.md), from the pinned build's flags:
each with its name, what it does, llama.cpp's default and the values it takes, and how a value
given is checked. `settings.py` makes them a worker's flags and keeps them."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from ..messages import Message, Said, msg

# llama.cpp's KV cache types: the common ones, and every one the build takes.
CACHE_TYPES = ("f16", "q8_0", "q4_0")
ALL_CACHE_TYPES = ("f32", "f16", "bf16", "q8_0", "q4_0", "q4_1", "iq4_nl", "q5_0", "q5_1")


# The choices' names, as the form shows them; a value not here is shown as it is (f16, q8_0).
LABELS = {
    "auto": msg("Auto"),
    "all": msg("All"),
    "on": msg("On"),
    "off": msg("Off"),
    "layer": msg("By Layer"),
    "row": msg("By Row"),
    "tensor": msg("By Tensor"),
    "linear": msg("Linear"),
    "yarn": "YaRN",
    "mmap": msg("Memory-Mapped"),
    "mlock": msg("Read In and Locked"),
    "mmap+mlock": msg("Memory-Mapped and Locked"),
    "dio": msg("Direct I/O"),
}
# `none` says something else in each.
NONE = {"split_mode": msg("One GPU"), "load_mode": msg("Read In"), "rope_scaling": msg("None")}


class SettingError(Said, ValueError):
    pass


@dataclass(frozen=True)
class Setting:
    """One setting. `kind` is how its value is written: `choice` (one of `choices`), `int`,
    `layers` (an int, or one of `choices` as words: auto, all), `number`, `switch`, `text`,
    `file` (a path), `model` (another of JIG's chat models) or `adapters` (a list of
    `{model, scale}`). `default` is llama.cpp's, None when it has none to show (Auto).
    `applies` names what a model needs for it: `experts`, `gpus` (more than one) or `draft` (a
    draft model set)."""

    id: str
    label: str
    kind: str
    description: str
    default: Any = None
    choices: tuple[str, ...] = ()
    advanced: bool = False
    applies: str = ""
    least: float | None = 0

    def describe(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "kind": self.kind,
            "description": self.description,
            "default": self.default,
            "choices": [
                {
                    "value": c,
                    "label": NONE.get(self.id, msg("None")) if c == "none" else LABELS.get(c, c),
                }
                for c in self.choices
            ],
            "advanced": self.advanced,
        }

    def check(self, value: Any, models: Callable[[], Mapping[str, str]]) -> Any:
        """`value` as it's saved, or a SettingError saying why it can't be. `models` is JIG's
        models by name, with what each is for."""
        what = Message(self.label)
        if self.kind == "choice":
            if value not in self.choices:
                raise SettingError(
                    "{setting} is one of {choices}", setting=what, choices=", ".join(self.choices)
                )
            return value
        if self.kind == "layers" and value in self.choices:
            return value
        if self.kind in ("int", "layers"):
            if isinstance(value, bool) or not isinstance(value, int):
                if self.choices:
                    raise SettingError(
                        "{setting} is {choices} or a whole number",
                        setting=what,
                        choices=", ".join(self.choices),
                    )
                raise SettingError("{setting} is a whole number", setting=what)
            if self.least is not None and value < self.least:
                raise SettingError(
                    "{setting} is at least {least}", setting=what, least=f"{self.least:g}"
                )
            return value
        if self.kind == "number":
            if isinstance(value, bool) or not isinstance(value, int | float):
                raise SettingError("{setting} is a number", setting=what)
            if self.least is not None and value < self.least:
                raise SettingError(
                    "{setting} is at least {least}", setting=what, least=f"{self.least:g}"
                )
            return value
        if self.kind == "switch":
            if not isinstance(value, bool):
                raise SettingError("{setting} is true or false", setting=what)
            return value
        if self.kind in ("text", "file"):
            if not isinstance(value, str) or not value.strip():
                raise SettingError("{setting} is text", setting=what)
            return value.strip()
        if self.kind == "model":
            return _model(what, value, models(), "chat")
        if self.kind == "adapters":
            if not isinstance(value, list):
                raise SettingError(
                    "{setting} is a list of adapters, each a model and a scale", setting=what
                )
            out = []
            for a in value:
                if not isinstance(a, dict) or "model" not in a:
                    raise SettingError(
                        "{setting} is a list of adapters, each a model and a scale", setting=what
                    )
                scale = a.get("scale", 1.0)
                if isinstance(scale, bool) or not isinstance(scale, int | float):
                    raise SettingError("{setting}: an adapter's scale is a number", setting=what)
                out.append({"model": _model(what, a["model"], models(), "adapter"), "scale": scale})
            return out
        raise SettingError("{setting} can't be set", setting=what)  # pragma: no cover


def _model(what: Message, value: Any, models: Mapping[str, str], kind: str) -> str:
    name = value.removeprefix("jig:") if isinstance(value, str) else ""
    if name not in models:
        raise SettingError(
            "{setting} is one of JIG's models, and there's none named {value}",
            setting=what,
            value=repr(value),
        )
    if models[name] != kind:
        if kind == "chat":
            raise SettingError("{setting} is a chat model", setting=what)
        raise SettingError("{setting} is an adapter", setting=what)
    return name


AUTO = ("auto", "all")

SETTINGS: tuple[Setting, ...] = (
    Setting(
        "gpu_layers",
        msg("GPU Layers"),
        "layers",
        msg(
            "How many of its layers go on the GPU: Auto, as many as fit, All, or a number; the "
            "rest run on the CPU"
        ),
        "auto",
        AUTO,
    ),
    Setting(
        "cpu_experts",
        msg("Experts on the CPU"),
        "layers",
        msg(
            "The experts in its first so many layers kept in system memory, so a model bigger than "
            "the GPU runs with its attention there; All for every layer"
        ),
        0,
        ("all",),
        applies="experts",
    ),
    Setting(
        "flash_attention",
        msg("Flash Attention"),
        "choice",
        msg("Less memory and faster where the GPU has it"),
        "auto",
        ("auto", "on", "off"),
    ),
    Setting(
        "cache_type",
        msg("KV Cache Type"),
        "choice",
        msg(
            "The context's precision: q8_0 takes half the memory of f16 and is close to the same, "
            "q4_0 a quarter and worse"
        ),
        "f16",
        CACHE_TYPES,
    ),
    Setting(
        "threads",
        msg("Threads"),
        "int",
        msg("CPU threads for writing its reply"),
        least=1,
    ),
    Setting(
        "draft_model",
        msg("Draft Model"),
        "model",
        msg(
            "Another of JIG's models, small and of the same family, that guesses ahead for this "
            "one to check, which is faster when it guesses well"
        ),
    ),
    Setting(
        "draft_gpu_layers",
        msg("Draft GPU Layers"),
        "layers",
        msg("How many of the draft model's layers go on the GPU"),
        "auto",
        AUTO,
        applies="draft",
    ),
    Setting(
        "draft_max",
        msg("Draft Tokens"),
        "int",
        msg("The most tokens the draft model guesses at once"),
        3,
        applies="draft",
        least=1,
    ),
    Setting(
        "draft_min",
        msg("Draft Tokens at Least"),
        "int",
        msg("The fewest tokens it guesses before they're checked"),
        0,
        applies="draft",
    ),
    Setting(
        "reasoning_budget",
        msg("Reasoning Budget"),
        "int",
        msg("The most tokens it thinks before answering; unlimited unless set"),
    ),
    Setting(
        "adapters",
        msg("Adapters"),
        "adapters",
        msg("Adapters (LoRAs) among JIG's models, each with its strength"),
        [],
    ),
    # Advanced.
    Setting(
        "cache_type_k",
        msg("KV Cache Type (Keys)"),
        "choice",
        msg("The keys' precision, in place of KV Cache Type's"),
        choices=ALL_CACHE_TYPES,
        advanced=True,
    ),
    Setting(
        "cache_type_v",
        msg("KV Cache Type (Values)"),
        "choice",
        msg("The values' precision, in place of KV Cache Type's"),
        choices=ALL_CACHE_TYPES,
        advanced=True,
    ),
    Setting(
        "threads_batch",
        msg("Prompt Threads"),
        "int",
        msg("CPU threads for reading the prompt; as many as Threads unless set"),
        advanced=True,
        least=1,
    ),
    Setting(
        "split_mode",
        msg("Split Mode"),
        "choice",
        msg("How it's split across the GPUs: by layer, by row, by tensor, or on one GPU only"),
        "layer",
        ("layer", "row", "tensor", "none"),
        advanced=True,
        applies="gpus",
    ),
    Setting(
        "tensor_split",
        msg("Tensor Split"),
        "text",
        msg("Each GPU's share, in their order: 3,1 puts three quarters on the first"),
        advanced=True,
        applies="gpus",
    ),
    Setting(
        "main_gpu",
        msg("Main GPU"),
        "int",
        msg("The GPU it runs on with Split Mode none, or that holds the context with row"),
        0,
        advanced=True,
        applies="gpus",
    ),
    Setting(
        "context_on_cpu",
        msg("Context on the CPU"),
        "switch",
        msg("Keep the KV cache in system memory, leaving the GPU to the weights"),
        False,
        advanced=True,
    ),
    Setting(
        "batch_size",
        msg("Batch Size"),
        "int",
        msg("How much of a prompt is read at once; bigger is faster and takes more working memory"),
        2048,
        advanced=True,
        least=1,
    ),
    Setting(
        "ubatch_size",
        msg("Micro-Batch Size"),
        "int",
        msg("How much of a batch the GPU works on at once"),
        512,
        advanced=True,
        least=1,
    ),
    Setting(
        "load_mode",
        msg("Load Mode"),
        "choice",
        msg(
            "How its file is loaded: memory-mapped, read in, or locked in memory so the system "
            "never swaps it out"
        ),
        "auto",
        ("auto", "mmap", "none", "mlock", "mmap+mlock", "dio"),
        advanced=True,
    ),
    Setting(
        "rope_scaling",
        msg("RoPE Scaling"),
        "choice",
        msg("How its context is stretched past what it was trained for"),
        choices=("none", "linear", "yarn"),
        advanced=True,
    ),
    Setting(
        "rope_scale",
        msg("RoPE Scale"),
        "number",
        msg("How many times its context is stretched"),
        advanced=True,
    ),
    Setting(
        "rope_freq_base",
        msg("RoPE Frequency Base"),
        "number",
        msg("The base frequency, read from the model unless set"),
        advanced=True,
    ),
    Setting(
        "rope_freq_scale",
        msg("RoPE Frequency Scale"),
        "number",
        msg("Its context stretched by one over this"),
        advanced=True,
    ),
    Setting(
        "yarn_context",
        msg("YaRN Trained Context"),
        "int",
        msg("The context it was trained for, for YaRN; read from the model unless set"),
        advanced=True,
    ),
    Setting(
        "chat_template",
        msg("Chat Template"),
        "file",
        msg("A Jinja template of your own, for a model whose own is wrong"),
        advanced=True,
    ),
)

BY_ID = {s.id: s for s in SETTINGS}
