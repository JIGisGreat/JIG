"""The folders the engine writes to, made at start-up (`Paths.prepare`): each location, a folder
for each kind of model, and scratch space a crashed process left cleared."""

from __future__ import annotations

import shutil
import time
from pathlib import Path

from .paths import IMAGE_MODEL_KINDS, LANGUAGE_MODELS, Paths

STALE_TMP_SECONDS = 24 * 60 * 60


def prepare(paths: Paths) -> None:
    """Create the folders the engine writes to, and clear scratch space a crashed process left
    behind. ``files`` is the user's, so it's only created when used."""
    for d in (paths.config, paths.data, paths.cache, paths.tmp, paths.logs):
        d.mkdir(parents=True, exist_ok=True)
    _prepare_models(paths)
    # Another engine may share this cache, so only remove what's clearly stale.
    cutoff = time.time() - STALE_TMP_SECONDS
    for entry in paths.tmp.iterdir():
        try:
            if entry.stat().st_mtime < cutoff:
                shutil.rmtree(entry) if entry.is_dir() else entry.unlink()
        except OSError:
            pass


def _prepare_models(paths: Paths) -> None:
    """A folder for each kind of model, so files can be put in them, and the language models
    kept in `models/` itself before F2 Images moved into `llm/` with their settings and
    downloads. That's done once, as `llm/` is made, and moves only what llama.cpp left: a
    folder the user adds beside the kinds' later stays where it is."""
    earlier = (
        [e for e in paths.models.iterdir() if _language_model_leftover(e)]
        if paths.models.is_dir() and not paths.language_models.exists()
        else []
    )
    for kind in (LANGUAGE_MODELS, *IMAGE_MODEL_KINDS):
        (paths.models / kind).mkdir(parents=True, exist_ok=True)
    for entry in earlier:
        entry.rename(paths.language_models / entry.name)


# What llama.cpp's models kept in `models/` before F2 Images: their files, a download's parts and
# note, a file's record of where it came from, and their settings.
_LEFTOVER_SUFFIXES = (".gguf", ".part", ".download.json", ".origin.json")


def _language_model_leftover(entry: Path) -> bool:
    """A file language models left in `models/`, or a folder with one of their files in it."""
    if entry.name in (LANGUAGE_MODELS, *IMAGE_MODEL_KINDS):
        return False
    if entry.is_dir():
        return any(f.name.lower().endswith(_LEFTOVER_SUFFIXES) for f in entry.rglob("*"))
    return entry.name == "settings.json" or entry.name.lower().endswith(_LEFTOVER_SUFFIXES)
