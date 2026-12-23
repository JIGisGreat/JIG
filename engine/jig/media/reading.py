"""Running FFmpeg's programs and reading what a media file holds with FFprobe, for the Media
nodes (docs/nodes/media/README.md)."""

from __future__ import annotations

import json
import logging
import math
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from .. import process
from ..messages import Message, Said, msg

log = logging.getLogger("jig.media")


class MediaError(Said, Exception):
    """FFmpeg couldn't do it: its reason, in words."""


class Invalid(MediaError):
    """What was asked for can't be done as given."""


# ── Programs ───────────────────────────────────────────────────────────────────


def program(env: Mapping[str, str], name: str = "ffmpeg") -> str:
    try:
        return process.program(env, name, "FFmpeg", "ffmpeg.org")
    except process.CommandError as e:
        raise MediaError(str(e)) from e


_REFUSED = msg(
    "the encoder refused its settings: a size, frame rate or another setting it doesn't take"
)
# Its generic code for an argument or a step it couldn't take: a filter's error ends in it too.
_STEP = msg("FFmpeg refused its settings or one of its steps")
# What FFmpeg's own words mean, in JIG's: the first found in what it said is the reason given.
MEANINGS = [
    ("moov atom not found", msg("it's cut short or damaged")),
    (
        "Invalid data found when processing input",
        msg("it isn't media FFmpeg reads, or it's damaged"),
    ),
    ("No space left on device", msg("the disk is full")),
    ("Permission denied", msg("JIG isn't allowed to read or write it")),
    ("Error while opening encoder", _REFUSED),
    ("Task finished with error code: -22", _STEP),
]
# A line's `[mov,mp4 @ 0x55a6…]` or `[vost#0:0/libx264 @ …]`: where in FFmpeg it was said.
_WHERE = re.compile(r"^\[[^\]]*\]\s*")
# A line's `file:/…/clip.mp4: ` or `/…/clip.mp4: `: the file, which the message names already.
_FILE = re.compile(r"^(?:file:)?/\S*?:\s+")


def reason(
    result: process.CommandResult, program_name: str = "FFmpeg", source: object = None
) -> str | Message:
    """What FFmpeg said went wrong, in JIG's words where they're known (`MEANINGS`), else its
    last few lines without where in FFmpeg each was said or the file's path. What it said is
    kept whole in the log (Info's), for whoever wants its own words."""
    lines = [line.strip() for line in result.stderr.splitlines() if line.strip()]
    if lines:
        of = f" about {Path(str(source)).name}" if source else ""
        log.info("%s said%s: %s", program_name, of, "\n".join(lines[-12:]))
    for found, meaning in MEANINGS:
        if any(found in line for line in lines):
            return Message(meaning)
    plain = []
    for line in lines[-3:]:
        line = _FILE.sub("", _WHERE.sub("", line))
        if line and line not in plain:
            plain.append(line)
    return "; ".join(plain) or f"{program_name} exited with {result.exit_code}"


# Seconds FFprobe has to read a file, and FFmpeg to list its encoders: moments, unless a
# network folder or a pipe has stalled.
QUICK = 60.0


async def run(
    argv: list[str],
    env: Mapping[str, str],
    cwd: Path,
    on_output: Callable[[str, str], None] | None = None,
    timeout: float = 0,
    on_bytes: Callable[[bytes], None] | None = None,
) -> process.CommandResult:
    """Run FFmpeg or FFprobe, stopped after `timeout` seconds (0 for none); `on_bytes` takes
    its standard output as it comes, binary."""
    try:
        return await process.run_command(
            argv, cwd=cwd, env=env, on_output=on_output, timeout=timeout, on_bytes=on_bytes
        )
    except process.CommandError as e:
        raise MediaError(str(e)) from e
    except TimeoutError as e:
        name = "FFprobe" if Path(argv[0]).stem.lower() == "ffprobe" else "FFmpeg"
        raise MediaError(
            "{name} took longer than {timeout} s and was stopped", name=name, timeout=f"{timeout:g}"
        ) from e


def input_path(path: Path) -> str:
    """A path as FFmpeg reads it: always a file, never a protocol or an option, whatever its
    name."""
    return f"file:{path}"


