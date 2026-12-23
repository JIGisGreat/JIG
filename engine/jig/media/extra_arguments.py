"""Save Media's Extra Arguments checked (docs/nodes/media/saving.md#extra-arguments): only the
output options on a list of those that read and write no files, each with as many values as it
takes, pass.

Many of FFmpeg's options read or write a file of their own (`-progress`, `-passlogfile`, the
`-stats_*` options, `-sdp_file`, `-report`, the `-fpre` presets, the segment and HLS muxers'), and
an argument that isn't an option's value is another output, written wherever it names. So, as
for Filter's filters (`user_filters.py`), what's allowed is listed rather than what isn't, and a
new option of FFmpeg's isn't let through until it's added here."""

from __future__ import annotations

import re
import shlex

from .reading import Invalid

# Options that take no value.
FLAGS = frozenset({"an", "vn", "sn", "dn", "shortest"})
# Options that take one value, none of them a file: by FFmpeg's name, a stream specifier after
# it (`-b:v`, `-metadata:s:a:0`) allowed.
OPTIONS = frozenset(
    {
        # Codecs, and the encoders' quality, rate and speed.
        *("c", "codec", "vcodec", "acodec", "scodec", "b", "ab", "maxrate", "minrate"),
        *("bufsize", "crf", "cq", "qp", "q", "qscale", "qmin", "qmax", "global_quality"),
        *("preset", "profile", "tune", "level", "rc", "rc-lookahead", "cpu-used", "deadline"),
        *("speed", "quality", "usage", "row-mt", "tile-columns", "tile-rows", "lag-in-frames"),
        *("aq-mode", "spatial-aq", "temporal-aq", "b_ref_mode", "multipass", "tier"),
        *("compression_level", "application", "vbr", "cutoff", "frame_duration"),
        *("g", "keyint_min", "bf", "refs", "sc_threshold", "force_key_frames", "flags"),
        *("threads", "strict"),
        # Pictures: size, rate, pixels and colour.
        *("r", "s", "aspect", "pix_fmt", "color_primaries", "color_trc", "colorspace"),
        *("color_range", "chroma_sample_location", "field_order", "fps_mode", "vsync"),
        # Sound.
        *("ar", "ac", "sample_fmt", "ch_layout", "channel_layout"),
        # How much is written.
        *("t", "to", "frames", "vframes", "aframes", "fs"),
        # Streams, tags and the container's own settings.
        *("map", "map_metadata", "map_chapters", "metadata", "disposition", "tag", "vtag"),
        *("atag", "movflags", "brand", "write_tmcd", "timecode", "avoid_negative_ts"),
        *("max_muxing_queue_size", "muxdelay", "muxpreload", "id3v2_version", "write_id3v1"),
        *("write_xing", "cues_to_front", "reserve_index_space", "fflags"),
        # An encoder's own settings, as key=value:key=value: `ENCODER_KEYS` only.
        *("x264-params", "x264opts", "x265-params"),
    }
)
# The keys of x264's and x265's own settings that read and write no file (x264's `stats`,
# `qpfile` and `cqmfile`, x265's `csv`, `analysis-save` and `zonefile` do).
ENCODER_KEYS = frozenset(
    {
        *("keyint", "min-keyint", "scenecut", "bframes", "b-adapt", "b-pyramid", "ref", "me"),
        *("subme", "merange", "trellis", "aq-mode", "aq-strength", "psy-rd", "psy-rdoq", "psy"),
        *("deblock", "rc-lookahead", "crf", "qp", "bitrate", "vbv-maxrate", "vbv-bufsize"),
        *("level", "level-idc", "high-tier", "profile", "tune", "preset", "mbtree", "no-mbtree"),
        *("cutree", "no-cutree", "weightp", "weightb", "direct", "partitions", "8x8dct", "cabac"),
        *("no-cabac", "nal-hrd", "colorprim", "transfer", "colormatrix", "fullrange", "range"),
        *("sar", "open-gop", "no-open-gop", "slices", "threads", "lookahead-threads", "pools"),
        *("frame-threads", "fast-pskip", "no-fast-pskip", "dct-decimate", "no-dct-decimate"),
        *("mixed-refs", "chroma-me", "ipratio", "pbratio", "qcomp", "qpmin", "qpmax", "qpstep"),
        *("rd", "ctu", "max-tu-size", "sao", "no-sao", "limit-sao", "selective-sao", "rect"),
        *("no-rect", "amp", "no-amp", "early-skip", "b-intra", "strong-intra-smoothing"),
        *("tu-intra-depth", "tu-inter-depth", "limit-refs", "limit-modes", "hdr10", "hdr10-opt"),
        *("master-display", "max-cll", "repeat-headers", "chromaloc", "lossless", "log-level"),
        *("wpp", "pmode", "pme", "aud", "hrd", "info", "no-info", "keyint-max", "fades"),
    }
)
_NAME = re.compile(r"[A-Za-z0-9_.+-]*")


def _encoder_settings(option: str, value: str) -> None:
    for part in value.split(":"):
        key = part.split("=", 1)[0].strip()
        if key not in ENCODER_KEYS or "/" in part or "\\" in part:
            raise Invalid(
                "Extra Arguments' {option} can't set {key}: only an encoder's settings that "
                "read and write no file",
                option=option,
                key=repr(key),
            )


def check_extra(args: list[str]) -> None:
    """Refuse Save Media's Extra Arguments unless each is an option on `FLAGS` or `OPTIONS`
    with its value, a codec's name only a name, and an encoder's settings on `ENCODER_KEYS`."""
    at = 0
    while at < len(args):
        arg = args[at]
        name = arg[1:].split(":", 1)[0] if arg.startswith("-") else ""
        if name in FLAGS:
            at += 1
            continue
        if name not in OPTIONS:
            raise Invalid(
                "Extra Arguments can't have {option}: they take only the encoding and stream "
                "options Save Media's documentation lists, each with its value, and no files",
                option=shlex.quote(arg),
            )
        if at + 1 >= len(args):
            raise Invalid("Extra Arguments' {option} needs a value", option=shlex.quote(arg))
        value = args[at + 1]
        if name in ("c", "codec", "vcodec", "acodec", "scodec") and not _NAME.fullmatch(value):
            raise Invalid("{value} isn't a codec's name", value=shlex.quote(value))
        if name in ("x264-params", "x264opts", "x265-params"):
            _encoder_settings(arg, value)
        at += 2
