"""Encoding Media (docs/nodes/media/README.md): the kinds of file Save Media writes and FFmpeg's
command for a save or for frames, with the encoders `encoders.py` picks."""

from __future__ import annotations

import re
import shlex
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import files
from . import encoders, extra_arguments
from .encoders import AUDIO_CODECS, HARDWARE, QUALITY, SPEEDS, VIDEO_CODECS
from .graph import Graph, mapped, written
from .reading import Invalid, MediaError, input_path, program, reason, run
from .recipes import FRAME_FORMATS, FRAME_MODES, PICTURES, with_step


# ── Choices ────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Container:
    muxer: str
    video: str  # the codec Auto picks; empty for a container of sound alone
    audio: str  # the same; empty for one without sound


# By extension. FFmpeg can write more; these are the ones Save Media names a codec for.
CONTAINERS: dict[str, Container] = {
    "mp4": Container("mp4", "h264", "aac"),
    "m4v": Container("mp4", "h264", "aac"),
    "mov": Container("mov", "h264", "aac"),
    "mkv": Container("matroska", "h264", "aac"),
    "webm": Container("webm", "vp9", "opus"),
    "gif": Container("gif", "gif", ""),
    "mp3": Container("mp3", "", "mp3"),
    "m4a": Container("ipod", "", "aac"),
    "aac": Container("adts", "", "aac"),
    "wav": Container("wav", "", "pcm"),
    "flac": Container("flac", "", "flac"),
    "ogg": Container("ogg", "", "opus"),
    "opus": Container("opus", "", "opus"),
}
# Save Media's Container: the kind of file, which gives File its extension (as Blender's File
# Format does its output path), or the file's own extension, or the source's.
FORMATS = [
    ("file", "From File Name"),
    ("source", "Same as Source"),
    ("mp4", "MPEG-4"),
    ("mkv", "Matroska"),
    ("mov", "QuickTime"),
    ("webm", "WebM"),
    ("gif", "GIF"),
    ("mp3", "MP3"),
    ("m4a", "M4A"),
    ("aac", "AAC"),
    ("wav", "WAV"),
    ("flac", "FLAC"),
    ("ogg", "Ogg"),
    ("opus", "Opus"),
]
# Extensions a Container replaces rather than adds to: the ones written and other media's.
MEDIA_EXTENSIONS = set(CONTAINERS) | {
    "3gp", "aif", "aiff", "avi", "flv", "m2ts", "mpeg", "mpg", "mts", "mxf", "ogv", "ts",
    "vob", "wma", "wmv",
}  # fmt: skip

# A frame's pixels as players expect them, for the codecs that usually carry them so.
YUV420 = {"yuv420p", "yuvj420p", "nv12", "yuv420p10le", "p010le"}


@dataclass
class Plan:
    """What `plan` worked out: FFmpeg's arguments, which encoders it uses, how long the result
    is, for progress, and the files written for FFmpeg to read (picture lists, a long filter
    graph), to remove when it's done."""

    argv: list[str]
    video: str  # the video encoder, "copy", or empty for none
    audio: str
    duration: float
    scratch: list[Path] = field(default_factory=list)


def named(name: str, format: str, source: str) -> str:
    """`name` with the extension `format` gives it: a media file's extension replaced
    (`clip.mov` as MPEG-4 is `clip.mp4`), anything else's kept (`clip.v2` is `clip.v2.mp4`).
    `file` leaves `name` as it is and `source` takes the source's extension."""
    if format == "file":
        return name
    if format == "source":
        format = files.extension(Path(source).name).lower()
        if format not in CONTAINERS:
            known = ", ".join(f".{e}" for e in CONTAINERS)
            raise Invalid(
                "Save Media can't write {name}'s kind of file: pick a Container, or end File in "
                "one of {known}",
                name=Path(source).name,
                known=known,
            )
    elif format not in dict(FORMATS):
        raise Invalid(
            "Container is one of {formats}, not {format}",
            formats=", ".join(dict(FORMATS)),
            format=repr(format),
        )
    if not name:
        return name
    ext = files.extension(name)
    stem = name[: -len(ext) - 1] if ext.lower() in MEDIA_EXTENSIONS else name
    return f"{stem}.{format}"


def container(target: Path) -> Container:
    ext = files.extension(target.name).lower()
    if ext not in CONTAINERS:
        known = ", ".join(f".{e}" for e in CONTAINERS)
        raise Invalid(
            "Save Media can't tell what to write from {name}: end File in one of {known}",
            name=repr(target.name),
            known=known,
        )
    return CONTAINERS[ext]