# ── Reading ────────────────────────────────────────────────────────────────────


def _rate(text: Any) -> float:
    """A frame rate as FFmpeg writes it (30000/1001), as a number; 0 when it isn't known."""
    num, _, den = str(text or "").partition("/")
    try:
        value = float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        return 0.0
    return round(value, 3) if math.isfinite(value) else 0.0


def number(value: Any, kind: type = float) -> Any:
    try:
        return kind(float(value)) if kind is int else float(value)
    except (TypeError, ValueError):
        return kind(0)


def _rotation(stream: dict[str, Any]) -> int:
    """How far a video is turned when shown (a phone's, filmed on its side), from its display
    matrix or its rotate tag."""
    for side in stream.get("side_data_list") or []:
        if "rotation" in side:
            return int(number(side["rotation"]))
    return int(number((stream.get("tags") or {}).get("rotate")))


async def probe(path: Path, env: Mapping[str, str]) -> dict[str, Any]:
    """What a media file holds, as Media Info gives it: its length, its first video stream's
    size (as shown, turned as the file says) and frame rate, its first audio stream's, and every
    stream."""
    if not path.is_file():
        if path.is_dir():
            raise Invalid("{path} is a folder, not a media file", path=path)
        raise Invalid("there's no file {path}", path=repr(str(path)))
    argv = [
        program(env, "ffprobe"),
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        input_path(path),
    ]
    result = await run(argv, env, path.parent, timeout=QUICK)
    if result.exit_code != 0:
        raise Invalid(
            "{name} can't be read as media: {error}",
            name=path.name,
            error=reason(result, "FFprobe", path),
        )
    try:
        data = json.loads(result.stdout or "{}")
    except json.JSONDecodeError as e:
        raise MediaError("FFprobe's answer for {name} couldn't be read", name=path.name) from e
    return summary(data)


def summary(data: dict[str, Any]) -> dict[str, Any]:
    """FFprobe's JSON as Media Info's outputs."""
    fmt = data.get("format") or {}
    streams = [s for s in data.get("streams") or [] if isinstance(s, dict)]
    # A cover picture in a song is a video stream that isn't a video.
    videos = [
        s
        for s in streams
        if s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")
    ]
    audios = [s for s in streams if s.get("codec_type") == "audio"]
    video = videos[0] if videos else {}
    audio = audios[0] if audios else {}
    width, height = number(video.get("width"), int), number(video.get("height"), int)
    if _rotation(video) % 180:
        width, height = height, width
    duration = number(fmt.get("duration")) or number(video.get("duration"))
    fps = _rate(video.get("avg_frame_rate")) or _rate(video.get("r_frame_rate"))
    frames = number(video.get("nb_frames"), int) or (round(duration * fps) if video else 0)
    return {
        "duration": round(duration, 3),
        # The video's own length, which a sound encoder's padding can make shorter than the
        # file's: how long each part lasts when parts are joined.
        "video_duration": round(number(video.get("duration")), 3),
        "width": width,
        "height": height,
        "frame_rate": fps,
        "frames": frames,
        "video_codec": str(video.get("codec_name") or ""),
        "pixel_format": str(video.get("pix_fmt") or ""),
        "audio_codec": str(audio.get("codec_name") or ""),
        "sample_rate": number(audio.get("sample_rate"), int),
        "channels": number(audio.get("channels"), int),
        "bit_rate": number(fmt.get("bit_rate"), int),
        "format": str(fmt.get("format_name") or ""),
        "streams": [_stream(s) for s in streams],
        "tags": dict(fmt.get("tags") or {}),
    }


def _stream(s: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "index": s.get("index"),
        "type": s.get("codec_type") or "",
        "codec": s.get("codec_name") or "",
    }
    if s.get("codec_type") == "video":
        out |= {
            "width": s.get("width"),
            "height": s.get("height"),
            "frame_rate": _rate(s.get("avg_frame_rate")),
        }
    elif s.get("codec_type") == "audio":
        out |= {"sample_rate": number(s.get("sample_rate"), int), "channels": s.get("channels")}
    if lang := (s.get("tags") or {}).get("language"):
        out["language"] = lang
    if (s.get("disposition") or {}).get("attached_pic"):
        out["picture"] = True
    return out
