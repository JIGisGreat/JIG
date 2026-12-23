"""The model architectures llama.cpp's pinned build loads and converts
(docs/ai/models/runtime.md#installed-from-preferences), both from its source by
scripts/llama-architectures.py, so a model it can't run or convert is said to be before it's
downloaded or loaded:

- `architectures.json`, what the build loads: a GGUF file's `general.architecture`;
- `converter-architectures.json`, what its converter makes a GGUF file of: the name a model's
  `config.json` gives in `architectures` (`Qwen3ForCausalLM`), language models, each with the
  architecture of its GGUF file, vision models whose projector it converts, and those whose
  language model it converts by their own name, not their text config's
  (docs/ai/models/converting.md)."""

from __future__ import annotations

import json
from pathlib import Path

_HERE = Path(__file__).parent
_LOADED = json.loads((_HERE / "architectures.json").read_text())
_CONVERTED = json.loads((_HERE / "converter-architectures.json").read_text())
ARCHITECTURES: frozenset[str] = frozenset(_LOADED["architectures"])
# The builds they're from, which a test checks are `builds.BUILD`.
LOADED_BUILD: str = _LOADED["build"]
CONVERTED_BUILD: str = _CONVERTED["build"]
# Each with the architecture its GGUF file says, as the converter's class for it sets it.
CONVERTED: dict[str, str] = _CONVERTED["text"]
PROJECTORS: frozenset[str] = frozenset(_CONVERTED["projectors"])
OWN_NAMED: frozenset[str] = frozenset(_CONVERTED["own_named"])

# Image and video models that come as GGUF files too (city96's, for ComfyUI), which llama.cpp
# never loads, so they aren't said to be waiting on a newer build.
IMAGE_ARCHITECTURES = frozenset(
    {"flux", "sd1", "sdxl", "sd3", "aura", "hidream", "cosmos", "ltxv", "hyvid", "wan"}
    | {"lumina2", "qwen_image"}
)


def loads(architecture: str) -> bool:
    """Whether the pinned build loads a model of `architecture`; one not given isn't doubted."""
    return not architecture or architecture in ARCHITECTURES


def image(architecture: str) -> bool:
    """Whether `architecture` is an image or video model's, which llama.cpp doesn't load."""
    return not loads(architecture) and architecture in IMAGE_ARCHITECTURES


def converts(architecture: str) -> bool:
    """Whether the converter makes a GGUF file of a model whose `config.json` names
    `architecture`."""
    return architecture in CONVERTED


def converted_to(architecture: str) -> str:
    """The architecture of the GGUF file the converter makes of a model whose `config.json` names
    `architecture` (`Qwen3ForCausalLM`: `qwen3`), "" when it doesn't convert it."""
    return CONVERTED.get(architecture, "")


def projects(architecture: str) -> bool:
    """Whether it makes a GGUF file of the projector of a vision model named `architecture`."""
    return architecture in PROJECTORS
