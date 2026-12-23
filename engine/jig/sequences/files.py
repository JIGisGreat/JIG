"""A sequence's `.otio` file (docs/nodes/sequences.md#the-file), read and written with
OpenTimelineIO: a channel is a track, its video channels Video tracks from V1 up and its audio
channels Audio tracks from A1, its strips clips with gaps between,
a cross-dissolve an SMPTE dissolve between two clips, markers the stack's, and what JIG adds
(ids, kinds, links, the range, Tempo) in metadata under `jig`. A file's path is written
relative to the sequence's folder, and read relative to it, or from a `file:` URL; another
machine's share, `file://host/share/…`, is the path `//host/share/…` and written back as its URL."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlparse

import opentimelineio as otio

from ..media.recipes import PICTURES
from .model import MARKER_COLOURS, Invalid, Marker, Sequence, Strip, Transition

log = logging.getLogger("jig.sequences")

RT = otio.opentime.RationalTime
TR = otio.opentime.TimeRange
SOLID = "SolidColor"


def _plain(value: Any) -> Any:
    """OpenTimelineIO's metadata as plain JSON values."""
    if isinstance(value, dict) or hasattr(value, "items"):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple) or (
        hasattr(value, "__iter__") and not isinstance(value, str)
    ):
        return [_plain(v) for v in value]
    return value


def _frames(t: Any, rate: float) -> int:
    return round(t.value_rescaled_to(rate))


def read(text: str, folder: Path) -> Sequence:
    """A sequence from an `.otio` file's text, its files' paths made full from `folder`."""
    try:
        timeline = otio.adapters.read_from_string(text, "otio_json")
    except Exception as e:  # OpenTimelineIO's own errors have no common base
        raise Invalid("It isn't an OpenTimelineIO file JIG can read: {error}", error=str(e)) from e
    if not isinstance(timeline, otio.schema.Timeline):
        raise Invalid("It isn't a timeline: an .otio sequence holds one")
    return from_timeline(timeline, folder)


def from_timeline(timeline: Any, folder: Path, rate: float = 0) -> Sequence:
    """A sequence from an OpenTimelineIO timeline, JIG's or another editor's (an edit decision
    list's, `lists.py`), at `rate` when it doesn't say its own."""
    meta = _plain(timeline.metadata)
    own = meta.pop("jig", {}) or {}
    start = timeline.global_start_time
    rate = float(own.get("frame_rate") or (start.rate if start else 0) or rate or 24.0)
    seq = Sequence(
        name=timeline.name or "",
        frame_rate=rate,
        width=int(own.get("width", 0)),
        height=int(own.get("height", 0)),
        start=int(own.get("start", 0)),
        end=own.get("end"),
        tempo=float(own.get("tempo", 120.0)),
        steps_per_beat=int(own.get("steps_per_beat", 4)),
        origin=_frames(start, rate) if start else 0,
        extra=meta,
    )
    counted = {True: 0, False: 0}  # each section's tracks so far
    for n, track in enumerate(timeline.tracks, 1):
        if not isinstance(track, otio.schema.Track):
            raise Invalid("Track {n} holds a stack, which JIG doesn't edit yet", n=n)
        audio = track.kind == otio.schema.TrackKind.Audio
        counted[audio] += 1
        channel = counted[audio]
        items = list(track)
        for i, item in enumerate(items):
            if isinstance(item, otio.schema.Clip):
                if _empty(item, rate):
                    # A clip of no frames or fewer can't be drawn, played or cut: it's left out and
                    # the rest of the sequence opens (a warning in Info names it).
                    log.warning(
                        "Left out %s in channel %d of the sequence, which lasts no frames",
                        item.name or "a clip",
                        channel,
                    )
                    continue
                seq.strips.append(_strip(seq, item, channel, audio, folder))
                dissolved = i > 1 and isinstance(items[i - 1], otio.schema.Transition)
                _clip_markers(seq, item, items[i - 2] if dissolved else None)
            elif isinstance(item, otio.schema.Transition):
                _transition(seq, item, items, i)
            elif not isinstance(item, otio.schema.Gap):
                raise Invalid(
                    "Track {n} holds a {kind}, which JIG doesn't edit yet",
                    n=n,
                    kind=type(item).__name__,
                )
    for marker in timeline.tracks.markers:
        seq.markers.append(_marker(seq, marker))
    return seq


