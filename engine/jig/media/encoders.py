"""Which encoder writes a codec (docs/nodes/media/README.md): the codecs, GPUs and speeds Save
Media offers, the CPU's and each GPU's encoders, which of them this FFmpeg has and works here
(found once per program), and an encoder's options for Quality and Encoding Speed."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path

from .reading import QUICK, Invalid, MediaError, run

VIDEO_CODECS = [
    ("auto", "Auto"),
    ("h264", "H.264"),
    ("hevc", "H.265 (HEVC)"),
    ("av1", "AV1"),
    ("vp9", "VP9"),
    ("prores", "ProRes"),
    ("copy", "Copy"),
    ("none", "None"),
]
AUDIO_CODECS = [
    ("auto", "Auto"),
    ("aac", "AAC"),
    ("opus", "Opus"),
    ("mp3", "MP3"),
    ("flac", "FLAC"),
    ("pcm", "PCM"),
    ("copy", "Copy"),
    ("none", "None"),
]
HARDWARE = [
    ("auto", "Auto"),
    ("cpu", "CPU"),
    ("nvenc", "NVIDIA (NVENC)"),
    ("vaapi", "VA-API"),
    ("qsv", "Intel Quick Sync"),
    ("amf", "AMD AMF"),
    ("videotoolbox", "Apple VideoToolbox"),
]
# Blender's Encoding Speed.
SPEEDS = [("slowest", "Slowest"), ("good", "Good"), ("realtime", "Realtime")]
# Quality's default: FFmpeg's own for H.264 (CRF 23).
QUALITY = 55

# The CPU's encoders for each codec, the first FFmpeg has used.
CPU_ENCODERS = {
    "h264": ["libx264", "libopenh264"],
    "hevc": ["libx265"],
    "av1": ["libsvtav1", "libaom-av1", "librav1e"],
    "vp9": ["libvpx-vp9"],
    "prores": ["prores_ks"],
    "gif": ["gif"],
}
# Each GPU's encoders, tried in this order by Auto.
GPU_ENCODERS = {
    "nvenc": {"h264": "h264_nvenc", "hevc": "hevc_nvenc", "av1": "av1_nvenc"},
    "vaapi": {"h264": "h264_vaapi", "hevc": "hevc_vaapi", "av1": "av1_vaapi", "vp9": "vp9_vaapi"},
    "qsv": {"h264": "h264_qsv", "hevc": "hevc_qsv", "av1": "av1_qsv", "vp9": "vp9_qsv"},
    "amf": {"h264": "h264_amf", "hevc": "hevc_amf", "av1": "av1_amf"},
    "videotoolbox": {
        "h264": "h264_videotoolbox",
        "hevc": "hevc_videotoolbox",
        "prores": "prores_videotoolbox",
    },
}
AUDIO_ENCODERS = {
    "aac": (["aac"], ["-b:a", "192k"]),
    "opus": (["libopus"], ["-b:a", "128k"]),
    "mp3": (["libmp3lame"], ["-q:a", "2"]),
    "flac": (["flac"], []),
    "pcm": (["pcm_s16le"], []),
}
CODEC_NAMES = dict(VIDEO_CODECS) | dict(AUDIO_CODECS) | {"gif": "GIF"}
# Where VA-API's device is, the first that's there.
RENDER_NODES = "/dev/dri"


def _crf(quality: float, worst: int) -> int:
    """Quality (0 smallest, 100 best) on an encoder's scale, 0 best to `worst`."""
    q = min(max(float(quality), 0.0), 100.0)
    return round(worst - q * worst / 100)


