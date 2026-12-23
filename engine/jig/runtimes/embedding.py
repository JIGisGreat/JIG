"""The embedding model JIG ships (docs/ai/models/runtime.md#the-embedding-model): nomic-embed-text
v1.5, a GGUF of 146 MB downloaded the first time it's needed, pinned as llama.cpp's build is, by its
repository's commit and its SHA-256. Its 768 dimensions don't change, so tables and vector
indexes made for it keep matching."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from . import hub, origins

NAME = "nomic-embed-text"
VALUE = f"jig:{NAME}"
REPO = "nomic-ai/nomic-embed-text-v1.5-GGUF"
REVISION = "0188c9bf409793f810680a5a431e7b899c46104c"
FILE = "nomic-embed-text-v1.5.Q8_0.gguf"
SIZE = 146_146_432
SHA256 = "3e24342164b3d94991ba9692fdc0dd08e3fd7362e0aacc396a9a5c54a544c3b7"
# Its model card's details, shipped with it: nothing is asked of the hub but the file.
CARD = {
    "licence": "apache-2.0",
    "base_model": "nomic-ai/nomic-embed-text-v1.5",
    "description": (
        "nomic-embed-text v1.5, a text embedding model of 137M parameters with a context of "
        "8,192 tokens, as a GGUF quantized to Q8_0: JIG's embedding model out of the box."
    ),
    "trigger_words": [],
}


def note(environ: Mapping[str, str]) -> dict[str, Any]:
    """Its download's note, from the hub `HF_ENDPOINT` sets (a mirror serves it too)."""
    src = hub.Source(hub=hub.hub_address(environ), repo=REPO, revision=REVISION)
    return {
        "name": NAME,
        "source": src.shown,
        "hub": True,
        "origin": {**origins.from_source(src), "card": CARD},
        "files": [
            {
                "file": f"{NAME}.gguf",
                "path": FILE,
                "url": src.file_url(FILE),
                "size": SIZE,
                "sha256": SHA256,
            }
        ],
    }
