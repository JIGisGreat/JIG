"""Converting a LoRA adapter (docs/ai/models/converting.md#lora-adapters): a PEFT adapter's folder,
its `adapter_config.json` and `adapter_model.safetensors`, made a GGUF adapter by llama.cpp's
`convert_lora_to_gguf.py`, against its base model's `config.json` alone (not its weights), for a
model's Adapters setting (docs/ai/models/model-settings.md). It runs as the converter does
(`converting.py`); the store's operation (`operations/converting.py`) finds the base's config."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from . import converter, converting, gguf
from .converting import ConvertError

CONFIG = "adapter_config.json"
WEIGHTS = "adapter_model.safetensors"
# What the LoRA converter writes, none quantized by llama-quantize.
TYPES = ("F32", "F16", "BF16", "Q8_0")
DEFAULT = "F16"
# A repository on a hub, as an adapter's `base_model_name_or_path` names one (`Qwen/Qwen3-8B`).
REPOSITORY = re.compile(r"[\w.-]+/[\w.-]+")


def is_adapter(folder: Path) -> bool:
    return (folder / CONFIG).is_file()


def kind(name: str) -> converting.Quantization:
    """What an adapter is made, `name` in any case, F16 when empty; a ConvertError when the LoRA
    converter doesn't write it."""
    want = name.strip().upper() or DEFAULT
    if want not in TYPES:
        raise ConvertError(
            "A LoRA adapter is made {types}: there's no {name} for one",
            types=", ".join(TYPES),
            name=name.strip(),
        )
    return converting.QUANTIZATIONS[want]


def base_of(folder: Path) -> str:
    """The base model a PEFT adapter's folder's config names ("" when none), once it's checked
    that it's a LoRA with its weights in safetensors; a ConvertError says what's wrong."""
    try:
        config = json.loads((folder / CONFIG).read_text())
    except (OSError, ValueError) as e:
        raise ConvertError(
            "{folder}'s {file} can't be read: {error}", folder=folder.name, file=CONFIG, error=e
        ) from e
    base = checked(config, folder.name)
    if not (folder / WEIGHTS).is_file():
        raise ConvertError("{folder} has no {file}", folder=folder.name, file=WEIGHTS)
    return base


def checked(config: object, folder: str) -> str:
    """The base model a PEFT adapter's config names (`base_model_name_or_path`, "" when none),
    once it's checked that it's a LoRA with its alpha."""
    if not isinstance(config, dict):
        raise ConvertError("{folder}'s {file} isn't an adapter's", folder=folder, file=CONFIG)
    peft = str(config.get("peft_type") or "")
    if peft.upper() != "LORA":
        raise ConvertError(
            "{folder} is an adapter of the kind {kind}: llama.cpp's converter converts LoRA "
            "adapters",
            folder=folder,
            kind=peft or "PEFT",
        )
    alpha = config.get("lora_alpha")
    if not isinstance(alpha, (int, float)) or isinstance(alpha, bool):
        raise ConvertError("{folder}'s {file} has no lora_alpha", folder=folder, file=CONFIG)
    base = config.get("base_model_name_or_path")
    return base.strip() if isinstance(base, str) else ""


def on_hub(base: str) -> str:
    """`base`, once it's checked that it names a repository on a hub, as its config is read."""
    if not REPOSITORY.fullmatch(base) or ".." in base:
        raise ConvertError(
            "Its base model, {base}, isn't a repository on a hub: give the base model's folder",
            base=base or "unnamed",
        )
    return base


def base_folder(config: dict[str, Any], into: Path) -> Path:
    """A folder in `into` with the base model's `config.json` alone, as the LoRA converter reads
    it, once it's checked that the converter converts that model."""
    converting.checked(converting.text_named(config))
    into.mkdir(parents=True, exist_ok=True)
    (into / "config.json").write_text(json.dumps(config))
    return into


async def convert(
    programs: converting.Programs,
    folder: Path,
    base: Path,
    out: Path,
    kind: converting.Quantization,
    environ: Mapping[str, str],
    tmp: Path,
    on_progress: converting.Progress,
) -> None:
    """Make the LoRA adapter in `folder` a GGUF adapter at `out` of `kind`, against the base
    model's config in `base`; nothing's left at `out` but the whole file."""
    args = ["--base", str(base), "--outfile", str(out), "--outtype", kind.name.lower()]
    try:
        await converting.run_converter(
            programs, converter.LORA_SCRIPT, [*args, str(folder)], environ, tmp, on_progress
        )
        if gguf.kind(await converting.checked_file(out)) != "adapter":
            raise ConvertError("The converter's file isn't an adapter")
    except BaseException:
        out.unlink(missing_ok=True)
        raise
