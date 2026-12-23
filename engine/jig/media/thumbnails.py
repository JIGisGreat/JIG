"""A video's thumbnail (docs/editors/file-browser/previews.md#videos): one frame, a tenth of the way
in so it's past a fade from black, drawn by FFmpeg as a JPEG `size` pixels on its longer side,
turned as the file says. Not kept: the editor puts the file's time and size in the address and the
browser keeps it, as a PDF's page is.

A strip's frames, the Video Sequencer's thumbnails (docs/editors/sequencer.md#thumbnails), are
drawn the same way at the times asked for, and kept in the cache's `frames/` as peaks are, named
by the file with its size and time, the time in it and the size."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .. import references
from .peaks import Peaks
from .reading import input_path

# The sizes asked for are clamped to these, in pixels on the longer side.
SMALLEST, LARGEST = 16, 1024


def moment(duration: float) -> float:
    """Where the frame is taken, in seconds: a tenth of the way in, and at most a minute."""
    return round(min(max(duration, 0.0) / 10, 60.0), 3)


def argv(ffmpeg: str, path: Path, out: Path, at: float, size: int) -> list[str]:
    """FFmpeg's command for the frame at `at` seconds, its longer side at most `size`, never
    made larger than it is."""
    size = max(SMALLEST, min(int(size), LARGEST))
    wide = f"if(gte(iw\\,ih)\\,min({size}\\,iw)\\,-2)"
    tall = f"if(gte(iw\\,ih)\\,-2\\,min({size}\\,ih))"
    return [
        ffmpeg,
        "-v",
        "error",
        "-nostdin",
        "-y",
        "-ss",
        f"{at:g}",
        "-i",
        input_path(path),
        "-map",
        "0:V:0",
        "-frames:v",
        "1",
        "-vf",
        f"scale=iw*sar:ih,setsar=1,scale={wide}:{tall},format=yuvj420p",
        "-q:v",
        "4",
        "-f",
        "image2",
        "-c:v",
        "mjpeg",
        str(out),
    ]


def frame_id(path: Path, at: float, size: int) -> str:
    """A frame's name: its file's path, size and time, the time in it and its size."""
    stat = os.stat(path)
    key = {
        "frame": str(path),
        "size": stat.st_size,
        "time": stat.st_mtime_ns,
        "at": round(at, 3),
        "pixels": size,
    }
    return references.content_id(json.dumps(key, sort_keys=True).encode())


class Frames(Peaks):
    """The cache's frames, `<id>.jpg`, and those being drawn, by id."""

    SUFFIX = ".jpg"
