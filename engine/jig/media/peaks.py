"""A sound's waveform (docs/editors/sequencer.md#waveforms), as Blender's Video Sequencer
draws sound strips: FFmpeg reads a file's first sound once, mixed to one channel at 48 kHz, and
each hundredth of a second becomes its lowest and highest sample and its RMS, three bytes from
-127 to 127, read as it streams so nothing but the peaks is kept.

They're kept in the cache's `peaks/`, named by the file with its size and time, so a file that
changes gets new ones; one nothing has asked for in an hour is swept, as proxies are."""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import Awaitable, Callable
from pathlib import Path

import numpy as np

from .. import references
from .reading import input_path

# The sound's rate as it's read, and the peaks a second: each of 480 samples.
RATE = 48000
PER_SECOND = 100
BIN = RATE // PER_SECOND
# Full scale, as the peaks hold it.
FULL = 127


def argv(ffmpeg: str, path: Path) -> list[str]:
    """FFmpeg's command for the file's first sound as 16-bit samples on its standard output."""
    return [
        ffmpeg,
        "-v",
        "error",
        "-nostdin",
        "-i",
        input_path(path),
        "-map",
        "0:a:0",
        "-ac",
        "1",
        "-ar",
        str(RATE),
        "-f",
        "s16le",
        "-",
    ]


class Reading:
    """Samples as FFmpeg writes them, made peaks a bin at a time; what's left of a bin waits
    for the next piece."""

    def __init__(self) -> None:
        self._left = b""
        self._out: list[np.ndarray] = []

    def feed(self, data: bytes) -> None:
        data = self._left + data
        whole = len(data) // (2 * BIN) * (2 * BIN)
        self._left = data[whole:]
        if whole:
            self._out.append(_bins(np.frombuffer(data[:whole], dtype="<i2").reshape(-1, BIN)))

    def peaks(self) -> bytes:
        """Every bin's lowest, highest and RMS, the last one however short, in turn."""
        out = list(self._out)
        if len(self._left) >= 2:
            tail = np.frombuffer(self._left[: len(self._left) // 2 * 2], dtype="<i2")
            out.append(_bins(tail.reshape(1, -1)))
        return b"".join(a.tobytes() for a in out)


def _bins(samples: np.ndarray) -> np.ndarray:
    values = samples.astype(np.float32) / 32768.0
    low, high = values.min(axis=1), values.max(axis=1)
    rms = np.sqrt(np.mean(values * values, axis=1))
    out = np.stack([low, high, rms], axis=1) * FULL
    return np.clip(np.rint(out), -FULL, FULL).astype(np.int8)


def peaks_id(path: Path) -> str:
    """A file's peaks' name: its path, size and time, so a file changed since is new peaks."""
    stat = os.stat(path)
    key = {"peaks": str(path), "size": stat.st_size, "time": stat.st_mtime_ns, "per": PER_SECOND}
    return references.content_id(json.dumps(key, sort_keys=True).encode())


class Peaks(references.Kept):
    """The cache's peaks, `<id>.peaks`, and those being read, by id (`operations/proxies.py`);
    strips' frames (`thumbnails.Frames`) and the synth's WAVs (`operations/synth.py`) are kept
    the same way."""

    SUFFIX = ".peaks"

    def __init__(self, folder: Path) -> None:
        super().__init__(folder)
        self.making: dict[str, asyncio.Task[bytes]] = {}

    async def made(self, found: str, make: Callable[[], Awaitable[bytes]]) -> bytes:
        """What's kept as `found`, its time set to now; or made by `make`, which keeps it, once
        however many ask for it meanwhile, and not stopped when one asking is."""
        kept = self.find(found)
        if kept is not None:
            self.touch(kept)
            return kept.read_bytes()
        job = self.making.get(found)
        if job is None:
            job = self.making[found] = asyncio.ensure_future(make())
            job.add_done_callback(self._done(found))
        return await asyncio.shield(job)

    def _done(self, found: str) -> Callable[[asyncio.Task[bytes]], None]:
        """Takes a job out of `making` once it's done, even if all asking were stopped, and only
        that job, not one made after it."""

        def done(job: asyncio.Task[bytes]) -> None:
            if self.making.get(found) is job:
                del self.making[found]

        return done

    def path(self, found: str) -> Path:
        return self.folder / f"{found}{self.SUFFIX}"

    def find(self, found: str, also: object = ()) -> Path | None:
        if not references.ID.fullmatch(found):
            return None
        path = self.path(found)
        return path if path.is_file() else None