async def plan(
    media: dict[str, Any],
    infos: Mapping[str, dict[str, Any]],
    target: Path,
    output: Path,
    env: Mapping[str, str],
    *,
    video_codec: str = "auto",
    audio_codec: str = "auto",
    quality: float = QUALITY,
    speed: str = "good",
    hardware: str = "auto",
    extra: str = "",
    tags: list[str] | None = None,
) -> Plan:
    """FFmpeg's command for saving `media` (the files it reads probed as `infos`, by path) as
    `target`'s kind of file, written to `output`, with `tags`' `-metadata` (a model's mark,
    `provenance.media_tags`)."""
    for name, value, options in (
        ("Video Codec", video_codec, VIDEO_CODECS),
        ("Audio Codec", audio_codec, AUDIO_CODECS),
        ("Hardware", hardware, HARDWARE),
        ("Encoding Speed", speed, SPEEDS),
    ):
        if value not in dict(options):
            raise Invalid(
                "{name} is one of {options}, not {value}",
                name=name,
                options=", ".join(v for v, _ in options),
                value=repr(value),
            )
    if not 0 <= quality <= 100:
        raise Invalid("Quality is from 0 to 100, not {value}", value=quality)
    kind = container(target)
    ffmpeg = program(env)

    ext = files.extension(target.name).lower()
    has = Graph(infos, True, True).compile(media)  # what the recipe has, before it's wanted
    has_video = bool(has.video) and bool(kind.video)
    has_audio = bool(has.audio) and bool(kind.audio)
    vcodec = kind.video if video_codec == "auto" else video_codec
    acodec = kind.audio if audio_codec == "auto" else audio_codec
    if kind.video == "gif" and video_codec not in ("auto", "none"):
        raise Invalid("A .gif is always GIF: leave Video Codec on Auto")
    if not kind.video and video_codec not in ("auto", "none"):
        raise Invalid("A .{ext} file holds only sound: leave Video Codec on Auto", ext=ext)
    if not kind.audio and audio_codec not in ("auto", "none"):
        raise Invalid("A .{ext} file holds no sound: leave Audio Codec on Auto", ext=ext)
    if video_codec == "none":
        has_video = False
    if audio_codec == "none":
        has_audio = False
    if not has_video and not has_audio:
        what = "sound" if not kind.video else "video or sound"
        raise Invalid("{name} has no {what} to save as .{ext}", name=has.name, what=what, ext=ext)

    graph = Graph(infos, has_video, has_audio)
    part = graph.compile(media)
    args: list[str] = []
    maps: list[str] = []
    venc = aenc = ""
    gpu = ""
    if part.video:
        video = part.video
        if vcodec == "copy":
            if not video.untouched:
                raise Invalid(
                    "Video Codec Copy keeps the video as it is, so it can't be changed (by "
                    "Transform, Speed, Concatenate, Filter or Images to Video): pick a codec, "
                    "or Auto"
                )
            venc = "copy"
            args += ["-c:v", "copy"]
        else:
            venc, gpu = await encoders.video(ffmpeg, env, vcodec, hardware)
            pix = part.pixels
            if venc == "gif":
                a, b, p = graph.label("g"), graph.label("g"), graph.label("g")
                video.filters.append(f"split{a}{b};{a}palettegen{p};{b}{p}paletteuse")
            elif vcodec != "prores" and not gpu and pix not in YUV420:
                # Players expect 4:2:0, in 10 bits when the source has more than 8.
                deep = vcodec != "h264" and re.search(r"(10|12|16)", pix)
                video.filters.append("format=yuv420p10le" if deep else "format=yuv420p")
            if vcodec != "prores" and venc != "gif" and (part.width % 2 or part.height % 2):
                video.filters.append("crop=trunc(iw/2)*2:trunc(ih/2)*2")
            video.filters += encoders.upload(gpu)
            args += ["-c:v", venc, *encoders.options(venc, quality, speed)]
        maps += mapped(graph, video, "v")
    else:
        args.append("-vn")
    if part.audio:
        if acodec == "copy":
            if not part.audio.untouched:
                raise Invalid(
                    "Audio Codec Copy keeps the sound as it is, so it can't be changed (by "
                    "Audio, Speed, Concatenate, Mix Audio, Replace Audio or Filter): pick a "
                    "codec, or Auto"
                )
            aenc = "copy"
            args += ["-c:a", "copy"]
        else:
            aenc, options = await encoders.audio(ffmpeg, env, acodec)
            args += ["-c:a", aenc, *options]
        maps += mapped(graph, part.audio, "a")
    else:
        args.append("-an")

    try:
        more = shlex.split(extra or "")
    except ValueError as e:
        raise Invalid("Extra Arguments can't be read: {error}", error=e) from e
    extra_arguments.check_extra(more)
    inputs, scratch = written(graph)
    argv = [
        ffmpeg,
        *("-hide_banner", "-nostdin", "-v", "error", "-y", "-progress", "pipe:1", "-nostats"),
        *encoders.device(gpu),
        *inputs,
        *maps,
        *args,
        *(tags or []),
        *(["-movflags", "+faststart"] if kind.muxer in ("mp4", "mov", "ipod") else []),
        *more,
        *("-f", kind.muxer, input_path(output)),
    ]
    return Plan(argv, venc, aenc, part.duration, scratch)


