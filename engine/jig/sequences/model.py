"""A sequence as JIG edits it (docs/nodes/sequences.md): its strips in channels, its
cross-dissolves and markers, its frame rate, size and range, and what's JIG's own, held whole
while an edit changes it and checked after, then written back as OpenTimelineIO
(`files.py`)."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ..media.reading import Invalid
from ..media.sequences import CHANNELS, colour_hex, track
from ..music import is_midi

KINDS = ("movie", "sound", "image", "colour")
# OpenTimelineIO's marker colours, lower case.
MARKER_COLOURS = (
    "red",
    "pink",
    "orange",
    "yellow",
    "green",
    "cyan",
    "blue",
    "purple",
    "magenta",
    "black",
    "white",
)
# Blender's length for a new image or colour strip.
STILL_LENGTH = 25
TEMPO = 120.0
STEPS_PER_BEAT = 4


@dataclass
class Strip:
    id: str
    kind: str
    channel: int
    start: int
    length: int
    name: str = ""
    source: str | None = None  # a file's full path
    offset: int = 0  # frames into the file
    colour: str = ""  # a colour strip's, #rrggbb
    volume: float = 1.0
    mute: bool = False
    link: str | None = None  # the id the strips added together share
    media_length: int = 0  # the file's length in frames when added, 0 when it isn't known
    extra: dict[str, Any] = field(default_factory=dict)  # the clip's metadata not JIG's

    @property
    def end(self) -> int:
        return self.start + self.length

    @property
    def picture(self) -> bool:
        """In a video channel; a sound strip is in an audio channel."""
        return self.kind != "sound"

    @property
    def track(self) -> str:
        """Its channel's name: V1, A2."""
        return track(not self.picture, self.channel)


@dataclass
class Transition:
    """A cross-dissolve at the cut where `a` ends and `b` starts, `before` frames before it
    and `after` frames after."""

    id: str
    a: str
    b: str
    before: int
    after: int

    @property
    def length(self) -> int:
        return self.before + self.after


@dataclass
class Marker:
    id: str
    name: str
    frame: int
    colour: str = "red"
    # What it runs when playback passes it (docs/editors/timeline.md#markers-that-run-workflows):
    # a workflow asset's key and its inputs' bindings, `{"workflow": …, "inputs": {…}}`.
    run: dict[str, Any] | None = None
    # This engine's signature over `run`, set when JIG set it, so one from elsewhere doesn't run.
    allowed: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class Sequence:
    name: str = ""
    frame_rate: float = 24.0
    width: int = 0  # 0: the lowest, earliest video's or picture's
    height: int = 0
    start: int = 0
    end: int | None = None  # None: where the last strip ends
    tempo: float = TEMPO
    steps_per_beat: int = STEPS_PER_BEAT
    origin: int = 0  # OpenTimelineIO's global start time, in frames, kept as read
    strips: list[Strip] = field(default_factory=list)
    transitions: list[Transition] = field(default_factory=list)
    markers: list[Marker] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)  # the timeline's metadata not JIG's

    def strip(self, sid: str) -> Strip:
        for s in self.strips:
            if s.id == sid:
                return s
        raise Invalid("The sequence has no strip {id}: Sequence Info lists them", id=repr(sid))

    @property
    def last(self) -> int:
        """Where the last strip ends."""
        return max((s.end for s in self.strips), default=0)

    @property
    def stop(self) -> int:
        return self.last if self.end is None else self.end

    def new_id(self, prefix: str) -> str:
        """The next id with a prefix, `strip-3`, never one used in the sequence."""
        used = [s.id for s in self.strips] + [t.id for t in self.transitions]
        used += [m.id for m in self.markers] + [s.link for s in self.strips if s.link]
        numbers = [int(m.group(1)) for u in used if (m := re.fullmatch(rf"{prefix}-(\d+)", u))]
        return f"{prefix}-{max(numbers, default=0) + 1}"

    def in_channel(self, picture: bool, channel: int) -> list[Strip]:
        """A video channel's strips (`picture`) or an audio channel's, in order."""
        return sorted(
            (s for s in self.strips if s.picture == picture and s.channel == channel),
            key=lambda s: s.start,
        )

    def channels(self, picture: bool) -> int:
        """How many video or audio channels it has: its highest with a strip."""
        return max((s.channel for s in self.strips if s.picture == picture), default=0)

    def free(self, picture: bool, channel: int, start: int, end: int) -> bool:
        return all(s.end <= start or s.start >= end for s in self.in_channel(picture, channel))

    def linked(self, sid: str) -> list[Strip]:
        """A strip and those added with it, still linked."""
        s = self.strip(sid)
        return [x for x in self.strips if x.link and x.link == s.link] if s.link else [s]


