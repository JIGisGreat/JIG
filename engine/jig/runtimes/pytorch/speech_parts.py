"""Speech models told from their files before they're loaded: Transcribe Audio's Whisper as
transformers saves it (the openai/whisper-* repositories' `model.safetensors`,
docs/ai/models/sound-and-3d.md#transcribing), by its encoder's first convolution and its decoder's
token embedding, its size by its width and how many layers its encoder and decoder have; and Speak
Text's Phonon as Gradium saves it (docs/ai/models/sound-and-3d.md#speaking), by its text embedding,
its size by its width and layers; each as the worker names it (`serving/configs.py`)."""

from __future__ import annotations

import re
from typing import Any

from .serving.configs import PHONON, WHISPER

CONV = "encoder.conv1.weight"
EMBED = "decoder.embed_tokens.weight"
LAYER = re.compile(r"(?:model\.)?(encoder|decoder)\.layers\.(\d+)\.")
# Phonon's text embedding, as `serving/speaking.py`'s `EMBED`.
PHONON_EMBED = "flow_lm.condition_provider.conditioners.transcript_in_segment.embed.weight"
PHONON_LAYER = re.compile(r"flow_lm\.transformer\.layers\.(\d+)\.")
# A multilingual vocabulary: 99 languages' tokens, or large-v3's 100.
VOCABULARIES = {51865: "", 51866: " v3"}
FAMILY = "Whisper"


def speech_kind(tensors: dict[str, Any]) -> tuple[str | None, str]:
    """A speech model's kind and family; ("speech_models", "Whisper") for one of a size JIG
    doesn't name, (None, "") for none."""
    if (embed := tensors.get(PHONON_EMBED)) is not None:
        width = int(embed["shape"][1])
        layers = 1 + max((int(m[1]) for k in tensors if (m := PHONON_LAYER.match(k))), default=-1)
        size = PHONON.get((width, layers), {}).get("size", "")
        return "speech_models", f"Phonon {size}".strip()
    for prefix in ("model.", ""):
        conv, embed = tensors.get(prefix + CONV), tensors.get(prefix + EMBED)
        if conv is None or embed is None:
            continue
        vocab, width = (int(n) for n in embed["shape"])
        layers = {"encoder": 0, "decoder": 0}
        for k in tensors:
            if m := LAYER.match(k):
                layers[m[1]] = max(layers[m[1]], int(m[2]) + 1)
        size = WHISPER.get((width, layers["encoder"], layers["decoder"]), "")
        if size == "Large":
            size += VOCABULARIES.get(vocab, "")
        if vocab not in VOCABULARIES:
            size = f"{size} (English only)".strip()
        return "speech_models", f"{FAMILY} {size}".strip()
    return None, ""