def _empty(clip: Any, rate: float) -> bool:
    """Whether a clip lasts no frames, or fewer."""
    return _frames(clip.trimmed_range().duration, rate) < 1


def _strip(seq: Sequence, clip: Any, channel: int, audio: bool, folder: Path) -> Strip:
    rate = seq.frame_rate
    meta = _plain(clip.metadata)
    own = meta.pop("jig", {}) or {}
    trimmed = clip.trimmed_range()
    ref = clip.media_reference
    source, colour = None, ""
    if isinstance(ref, otio.schema.GeneratorReference):
        kind = "colour"
        colour = str((_plain(ref.parameters) or {}).get("colour", "#000000"))
    else:
        if isinstance(ref, otio.schema.ExternalReference):
            source = str(_path(ref.target_url, folder))
        picture = bool(source) and Path(source or "").suffix.lower().lstrip(".") in PICTURES
        kind = "sound" if audio else "image" if picture else "movie"
    if not audio and own.get("kind") in ("movie", "image", "colour"):
        kind = own["kind"]
    length = _frames(trimmed.duration, rate)
    if length < 1:
        # A clip of no frames or fewer can't be drawn, played or cut: say which, rather than
        # showing a strip that runs backwards.
        raise Invalid(
            "{name} in channel {channel} lasts {frames} frames: a clip lasts at least one",
            name=clip.name or source or kind,
            channel=channel,
            frames=length,
        )
    return Strip(
        id=str(own.get("id") or seq.new_id("strip")),
        kind=kind,
        channel=channel,
        start=_frames(clip.range_in_parent().start_time, rate),
        length=length,
        name=clip.name or "",
        source=source,
        offset=0 if kind in ("image", "colour") else _frames(trimmed.start_time, rate),
        colour=colour,
        volume=float(own.get("volume", 1.0)),
        mute=bool(own.get("mute", not clip.enabled)),
        link=own.get("link"),
        media_length=int(own.get("media_length", 0)),
        extra=meta,
    )


def _clip_markers(seq: Sequence, clip: Any, before: Any) -> None:
    """Another editor's markers on a clip, in its media's time, as the sequence's: JIG keeps its
    own on the sequence. One a cross-dissolve's list repeats from the clip before it (CMX 3600's
    adapter writes the outgoing clip's notes again under the dissolve) is left out."""
    if not len(clip.markers):
        return
    s = seq.strips[-1]
    into = clip.trimmed_range().start_time
    repeated = set()
    if isinstance(before, otio.schema.Clip):
        repeated = {(m.name, m.marked_range.start_time.to_frames()) for m in before.markers}
    for marker in clip.markers:
        if (marker.name, marker.marked_range.start_time.to_frames()) in repeated:
            continue
        m = _marker(seq, marker)
        m.frame = s.start + _frames(marker.marked_range.start_time - into, seq.frame_rate)
        if s.start <= m.frame < s.end:
            seq.markers.append(m)


def _path(url: str, folder: Path) -> Path:
    """A clip's file: relative to the sequence's folder, or a `file:` URL's path, another
    machine's share (`file://host/share/…`) kept as `//host/share/…`."""
    if url.startswith("file:"):
        parsed = urlparse(url)
        host = unquote(parsed.netloc)
        path = unquote(parsed.path)
        if host and host.lower() != "localhost":
            return Path(f"//{host}{path}")
        return Path(path)
    return Path(os.path.normpath(folder / url))


def target(source: str, folder: Path) -> str:
    """A strip's file as a clip's address: relative to the sequence's folder, or a share's
    `//host/share/…` as the `file:` URL it was read from."""
    if source.startswith("//") and not source.startswith("///"):
        return "file:" + quote(source)
    return os.path.relpath(source, folder).replace(os.sep, "/")


