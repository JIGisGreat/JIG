"""The edits to a sequence (docs/nodes/sequences.md#editing), each on a `Sequence` held whole
and checked after (`model.check`), as Blender's Video Sequencer makes them: strips added where
there's room, moved, trimmed, cut and removed with the strips added with them, and markers;
cross-dissolves are `transitions.py`'s."""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

from pydantic import ValidationError

from ..bindings import UNATTENDED, Binding, only
from ..media.sequences import CHANNELS
from ..messages import Message, Said
from .model import (
    MARKER_COLOURS,
    STILL_LENGTH,
    Invalid,
    Marker,
    Sequence,
    Strip,
    check,
)

STRIP_CHANGES = (
    "name",
    "start",
    "channel",
    "length",
    "offset",
    "mute",
    "volume",
    "colour",
    "linked",
)
SEQUENCE_CHANGES = (
    "name",
    "frame_rate",
    "width",
    "height",
    "start",
    "end",
    "tempo",
    "steps_per_beat",
)
MARKER_CHANGES = ("name", "frame", "colour", "run")


def _known(changes: dict[str, Any], known: tuple[str, ...], what: str) -> None:
    extra = [k for k in changes if k not in known]
    if extra:
        raise Invalid(
            "{what} has {extra}, which it can't change: it changes {known}",
            what=what,
            extra=", ".join(map(repr, extra)),
            known=", ".join(known),
        )


def _whole(value: Any, name: str) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError, OverflowError):
        raise Invalid("{name} is a whole number of frames", name=name) from None


def _number(value: Any, name: str) -> float:
    """A finite number, or Invalid naming the field, as a bad value from a node or the API is."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = math.nan
    if isinstance(value, bool) or not math.isfinite(number):
        raise Invalid("{name} is a number", name=name)
    return number


def _flag(value: Any, name: str) -> bool:
    """True or false, as a boolean or as the text "true" or "false"."""
    if isinstance(value, str) and value.strip().lower() in ("true", "false"):
        return value.strip().lower() == "true"
    if not isinstance(value, bool):
        raise Invalid("{name} is true or false", name=name)
    return value


def ids(value: Any) -> list[str]:
    """Strips', transitions' or markers' ids: a list, or text with commas."""
    if isinstance(value, str):
        value = value.split(",")
    if not isinstance(value, list | tuple):
        raise Invalid("Give ids as a list, from Sequence Info")
    return [str(v).strip() for v in value if str(v).strip()]


# ── Strips ─────────────────────────────────────────────────────────────────────


def place(seq: Sequence, kinds: list[str], start: int, length: int, channel: int) -> int:
    """The lowest channel number from `channel` up with room from `start` for `length` frames
    in each section a strip goes in: a movie's video channel and its sound's audio channel of
    the same number, as V1 and A1 are, or as Blender puts a strip added where another is."""
    sections = {kind != "sound" for kind in kinds}
    for c in range(channel, CHANNELS + 1):
        if all(seq.free(picture, c, start, start + length) for picture in sections):
            return c
    raise Invalid(
        "There's no room from channel {channel} up at frame {start}", channel=channel, start=start
    )


def add_strips(
    seq: Sequence,
    kinds: list[str],
    *,
    channel: int,
    start: int,
    length: int,
    offset: int = 0,
    source: str | None = None,
    colour: str = "",
    name: str = "",
    media_length: int = 0,
) -> list[Strip]:
    """Strips of a file or a colour, a movie's sound in the audio channel numbered as its video
    channel, linked so they move together. `start` -1 is after the last strip; `length` 0 is the
    rest of the file from `offset`, or Blender's 25 frames for a picture or a colour."""
    if start < 0:
        start = seq.last
    if offset < 0:
        raise Invalid("Offset is frames into the file, 0 or more")
    if not length:
        length = media_length - offset if media_length and kinds[0] != "image" else STILL_LENGTH
    if length < 1:
        raise Invalid(
            "Offset is past the end of the file, {frames} frames long", frames=media_length
        )
    at = place(seq, kinds, start, length, max(1, channel))
    link = seq.new_id("link") if len(kinds) > 1 else None
    made = []
    for kind in kinds:
        s = Strip(
            id=seq.new_id("strip"),
            kind=kind,
            channel=at,
            start=start,
            length=length,
            name=name,
            source=source if kind != "colour" else None,
            offset=offset if kind in ("movie", "sound") else 0,
            colour=colour,
            link=link,
            media_length=media_length if kind in ("movie", "sound") else 0,
        )
        seq.strips.append(s)
        made.append(s)
    check(seq)
    return made


