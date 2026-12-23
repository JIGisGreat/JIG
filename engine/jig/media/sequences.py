"""A sequence as a recipe's source (docs/nodes/sequences.md#as-media): its strips checked as a
model or a link gives them; `sequence_graph.py` compiles them.

The sequence a recipe holds is what Load Sequence makes of an `.otio` file
(`jig/sequences/`), only what's drawn and heard: its frame rate, size and range, its strips
that aren't muted, each with its file, colour, channel, place and length in frames, and its
cross-dissolves, each at a cut between two strips of a channel.

Channels are in two sections, as most video editors have them: video channels (V1, V2…, a
higher one drawn over a lower) for movie, image and colour strips, and audio channels (A1,
A2…, all mixed) for sound strips, so a strip's kind says which its channel is."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..messages import quoted
from .reading import Invalid, number
from .recipes import PICTURES, frame_rate, source

KINDS = ("movie", "sound", "image", "colour")
CHANNELS = 128  # Blender's
# `name`: its file's name, what messages call it (Save Media's "Saved holiday.otio as …").
SEQUENCE = ("name", "frame_rate", "width", "height", "start", "end", "strips", "transitions")
STRIP = ("kind", "channel", "start", "length", "offset", "source", "colour", "volume")
TRANSITION = ("audio", "channel", "frame", "before", "after")
HEX = re.compile(r"#?([0-9a-fA-F]{6})([0-9a-fA-F]{2})?")


def _whole(value: Any, name: str, least: int = 0) -> int:
    """A whole number in a sequence's field `name`, which messages quote as it's typed, an id."""
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        raise Invalid("A sequence's {name} is a whole number", name=quoted(name))
    n = int(number(value, int))
    if n < least:
        raise Invalid(
            "A sequence's {name} is {least} or more, not {n}", name=quoted(name), least=least, n=n
        )
    return n


def _fields(given: Any, known: tuple[str, ...], what: str) -> dict[str, Any]:
    if not isinstance(given, dict):
        raise Invalid("{what} is an object", what=what)
    extra = [k for k in given if k not in known]
    if extra:
        raise Invalid(
            "{what} has {extra}, which it doesn't take: it takes {takes}",
            what=what,
            extra=", ".join(map(repr, extra)),
            takes=", ".join(known),
        )
    return given


def colour_hex(value: Any) -> str:
    """A colour as `#rrggbb`, from `#rrggbb` or the Colour socket's `#rrggbbaa`."""
    found = HEX.fullmatch(str(value or "").strip())
    if not found:
        raise Invalid("A colour is #rrggbb, not {value}", value=repr(value))
    return "#" + found.group(1).lower()


def checked(value: Any, base: Path) -> dict[str, Any]:
    """A recipe's sequence made sound: every field known and in range, each file there, no two
    strips of a channel overlapping, and each cross-dissolve at a cut between two strips of
    the same kind."""
    seq = _fields(value, SEQUENCE, "A sequence")
    out: dict[str, Any] = {
        "frame_rate": frame_rate(seq.get("frame_rate", 24)),
        "width": _whole(seq.get("width", 0), "width"),
        "height": _whole(seq.get("height", 0), "height"),
        "start": _whole(seq.get("start", 0), "start"),
    }
    strips = seq.get("strips") or []
    if not isinstance(strips, list):
        raise Invalid("A sequence's strips are a list")
    out["strips"] = [_strip(s, base) for s in strips]
    end = seq.get("end")
    last = max((s["start"] + s["length"] for s in out["strips"]), default=0)
    out["end"] = last if end in (None, 0) else _whole(end, "end")
    if out["end"] <= out["start"]:
        raise Invalid(
            "The sequence ends (frame {end}) where it starts or before: it has nothing to show",
            end=out["end"],
        )
    _no_overlaps(out["strips"])
    transitions = seq.get("transitions") or []
    if not isinstance(transitions, list):
        raise Invalid("A sequence's transitions are a list")
    out["transitions"] = [_transition(t, out["strips"]) for t in transitions]
    if seq.get("name"):
        out["name"] = str(seq["name"])
    return out


def _strip(value: Any, base: Path) -> dict[str, Any]:
    s = _fields(value, STRIP, "A sequence's strip")
    kind = s.get("kind")
    if kind not in KINDS:
        raise Invalid(
            "A strip's kind is movie, sound, image or colour, not {kind}", kind=repr(kind)
        )
    out: dict[str, Any] = {
        "kind": kind,
        "channel": _whole(s.get("channel", 1), "channel", 1),
        "start": _whole(s.get("start", 0), "start"),
        "length": _whole(s.get("length", 1), "length", 1),
        "offset": _whole(s.get("offset", 0), "offset"),
        "volume": max(0.0, float(number(s.get("volume", 1.0)))),
    }
    if out["channel"] > CHANNELS:
        raise Invalid("A strip's channel is from 1 to {most}", most=CHANNELS)
    if kind == "colour":
        out["colour"] = colour_hex(s.get("colour"))
    else:
        path = source(base, str(s.get("source") or ""))
        if kind == "image" and path.suffix.lower().lstrip(".") not in PICTURES:
            raise Invalid("{name} isn't a picture an image strip shows", name=path.name)
        out["source"] = str(path)
    return out


def track(audio: bool, channel: int) -> str:
    """A channel's name: V1, A2."""
    return f"{'A' if audio else 'V'}{channel}"


def _no_overlaps(strips: list[dict[str, Any]]) -> None:
    by_channel: dict[tuple[bool, int], list[dict[str, Any]]] = {}
    for s in strips:
        by_channel.setdefault((s["kind"] == "sound", s["channel"]), []).append(s)
    for (audio, channel), found in by_channel.items():
        found.sort(key=lambda s: s["start"])
        for a, b in zip(found, found[1:], strict=False):
            if b["start"] < a["start"] + a["length"]:
                raise Invalid(
                    "Two strips overlap in channel {channel}, at frame {frame}",
                    channel=track(audio, channel),
                    frame=b["start"],
                )


def _transition(value: Any, strips: list[dict[str, Any]]) -> dict[str, Any]:
    t = _fields(value, TRANSITION, "A sequence's transition")
    out = {
        "audio": bool(t.get("audio", False)),
        "channel": _whole(t.get("channel", 1), "channel", 1),
        "frame": _whole(t.get("frame", 0), "frame"),
        "before": _whole(t.get("before", 0), "before"),
        "after": _whole(t.get("after", 0), "after"),
    }
    a, b = cut(strips, out["audio"], out["channel"], out["frame"])
    if a is None or b is None:
        raise Invalid(
            "A cross-dissolve is at a cut between two strips of a channel: channel {channel} has "
            "none at frame {frame}",
            channel=track(out["audio"], out["channel"]),
            frame=out["frame"],
        )
    if (
        out["before"] + out["after"] < 1
        or out["before"] > a["length"]
        or out["after"] > b["length"]
    ):
        raise Invalid(
            "The cross-dissolve at frame {frame} is longer than the strips it joins",
            frame=out["frame"],
        )
    return out


def cut(strips: list[dict[str, Any]], audio: bool, channel: int, frame: int) -> tuple[Any, Any]:
    """The strips of a video or audio channel that end and start at a frame."""
    mine = [s for s in strips if (s["kind"] == "sound") == audio and s["channel"] == channel]
    ending = next((s for s in mine if s["start"] + s["length"] == frame), None)
    starting = next((s for s in mine if s["start"] == frame), None)
    return ending, starting
