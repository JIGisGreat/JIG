"""Playing Media in the browser (docs/nodes/media/recipes.md#playing-media): a file the browser's
own `<video>` plays is sent as it is; anything else, and any recipe with steps, is encoded as a
proxy, as Blender's Video Sequencer makes proxies: H.264 with every frame a keyframe, so a seek
lands on its frame at once, at 25, 50, 75 or 100% of the size.

A proxy is kept in the cache's `proxies/`, named by what it's made from: the recipe, the size,
and each file it reads with its size and time, so a file that changes gets a new one. Showing
one sets its time; one nothing has shown for an hour is swept, as the cache's references are
(`references.Kept`)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .. import files, references
from .graph import Graph
from .recipes import leaves, with_step
from .references import canonical

# The sizes a proxy is made at, as Blender's proxies are: percent of the video's own.
SIZES = (25, 50, 75, 100)
# With no size given, the smallest at least this wide: sharp at a Preview's size.
FIT_WIDTH = 640

# What the browsers JIG supports all play (docs/nodes/media/recipes.md#playing-media): the container
# by FFprobe's name for it and the file's extension, since FFprobe names MP4 and QuickTime alike,
# and Matroska and WebM.
CONTAINERS = {"mov,mp4,m4a,3gp,3g2,mj2": {"mp4", "m4v", "mov", "m4a"}, "matroska,webm": {"webm"}}
SOUND_CONTAINERS = {
    "mp3": {"mp3"},
    "ogg": {"ogg", "oga", "opus"},
    "wav": {"wav"},
    "flac": {"flac"},
}
VIDEO = {"h264", "vp9", "av1"}
AUDIO = {"aac", "mp3", "opus", "vorbis", "flac"}
SOUND = AUDIO | {"pcm_s16le", "pcm_u8"}
# H.264 in 4:2:0 and 8 bits is what every browser decodes; VP9 and AV1 in 10 bits too.
PIXELS = {"yuv420p", "yuvj420p"}
DEEP_PIXELS = PIXELS | {"yuv420p10le"}
# The proxy's encode: every frame a keyframe, quickly, for decoding quickly.
QUALITY = 55.0
EXTRA = "-g 1 -bf 0"


def playable(path: Path, info: Mapping[str, Any]) -> bool:
    """Whether the browser's own `<video>` (or `<audio>`) plays this file, from FFprobe's
    container and codecs (`reading.summary`)."""
    ext = files.extension(path.name).lower()
    video, audio = info.get("video_codec") or "", info.get("audio_codec") or ""
    fmt = info.get("format") or ""
    if not video:
        return (
            bool(audio)
            and ext in SOUND_CONTAINERS.get(fmt, CONTAINERS.get(fmt, set()))
            and (audio in SOUND)
        )
    if ext not in CONTAINERS.get(fmt, set()) or video not in VIDEO:
        return False
    pixels = PIXELS if video == "h264" else DEEP_PIXELS
    return info.get("pixel_format") in pixels and (not audio or audio in AUDIO)


def size_for(width: int, size: int) -> int:
    """A proxy's size in percent: `size` when it's one of SIZES, else the smallest at least
    FIT_WIDTH wide (100 for a smaller video)."""
    if size in SIZES:
        return size
    return next((s for s in SIZES if width * s / 100 >= FIT_WIDTH), 100)


def proxy_recipe(recipe: dict[str, Any], width: int, size: int) -> dict[str, Any]:
    """The recipe a proxy encodes: `recipe`, scaled to `size` percent of `width`."""
    if size >= 100 or not width:
        return recipe
    scaled = max(2, round(width * size / 200) * 2)
    return with_step(recipe, {"op": "scale", "width": scaled, "height": 0})


def proxy_id(recipe: dict[str, Any], size: int) -> str:
    """A proxy's name: from the recipe, its size and each file it reads with its size and time,
    so a file changed since is a new proxy."""
    found = []
    for path in leaves(recipe):
        try:
            stat = os.stat(path)
        except OSError:
            found.append([path, 0, 0])
        else:
            found.append([path, stat.st_size, stat.st_mtime_ns])
    return references.content_id(canonical({"recipe": recipe, "files": found, "size": size}))


def shape(recipe: dict[str, Any], infos: Mapping[str, dict[str, Any]]) -> dict[str, Any]:
    """What a recipe gives, for a player: its length, size, frame rate, and whether it has
    video and sound."""
    part = Graph(infos, True, True).compile(recipe)
    return {
        "duration": round(part.duration, 3),
        "width": part.width if part.video else 0,
        "height": part.height if part.video else 0,
        "frame_rate": part.rate if part.video else 0,
        "video": part.video is not None,
        "audio": part.audio is not None,
    }


class Proxies(references.Kept):
    """The cache's proxies, `<id>.mp4`, or `<id>.m4a` for sound alone, and those being made,
    by id (`operations/proxies.py`)."""

    def __init__(self, folder: Path) -> None:
        super().__init__(folder)
        self.making: dict[str, Any] = {}

    def path(self, found: str, video: bool) -> Path:
        return self.folder / f"{found}.{'mp4' if video else 'm4a'}"

    def find(self, found: str, also: Any = ()) -> Path | None:
        if not references.ID.fullmatch(found):
            return None
        for ext in ("mp4", "m4a"):
            path = self.folder / f"{found}.{ext}"
            if path.is_file():
                return path
        return None

    def shown(self, found: str) -> Path | None:
        """A proxy's file, its time set to now since it's being shown; None when there's none."""
        path = self.find(found)
        if path is not None:
            self.touch(path)
        return path