def _transition(seq: Sequence, item: Any, items: list[Any], i: int) -> None:
    """A dissolve between the clips either side of it; a strip's id is known once its clip is
    read, so the one after it is read first."""
    before: Any = items[i - 1] if i else None
    after: Any = items[i + 1] if i + 1 < len(items) else None
    if not isinstance(before, otio.schema.Clip) or not isinstance(after, otio.schema.Clip):
        return  # a dissolve from or to a gap: nothing JIG draws
    if _empty(before, seq.frame_rate) or _empty(after, seq.frame_rate):
        return  # a clip left out, so no dissolve to or from it
    a = seq.strips[-1]
    own = _plain(after.metadata).get("jig", {}) or {}
    b_id = str(own.get("id") or seq.new_id("strip"))
    after.metadata["jig"] = {**own, "id": b_id}
    meta = _plain(item.metadata).get("jig", {}) or {}
    seq.transitions.append(
        Transition(
            id=str(meta.get("id") or seq.new_id("transition")),
            a=a.id,
            b=b_id,
            before=_frames(item.in_offset, seq.frame_rate),
            after=_frames(item.out_offset, seq.frame_rate),
        )
    )


def _marker(seq: Sequence, marker: Any) -> Marker:
    meta = _plain(marker.metadata)
    own = meta.pop("jig", {}) or {}
    colour = str(marker.color or "red").lower()
    return Marker(
        id=str(own.get("id") or seq.new_id("marker")),
        name=marker.name or "",
        frame=_frames(marker.marked_range.start_time, seq.frame_rate),
        colour=colour if colour in MARKER_COLOURS else "red",
        run=run if isinstance(run := own.get("run"), dict) else None,
        allowed=str(own.get("allowed") or ""),
        extra=meta,
    )


def written(seq: Sequence, folder: Path) -> str:
    """A sequence as an `.otio` file's text, its files' paths relative to `folder`."""
    rate = seq.frame_rate
    own: dict[str, Any] = {
        "frame_rate": rate,
        "width": seq.width,
        "height": seq.height,
        "start": seq.start,
        "end": seq.end,
        "tempo": seq.tempo,
        "steps_per_beat": seq.steps_per_beat,
    }
    timeline = otio.schema.Timeline(name=seq.name, global_start_time=RT(seq.origin, rate))
    timeline.metadata.update({**seq.extra, "jig": own})
    out_of = {t.a: t for t in seq.transitions}
    lanes = [(True, c) for c in range(1, seq.channels(True) + 1)]
    lanes += [(False, c) for c in range(1, seq.channels(False) + 1)]
    for picture, channel in lanes:
        strips = seq.in_channel(picture, channel)
        kind = otio.schema.TrackKind.Video if picture else otio.schema.TrackKind.Audio
        track = otio.schema.Track(name=f"{'V' if picture else 'A'}{channel}", kind=kind)
        at = 0
        for s in strips:
            if s.start > at:
                track.append(otio.schema.Gap(source_range=TR(RT(0, rate), RT(s.start - at, rate))))
            track.append(_clip(s, rate, folder))
            at = s.end
            t = out_of.get(s.id)
            if t is not None:
                track.append(
                    otio.schema.Transition(
                        name="Cross",
                        transition_type=otio.schema.TransitionTypes.SMPTE_Dissolve,
                        in_offset=RT(t.before, rate),
                        out_offset=RT(t.after, rate),
                        metadata={"jig": {"id": t.id}},
                    )
                )
        timeline.tracks.append(track)
    for m in seq.markers:
        marker = otio.schema.Marker(
            name=m.name,
            marked_range=TR(RT(m.frame, rate), RT(0, rate)),
            color=m.colour.upper(),
        )
        mine: dict[str, Any] = {"id": m.id}
        if m.run:
            mine.update(run=m.run, allowed=m.allowed)
        marker.metadata.update({**m.extra, "jig": mine})
        timeline.tracks.markers.append(marker)
    return otio.adapters.write_to_string(timeline, "otio_json")


def _clip(s: Strip, rate: float, folder: Path) -> Any:
    own: dict[str, Any] = {"id": s.id, "kind": s.kind}
    if s.volume != 1:
        own["volume"] = s.volume
    if s.link:
        own["link"] = s.link
    if s.media_length:
        own["media_length"] = s.media_length
    if s.kind == "colour":
        ref: Any = otio.schema.GeneratorReference(
            name=s.colour, generator_kind=SOLID, parameters={"colour": s.colour}
        )
    else:
        ref = otio.schema.ExternalReference(target_url=target(s.source or "", folder))
    clip = otio.schema.Clip(
        name=s.name,
        media_reference=ref,
        source_range=TR(RT(s.offset, rate), RT(s.length, rate)),
    )
    clip.enabled = not s.mute
    clip.metadata.update({**s.extra, "jig": own})
    return clip