def _chosen(seq: Sequence, given: Iterable[str]) -> list[Strip]:
    """The strips named and those linked with them, each once."""
    found: dict[str, Strip] = {}
    for sid in given:
        for s in seq.linked(sid):
            found[s.id] = s
    return list(found.values())


def change_strips(
    seq: Sequence, given: list[str], *, move: int = 0, channels: int = 0, changes: dict[str, Any]
) -> list[Strip]:
    """Move strips by frames and channels, as G moves them, and set their fields: Start
    (moving them so the first named starts there), Length and Offset reach the strips linked
    with them, and Linked false unlinks them, true links them. Strips moved or trimmed onto
    others are shuffled to the nearest channels above with room, as Blender's are (`_shuffle`)."""
    _known(changes, STRIP_CHANGES, "Changes")
    if not given:
        raise Invalid("Give the strips to change, their ids from Sequence Info")
    named = [seq.strip(sid) for sid in given]
    if "linked" in changes:
        changes = {**changes, "linked": _flag(changes["linked"], "Linked")}
    if changes.get("linked") is False:
        for s in named:
            for x in seq.linked(s.id):
                x.link = None
    elif changes.get("linked") is True and len(named) > 1:
        link = seq.new_id("link")
        for s in _chosen(seq, given):
            s.link = link
    chosen = _chosen(seq, given)
    # Start moves them all so the first named starts there.
    delta = _whole(changes["start"], "Start") - named[0].start if "start" in changes else 0
    for s in chosen:
        s.start += move + delta
        s.channel += channels
        for k in ("length", "offset"):
            if k in changes:
                setattr(s, k, _whole(changes[k], k.title()))
        if s in named:
            if "channel" in changes:
                s.channel = _whole(changes["channel"], "Channel")
            if "name" in changes:
                s.name = str(changes["name"] or "")
            if "mute" in changes:
                s.mute = _flag(changes["mute"], "Mute")
            if "volume" in changes:
                s.volume = _number(changes["volume"], "Volume")
            if "colour" in changes and s.kind == "colour":
                s.colour = str(changes["colour"])
    if move or channels or any(k in changes for k in ("start", "channel", "length", "offset")):
        _shuffle(seq, chosen)
    check(seq)
    return chosen


def _shuffle(seq: Sequence, moved: list[Strip]) -> None:
    """Strips moved or trimmed onto others go up together, a channel at a time in each section,
    to the first channels where none overlaps a strip that stayed, as Blender's shuffle puts them.
    Strips placed where no strip may be (before frame 0, outside the channels) are left for
    `check` to refuse, as are moved strips overlapping each other."""
    if any(s.start < 0 or not 1 <= s.channel <= CHANNELS for s in moved):
        return
    mine = {s.id for s in moved}
    stayed: dict[tuple[bool, int], list[Strip]] = {}
    for o in seq.strips:
        if o.id not in mine:
            stayed.setdefault((o.picture, o.channel), []).append(o)

    def fits(up: int) -> bool:
        return not any(
            o.start < s.end and s.start < o.end
            for s in moved
            for o in stayed.get((s.picture, s.channel + up), ())
        )

    top = max(s.channel for s in moved)
    for up in range(CHANNELS - top + 1):
        if fits(up):
            for s in moved:
                s.channel += up
            return
    raise Invalid("There's no room for the strips there")


def remove_strips(seq: Sequence, given: list[str]) -> list[Strip]:
    """Remove strips and those linked with them (`check` then drops their cross-dissolves)."""
    gone = _chosen(seq, given)
    out = {s.id for s in gone}
    seq.strips = [s for s in seq.strips if s.id not in out]
    check(seq)
    return gone


