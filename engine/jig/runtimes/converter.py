"""llama.cpp's converter (docs/ai/models/converting.md): its own scripts, from the
pinned release's source (`builds.SOURCE`), which make a GGUF file of a language model in
safetensors, and of a vision model's projector or a LoRA adapter. They're kept beside the build,
in its `convert/` folder, so they're installed and updated with it, and run in the image
runtime's Python, which has the packages they use.

The models they convert are in `architectures.py`."""

from __future__ import annotations

import tarfile
from pathlib import Path

FOLDER = "convert"
# What's kept of the source: the scripts, the package of models they import, their own copy of
# the `gguf` package, and the licence.
KEEP = ("convert_hf_to_gguf.py", "convert_lora_to_gguf.py", "conversion", "gguf-py", "LICENSE")
SCRIPT = "convert_hf_to_gguf.py"
LORA_SCRIPT = "convert_lora_to_gguf.py"


def unpack(archive: Path, into: Path) -> None:
    """What's kept of the source `archive` (`KEEP`, in the one folder at its top) into the folder
    `convert/` in `into`, by tar's `data` rules: nothing outside it. A ValueError says what's
    wrong with it; a damaged archive raises tarfile's or EOFError."""
    out = into / FOLDER
    with tarfile.open(archive) as tar:
        members = tar.getmembers()
        tops = {m.name.split("/", 1)[0] for m in members}
        if len(tops) != 1:
            raise ValueError("The source isn't in one folder")
        top = tops.pop()
        kept = []
        for m in members:
            parts = m.name.split("/", 2)
            if len(parts) > 1 and parts[1] in KEEP:
                m.name = m.name[len(top) + 1 :]
                kept.append(m)
        if not any(m.name == SCRIPT for m in kept):
            raise ValueError(f"The source has no {SCRIPT}")
        try:
            tar.extractall(out, members=kept, filter="data")
        except tarfile.FilterError as e:
            raise ValueError(f"The archive can't be extracted safely: {e}") from None


def installed(folder: Path) -> bool:
    """Whether the build in `folder` has the converter beside it."""
    return (folder / FOLDER / SCRIPT).is_file()