def check(seq: Sequence) -> None:
    """Refuse what a sequence can't hold, and let go of the cross-dissolves whose strips no
    longer meet, as Blender lets go of an effect whose strips are gone."""
    if not 0 < seq.frame_rate <= 1000:
        raise Invalid("Frame Rate is more than 0 and at most 1000")
    if seq.width < 0 or seq.height < 0:
        raise Invalid("Width and Height are 0 or more")
    if seq.start < 0:
        raise Invalid("The range starts at frame 0 or later")
    if seq.end is not None and seq.end <= seq.start:
        raise Invalid("The range ends after it starts, or is 0 to end with the last strip")
    if not 0 < seq.tempo <= 1000 or not 1 <= seq.steps_per_beat <= 64:
        raise Invalid("Tempo is more than 0 and at most 1000, Steps per Beat from 1 to 64")
    for s in seq.strips:
        if s.kind not in KINDS:
            raise Invalid("A strip is a movie, sound, image or colour strip")
        if not 1 <= s.channel <= CHANNELS:
            raise Invalid("Channels are from 1 to {most}", most=CHANNELS)
        if s.start < 0 or s.length < 1 or s.offset < 0:
            raise Invalid(
                "{name} would start before frame 0, last no frames, or start before its file",
                name=s.name or s.id,
            )
        if s.media_length and s.kind in ("movie", "sound") and s.offset + s.length > s.media_length:
            raise Invalid(
                "{name} would go past the end of its file, {frames} frames long",
                name=s.name or s.id,
                frames=s.media_length,
            )
        if s.volume < 0:
            raise Invalid("Volume is 0 (silent) or more")
        if s.kind == "colour":
            s.colour = colour_hex(s.colour)
    for picture, channel in {(s.picture, s.channel) for s in seq.strips}:
        found = seq.in_channel(picture, channel)
        for a, b in zip(found, found[1:], strict=False):
            if b.start < a.end:
                raise Invalid(
                    "{a} and {b} would overlap in channel {channel}",
                    a=a.name or a.id,
                    b=b.name or b.id,
                    channel=a.track,
                )
    ids = {s.id: s for s in seq.strips}
    seq.transitions = [t for t in seq.transitions if meets(ids.get(t.a), ids.get(t.b), t)]
    for m in seq.markers:
        if m.frame < 0:
            raise Invalid("A marker is at frame 0 or later")
        if m.colour not in MARKER_COLOURS:
            raise Invalid(
                "A marker's colour is one of {colours}", colours=", ".join(MARKER_COLOURS)
            )


def meets(a: Strip | None, b: Strip | None, t: Transition) -> bool:
    """Whether a cross-dissolve's strips still meet at a cut in a video or an audio channel,
    each long enough for it."""
    return bool(
        a
        and b
        and a.channel == b.channel
        and a.end == b.start
        and a.picture == b.picture
        and t.before <= a.length
        and t.after <= b.length
        and t.length >= 1
    )


def described(seq: Sequence, base: Path) -> dict[str, Any]:
    """A sequence as Sequence Info gives it, its files' paths relative to `base`, the files
    folder, where they're in it."""

    def rel(path: str | None) -> str | None:
        if path is None:
            return None
        try:
            return str(Path(path).relative_to(base))
        except ValueError:
            return path

    strips = []
    for s in sorted(seq.strips, key=lambda s: (not s.picture, s.channel, s.start)):
        d = {k: v for k, v in asdict(s).items() if k != "extra"}
        d["source"] = rel(s.source)
        d["end"] = s.end
        d["track"] = s.track
        strips.append(d)
    return {
        "name": seq.name,
        "frame_rate": seq.frame_rate,
        "width": seq.width,
        "height": seq.height,
        "start": seq.start,
        "end": seq.stop,
        "frames": max(0, seq.stop - seq.start),
        "duration": round(max(0, seq.stop - seq.start) / seq.frame_rate, 3),
        "video_channels": seq.channels(True),
        "audio_channels": seq.channels(False),
        "tempo": seq.tempo,
        "steps_per_beat": seq.steps_per_beat,
        "strips": strips,
        "transitions": [{**asdict(t), "length": t.length} for t in seq.transitions],
        # A marker's run only when it has one.
        "markers": [
            {k: v for k, v in asdict(m).items() if k not in ("extra", "allowed", "run")}
            | ({"run": m.run} if m.run else {})
            for m in sorted(seq.markers, key=lambda m: m.frame)
        ],
    }


def as_media(
    seq: Sequence, played: Mapping[str, str] | None = None, name: str = ""
) -> dict[str, Any]:
    """A sequence as a recipe's source (`media/sequences.py`): only what's drawn and heard, and
    `name`, its file's, for messages. A MIDI file's strip is heard as `played` has it, the
    synth's WAV of it (docs/nodes/notes.md#in-a-sequence), and left out when it has none."""
    played = played or {}
    ids = {s.id: s for s in seq.strips}
    shown = [
        s
        for s in seq.strips
        if not s.mute and not (s.source and is_midi(s.source) and s.source not in played)
    ]
    heard = {s.id for s in shown}
    strips = []
    for s in shown:
        d: dict[str, Any] = {
            "kind": s.kind,
            "channel": s.channel,
            "start": s.start,
            "length": s.length,
            "offset": s.offset,
            "volume": s.volume,
        }
        if s.kind == "colour":
            d["colour"] = s.colour
        else:
            d["source"] = played.get(s.source, s.source) if s.source else s.source
        strips.append(d)
    transitions = [
        {
            "audio": not ids[t.a].picture,
            "channel": ids[t.a].channel,
            "frame": ids[t.a].end,
            "before": t.before,
            "after": t.after,
        }
        for t in seq.transitions
        if t.a in heard and t.b in heard
    ]
    if not strips:
        raise Invalid("The sequence has no strips to show or hear")
    return {
        "sequence": {
            **({"name": name} if name else {}),
            "frame_rate": seq.frame_rate,
            "width": seq.width,
            "height": seq.height,
            "start": seq.start,
            "end": seq.stop,
            "strips": strips,
            "transitions": transitions,
        },
        "steps": [],
    }