def split_strips(seq: Sequence, given: list[str], frame: int) -> list[Strip]:
    """Cut strips at a frame, as K does: each strip it crosses (those named and linked with
    them, or every strip when none is named) becomes two, the right one a new strip with the
    cross-dissolve after it, linked with the right parts of those it was linked with."""
    chosen = _chosen(seq, given) if given else list(seq.strips)
    crossed = [s for s in chosen if s.start < frame < s.end]
    if not crossed:
        raise Invalid("No strip there crosses frame {frame}", frame=frame)
    links: dict[str, str] = {}
    made = []
    for s in crossed:
        right = Strip(**{**s.__dict__, "id": seq.new_id("strip"), "extra": dict(s.extra)})
        right.start = frame
        right.length = s.end - frame
        if s.kind in ("movie", "sound"):
            right.offset = s.offset + frame - s.start
        s.length = frame - s.start
        if s.link:
            right.link = links.setdefault(s.link, seq.new_id("link"))
        for t in seq.transitions:
            if t.a == s.id:
                t.a = right.id
        seq.strips.append(right)
        made.append(right)
    check(seq)
    return made


# ── Markers and the sequence ───────────────────────────────────────────────────


def _marker(seq: Sequence, mid: str) -> Marker:
    for m in seq.markers:
        if m.id == mid:
            return m
    raise Invalid("The sequence has no marker {id}: Sequence Info lists them", id=repr(mid))


def add_marker(seq: Sequence, name: str, frame: int, colour: str) -> Marker:
    """A marker, named as Blender names one when it isn't (F_01 for frame 1)."""
    if colour not in MARKER_COLOURS:
        raise Invalid("A marker's colour is one of {colours}", colours=", ".join(MARKER_COLOURS))
    m = Marker(seq.new_id("marker"), name.strip() or f"F_{frame + 1:02d}", frame, colour)
    seq.markers.append(m)
    check(seq)
    return m


def change_markers(seq: Sequence, given: list[str], move: int, changes: dict[str, Any]) -> None:
    _known(changes, MARKER_CHANGES, "Changes")
    for mid in given:
        m = _marker(seq, mid)
        m.frame += move
        if "frame" in changes:
            m.frame = _whole(changes["frame"], "Frame")
        if "name" in changes:
            m.name = str(changes["name"] or "")
        if "colour" in changes:
            m.colour = str(changes["colour"])
        if "run" in changes:
            m.run = marker_run(changes["run"])
    check(seq)


def marker_run(value: Any) -> dict[str, Any] | None:
    """What a marker runs, checked: none (null, or no workflow), or a workflow asset's key and
    its inputs' bindings, each a value or a field of the marker's event (name, frame, time,
    sequence, marker), as an automation's are (docs/automation/automations.md#inputs)."""
    if value is None or value == {}:
        return None
    if not isinstance(value, dict):
        raise Invalid("Run is an object with a workflow and its inputs, or null")
    _known(value, ("workflow", "inputs"), "Run")
    workflow = value.get("workflow")
    if not workflow:
        return None
    if not isinstance(workflow, str):
        raise Invalid("Run's workflow is a workflow asset's key")
    inputs = value.get("inputs") or {}
    if not isinstance(inputs, dict):
        raise Invalid("Run's inputs are an object, by Group Input socket id")
    try:
        found = {str(k): Binding.model_validate(v) for k, v in inputs.items()}
        only(found.values(), UNATTENDED, Message("A marker"))
    except (ValidationError, Said) as e:
        raise Invalid("Run's inputs: {error}", error=str(e)) from e
    return {"workflow": workflow, "inputs": {k: b.model_dump() for k, b in found.items()}}


def remove_markers(seq: Sequence, given: list[str]) -> int:
    for mid in given:
        _marker(seq, mid)
    before = len(seq.markers)
    seq.markers = [m for m in seq.markers if m.id not in set(given)]
    return before - len(seq.markers)


def change_sequence(seq: Sequence, changes: dict[str, Any]) -> None:
    """Its name, frame rate (its strips keep their frames, as Blender's do), size, range,
    Tempo and Steps per Beat; End 0 or null ends it with its last strip."""
    _known(changes, SEQUENCE_CHANGES, "Changes")
    if "name" in changes:
        seq.name = str(changes["name"] or "")
    for k in ("frame_rate", "tempo"):
        if k in changes:
            setattr(seq, k, _number(changes[k], k.replace("_", " ").title()))
    for k in ("width", "height", "start", "steps_per_beat"):
        if k in changes:
            setattr(seq, k, _whole(changes[k], k.replace("_", " ").title()))
    if "end" in changes:
        seq.end = _whole(changes["end"], "End") or None if changes["end"] is not None else None
    check(seq)