def options(encoder: str, quality: float, speed: str) -> list[str]:
    """An encoder's quality and speed, from Quality and Encoding Speed."""
    pick = {"slowest": 0, "good": 1, "realtime": 2}[speed]
    if encoder in ("libx264", "libx265"):
        preset = ("slower", "medium", "superfast")[pick]
        return ["-crf", str(_crf(quality, 51)), "-preset", preset]
    if encoder == "libsvtav1":
        return ["-crf", str(max(1, _crf(quality, 63))), "-preset", ("4", "8", "12")[pick]]
    if encoder == "libaom-av1":
        return ["-crf", str(_crf(quality, 63)), "-b:v", "0", "-cpu-used", ("2", "4", "8")[pick]]
    if encoder == "librav1e":
        return ["-qp", str(_crf(quality, 255)), "-speed", ("4", "6", "10")[pick]]
    if encoder == "libvpx-vp9":
        deadline = ("good", "good", "realtime")[pick]
        return [
            *("-crf", str(_crf(quality, 63)), "-b:v", "0", "-row-mt", "1"),
            *("-deadline", deadline, "-cpu-used", ("1", "3", "8")[pick]),
        ]
    if encoder == "prores_ks":
        # Proxy, LT, standard or HQ.
        return ["-profile:v", str(min(3, int(quality // 25)))]
    if encoder.endswith("_nvenc"):
        cq = max(1, _crf(quality, 51))
        return ["-rc", "vbr", "-cq", str(cq), "-b:v", "0", "-preset", ("p7", "p4", "p1")[pick]]
    wide = encoder.startswith(("av1_", "vp9_"))  # a 0–255 scale
    qp = str(max(1, _crf(quality, 255 if wide else 51)))
    if encoder.endswith("_vaapi"):
        return ["-rc_mode", "CQP", "-qp", qp]
    if encoder.endswith("_qsv"):
        return ["-global_quality", qp, "-preset", ("veryslow", "medium", "veryfast")[pick]]
    if encoder.endswith("_amf"):
        return ["-rc", "cqp", "-qp_i", qp, "-qp_p", qp]
    if encoder.endswith("_videotoolbox"):
        return ["-q:v", str(round(min(max(quality, 1), 100)))]
    return []


def _render_node() -> str:
    try:
        nodes = sorted(p for p in os.listdir(RENDER_NODES) if p.startswith("renderD"))
    except OSError:
        return ""
    return f"{RENDER_NODES}/{nodes[0]}" if nodes else ""


def device(hardware: str) -> list[str]:
    """What FFmpeg needs before its inputs to use a GPU."""
    if hardware == "vaapi":
        return ["-vaapi_device", _render_node()]
    if hardware == "qsv":
        return ["-init_hw_device", "qsv=hw", "-filter_hw_device", "hw"]
    return []


def upload(hardware: str) -> list[str]:
    """The filters that hand frames to a GPU's encoder, last in the chain."""
    if hardware == "vaapi":
        return ["format=nv12", "hwupload"]
    if hardware == "qsv":
        return ["format=nv12", "hwupload=extra_hw_frames=64"]
    return []


# What FFmpeg was built with, and which GPU encoders work here, found once per program.
_encoders: dict[str, set[str]] = {}
_working: dict[tuple[str, str], bool] = {}


async def available(ffmpeg: str, env: Mapping[str, str]) -> set[str]:
    """The encoders FFmpeg was built with."""
    if ffmpeg not in _encoders:
        argv = [ffmpeg, "-hide_banner", "-encoders"]
        result = await run(argv, env, Path(ffmpeg).parent, timeout=QUICK)
        names = set()
        for line in result.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2 and re.fullmatch(r"[VAS][F.][S.][X.][B.][D.]", parts[0]):
                names.add(parts[1])
        _encoders[ffmpeg] = names
    return _encoders[ffmpeg]


async def works(ffmpeg: str, env: Mapping[str, str], hardware: str, encoder: str) -> bool:
    """Whether a GPU's encoder works on this machine, found by encoding a few frames: FFmpeg
    lists those it was built with, whether or not the machine has the GPU."""
    key = (ffmpeg, encoder)
    if key not in _working:
        ok = encoder in await available(ffmpeg, env)
        if ok and hardware == "vaapi" and not _render_node():
            ok = False
        if ok:
            argv = [
                ffmpeg,
                *("-hide_banner", "-nostdin", "-v", "error"),
                *device(hardware),
                *("-f", "lavfi", "-i", "color=black:size=256x256:rate=10:duration=0.5"),
                *(["-vf", ",".join(upload(hardware))] if upload(hardware) else []),
                *("-c:v", encoder, "-f", "null", "-"),
            ]
            try:
                ok = (await run(argv, env, Path(ffmpeg).parent, timeout=20)).exit_code == 0
            except MediaError:
                ok = False
        _working[key] = ok
    return _working[key]


async def video(ffmpeg: str, env: Mapping[str, str], codec: str, hardware: str) -> tuple[str, str]:
    """The encoder for a codec, and the GPU it's on (empty for the CPU)."""
    have = await available(ffmpeg, env)
    label = CODEC_NAMES.get(codec, codec)
    if hardware != "cpu":
        tried = [hardware] if hardware != "auto" else list(GPU_ENCODERS)
        for hw in tried:
            enc = GPU_ENCODERS[hw].get(codec)
            if enc and await works(ffmpeg, env, hw, enc):
                return enc, hw
        if hardware != "auto":
            gpu = dict(HARDWARE)[hardware]
            enc = GPU_ENCODERS[hardware].get(codec)
            if not enc:
                raise Invalid(
                    "{gpu} has no {label} encoder: pick another Hardware, or Auto",
                    gpu=gpu,
                    label=label,
                )
            if enc not in have:
                raise MediaError(
                    "{gpu} can't encode {label} here: this FFmpeg wasn't built with {enc}; pick "
                    "Auto or CPU",
                    gpu=gpu,
                    label=label,
                    enc=enc,
                )
            raise MediaError(
                "{gpu} can't encode {label} here: FFmpeg has its encoder ({enc}), but it didn't "
                "work on this machine (no such GPU, or its driver isn't reachable); pick Auto or "
                "CPU",
                gpu=gpu,
                label=label,
                enc=enc,
            )
    for enc in CPU_ENCODERS.get(codec, []):
        if enc in have:
            return enc, ""
    names = " or ".join(CPU_ENCODERS.get(codec, [codec]))
    raise MediaError(
        "This FFmpeg can't encode {label}: it wasn't built with {names}", label=label, names=names
    )


async def audio(ffmpeg: str, env: Mapping[str, str], codec: str) -> tuple[str, list[str]]:
    names, options = AUDIO_ENCODERS[codec]
    have = await available(ffmpeg, env)
    for enc in names:
        if enc in have:
            return enc, options
    raise MediaError(
        "This FFmpeg can't encode {codec}: it wasn't built with {names}",
        codec=CODEC_NAMES[codec],
        names=" or ".join(names),
    )