def frame_name(name: str, format: str, numbered: bool) -> str:
    """Extract Frames' File as FFmpeg's pattern, as Blender names an image sequence: the last
    run of #s is the frame's number, as wide as the run (frame_#### is frame_0001.png), and a
    name with none has four digits added when there's more than one frame. Format gives the
    extension, replacing a picture's."""
    if format not in dict(FRAME_FORMATS):
        raise Invalid(
            "Format is one of {formats}, not {format}",
            formats=", ".join(dict(FRAME_FORMATS)),
            format=repr(format),
        )
    name = name.strip() or "frame_####"
    ext = files.extension(name)
    stem = (name[: -len(ext) - 1] if ext.lower() in PICTURES else name).replace("%", "%%")
    runs = list(re.finditer(r"#+", stem))
    if runs:
        last = runs[-1]
        stem = f"{stem[: last.start()]}%0{len(last.group())}d{stem[last.end() :]}"
    elif numbered:
        stem += "%04d"
    return f"{stem}.{format}"


async def plan_frames(
    media: dict[str, Any],
    infos: Mapping[str, dict[str, Any]],
    output: Path,
    env: Mapping[str, str],
    *,
    mode: str = "rate",
    time: float = 0.0,
    every: int = 1,
    rate: float = 1.0,
    format: str = "png",
    quality: int = 90,
) -> Plan:
    """FFmpeg's command for saving `media`'s frames as pictures named by `output`, a pattern
    from `frame_name`: the one at `time` seconds, every `every`th, or `rate` a second."""
    if mode not in dict(FRAME_MODES):
        raise Invalid(
            "Mode is one of {modes}, not {mode}",
            modes=", ".join(dict(FRAME_MODES)),
            mode=repr(mode),
        )
    ffmpeg = program(env)
    if mode == "one":
        if time < 0:
            raise Invalid("Time is seconds from the start, 0 or more")
        whole = Graph(infos, True, False).compile(media)
        if whole.duration and time >= whole.duration:
            raise Invalid(
                "Time ({time} s) is after the end of {name} ({duration} s)",
                time=f"{time:g}",
                name=whole.name,
                duration=f"{whole.duration:g}",
            )
        media = with_step(media, {"op": "trim", "start": time, "end": None})
    graph = Graph(infos, True, False)
    part = graph.compile(media)
    if not part.video:
        raise Invalid("{name} has no video to take frames from", name=part.name)
    video = part.video
    if mode == "every":
        if every < 1:
            raise Invalid("Every is 1 (every frame) or more, not {every}", every=every)
        if every > 1:
            video.filters.append(f"select='not(mod(n,{every}))'")
    elif mode == "rate":
        if not 0 < rate <= 1000:
            raise Invalid(
                "Rate is frames a second, more than 0 and at most 1000, not {rate}",
                rate=f"{rate:g}",
            )
        video.filters.append(f"fps={rate:g}")
    if not 0 <= quality <= 100:
        raise Invalid("Quality is from 0 to 100, not {value}", value=quality)
    q = int(quality)
    if format == "jpg":
        codec = ["-c:v", "mjpeg", "-q:v", str(round(31 - q * 29 / 100))]
    elif format == "webp":
        if "libwebp" not in await encoders.available(ffmpeg, env):
            raise MediaError("This FFmpeg can't write WebP: it wasn't built with libwebp")
        codec = ["-c:v", "libwebp", "-quality", str(q)]
    else:
        codec = ["-c:v", "png"]
    maps = mapped(graph, video, "v")
    inputs, scratch = written(graph)
    argv = [
        ffmpeg,
        *("-hide_banner", "-nostdin", "-v", "error", "-y", "-progress", "pipe:1", "-nostats"),
        *inputs,
        *maps,
        *codec,
        *(["-frames:v", "1"] if mode == "one" else []),
        *("-fps_mode", "passthrough", "-start_number", "1"),
        *(["-update", "1"] if "%0" not in output.name.replace("%%", "") else []),
        *("-f", "image2", input_path(output)),
    ]
    return Plan(argv, codec[1], "", part.duration, scratch)


async def encode(
    plan: Plan,
    env: Mapping[str, str],
    cwd: Path,
    on_progress: Callable[[float | None, str], None] | None = None,
    timeout: float = 0,
) -> None:
    """Run a plan, its progress from FFmpeg's (`-progress`) as a fraction of its length, stopped
    after `timeout` seconds (0 for none)."""
    pending = [""]

    def output(text: str, stream: str) -> None:
        if stream != "stdout" or not on_progress:
            return
        pending[0] += text
        *lines, pending[0] = pending[0].split("\n")
        for line in lines:
            key, _, value = line.strip().partition("=")
            if key == "out_time_us" and value.lstrip("-").isdigit() and plan.duration:
                on_progress(min(1.0, max(0.0, int(value) / 1e6 / plan.duration)), "Encoding")
            elif key == "progress" and value == "end":
                on_progress(1.0, "Encoding")

    result = await run(plan.argv, env, cwd, output, timeout)
    if result.exit_code != 0:
        raise MediaError(reason(result, source=plan.argv[-1]))
