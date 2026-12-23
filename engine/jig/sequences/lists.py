"""Edit decision lists (docs/nodes/sequences.md#edit-decision-lists): a sequence written for
another editor, as OpenTimelineIO or as CMX 3600 through `otio-cmx3600-adapter`, with what CMX
3600 can't hold said; and a list from another editor read as a sequence, its files found among
the files by name or reel."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import opentimelineio as otio

from ..media.encoding import MEDIA_EXTENSIONS
from ..media.recipes import PICTURES
from ..messages import Listed, Message, counted
from .files import RT, TR, from_timeline, read, target, written
from .model import Invalid, Sequence, Strip

FORMATS = ("otio", "cmx_3600")
EXTENSIONS = {"otio": ".otio", "cmx_3600": ".edl"}
LISTS = (".otio", ".edl")
# CMX 3600's reel names: eight letters and digits, as the adapter writes them.
REEL = 8
# The files looked through for a list's reels, at most.
MOST_FILES = 20000
BLACK = "black"


def exported(seq: Sequence, folder: Path, fmt: str) -> tuple[str, list[Message]]:
    """A sequence as a list's text for a file in `folder`, its files' paths relative to it, and
    what the list left out."""
    if fmt not in FORMATS:
        raise Invalid("Format is otio or cmx_3600, not {format}", format=repr(fmt))
    if fmt == "otio":
        return written(seq, folder), []
    return _cmx(seq, folder)


def _reels(strips: list[Strip]) -> tuple[dict[str, str], list[Message]]:
    """Each file's reel, its name's letters and digits, eight at most and none shared; and the
    files whose reel isn't their name."""
    reels: dict[str, str] = {}
    used: set[str] = set()
    renamed: list[Message] = []
    for s in strips:
        if not s.source or s.source in reels:
            continue
        stem = Path(s.source).stem
        base = re.sub(r"[^A-Za-z0-9]", "", stem)[:REEL] or "REEL"
        reel, n = base, 1
        while reel.upper() in used or reel.upper() in ("BL", "BLACK", "BARS", "AX"):
            n += 1
            reel = base[: REEL - len(str(n))] + str(n)
        used.add(reel.upper())
        reels[s.source] = reel
        if reel != stem:
            renamed.append(Message("{file} as {reel}", file=Path(s.source).name, reel=reel))
    return reels, renamed


def _cmx(seq: Sequence, folder: Path) -> tuple[str, list[Message]]:
    """CMX 3600: V1's strips shown, its cross-dissolves and the markers on them; a colour strip
    black and a gap before the first strip black, so the record times hold."""
    rate = seq.frame_rate
    left: list[Message] = []
    v1 = seq.in_channel(True, 1)
    shown = [s for s in v1 if not s.mute]
    if not shown:
        raise Invalid("V1 has no strips shown: CMX 3600 lists one video channel, V1")
    above = sum(1 for s in seq.strips if s.picture and s.channel > 1)
    if above:
        left.append(
            counted(
                "{n} strip above V1: CMX 3600 lists one video channel",
                "{n} strips above V1: CMX 3600 lists one video channel",
                n=above,
            )
        )
    sound = sum(1 for s in seq.strips if not s.picture)
    if sound:
        left.append(
            counted(
                "{n} sound strip: JIG lists only the picture in CMX 3600",
                "{n} sound strips: JIG lists only the picture in CMX 3600",
                n=sound,
            )
        )
    if len(v1) > len(shown):
        left.append(
            counted("{n} muted strip in V1", "{n} muted strips in V1", n=len(v1) - len(shown))
        )
    if any(s.kind == "colour" and s.colour.lower() != "#000000" for s in shown):
        left.append(Message("Colour strips are listed as black: CMX 3600 has no colours"))
    reels, renamed = _reels(shown)
    if renamed:
        left.append(
            Message("Reels are named in eight letters and digits: {files}", files=Listed(renamed))
        )
    ids = {s.id for s in shown}
    into = {t.b: t for t in seq.transitions if t.a in ids and t.b in ids}
    out_of = {t.a: t for t in into.values()}
    timeline = otio.schema.Timeline(name=seq.name)
    track = otio.schema.Track(name="V1", kind=otio.schema.TrackKind.Video)
    clips: dict[str, Any] = {}
    at = 0
    for s in shown:
        if s.start > at:
            gap = TR(RT(0, rate), RT(s.start - at, rate))
            track.append(_black("Black", gap) if at == 0 else otio.schema.Gap(source_range=gap))
        t = into.get(s.id)
        handle = t.before if t else 0
        clips[s.id] = clip = _cmx_clip(s, rate, folder, reels, handle)
        track.append(clip)
        at = s.end
        t = out_of.get(s.id)
        if t is not None:
            after = shown[shown.index(s) + 1] if s is not shown[-1] else None
            before, length = t.before, t.length
            if after is not None and after.kind == "movie" and after.offset < before:
                # The adapter starts the incoming clip that much earlier in its file.
                before = after.offset
                left.append(
                    Message(
                        "The cross-dissolve into {name} starts at the cut: its file has no "
                        "frames before it",
                        name=after.name or after.id,
                    )
                )
            track.append(
                otio.schema.Transition(
                    transition_type=otio.schema.TransitionTypes.SMPTE_Dissolve,
                    in_offset=RT(before, rate),
                    out_offset=RT(length - before, rate),
                )
            )
    off = 0
    for m in seq.markers:
        on = next((s for s in shown if s.start <= m.frame < s.end), None)
        if on is None:
            off += 1
            continue
        clip = clips[on.id]
        clip.markers.append(
            otio.schema.Marker(
                name=m.name,
                marked_range=TR(
                    clip.source_range.start_time + RT(m.frame - on.start, rate), RT(0, rate)
                ),
                color=m.colour.upper(),
            )
        )
    if off:
        left.append(
            counted(
                "{n} marker away from V1's strips: CMX 3600 keeps markers on its events",
                "{n} markers away from V1's strips: CMX 3600 keeps markers on its events",
                n=off,
            )
        )
    timeline.tracks.append(track)
    try:
        text = otio.adapters.write_to_string(
            timeline, "cmx_3600", rate=rate, style="avid", reelname_len=REEL
        )
    except Exception as e:  # the adapter's errors have no common base
        raise Invalid("CMX 3600 can't list it: {error}", error=str(e)) from e
    return text, left


def _black(name: str, span: Any) -> Any:
    clip = otio.schema.Clip(
        name=name,
        media_reference=otio.schema.GeneratorReference(generator_kind=BLACK),
        source_range=span,
    )
    clip.metadata["cmx_3600"] = {"reel": "BL"}
    return clip


def _cmx_clip(s: Strip, rate: float, folder: Path, reels: dict[str, str], handle: int) -> Any:
    """A strip as the list's clip; a still starts `handle` frames into its source, so a
    cross-dissolve into it has frames before it to start from."""
    start = s.offset if s.kind == "movie" else handle
    span = TR(RT(start, rate), RT(s.length, rate))
    if s.kind == "colour":
        return _black(s.name or "Colour", span)
    url = target(s.source or "", folder)
    clip = otio.schema.Clip(
        name=s.name or Path(url).name,
        media_reference=otio.schema.ExternalReference(target_url=url),
        source_range=span,
    )
    clip.metadata["cmx_3600"] = {"reel": reels[s.source or ""]}
    return clip


def read_list(text: str, suffix: str, folder: Path, rate: float) -> Sequence:
    """A list from another editor as a sequence: an `.otio` file, or a CMX 3600 `.edl` at
    `rate`, which it doesn't say. Its files' paths are made full from `folder`; `find_reels`
    finds those it doesn't name."""
    if suffix != ".edl":
        return read(text, folder)
    try:
        timeline = otio.adapters.read_from_string(
            text, "cmx_3600", rate=rate, ignore_timecode_mismatch=True
        )
    except Exception as e:  # the adapter's errors have no common base
        raise Invalid("It isn't a CMX 3600 list JIG can read: {error}", error=str(e)) from e
    for track in timeline.tracks:
        for i, item in enumerate(list(track)):
            if not isinstance(item, otio.schema.Clip):
                continue
            ref = item.media_reference
            if isinstance(ref, otio.schema.GeneratorReference) and ref.generator_kind == BLACK:
                # Black, BL, is nothing there.
                track[i] = otio.schema.Gap(source_range=item.trimmed_range())
            else:
                _incoming(item)
    return from_timeline(timeline, folder, rate)


def _incoming(clip: Any) -> None:
    """The file of a cross-dissolve's incoming clip, from its TO comment: the adapter gives it
    the outgoing clip's."""
    for note in (clip.metadata.get("cmx_3600") or {}).get("comments") or []:
        found = re.match(r"TO (?:CLIP|FILE):\s*(.+)", str(note))
        if found:
            clip.media_reference = otio.schema.ExternalReference(target_url=found.group(1).strip())


def _keys(name: str) -> list[str]:
    stem = Path(name).stem
    return [name.lower(), stem.lower(), re.sub(r"[^A-Za-z0-9]", "", stem)[:REEL].lower()]


def _index(places: list[Path]) -> dict[str, Path]:
    """Media and pictures under each place by their names, stems and reels, the first place's
    first, looking through `MOST_FILES` at most."""
    found: dict[str, Path] = {}
    seen = 0
    usable = MEDIA_EXTENSIONS | PICTURES
    walked: set[str] = set()  # a place inside another is looked through once
    for place in places:
        for root, dirs, names in os.walk(place):
            if os.path.realpath(root) in walked:
                dirs[:] = []
                continue
            walked.add(os.path.realpath(root))
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for name in sorted(names):
                seen += 1
                if seen > MOST_FILES:
                    return found
                if Path(name).suffix.lower().lstrip(".") in usable:
                    for key in _keys(name):
                        if key:
                            found.setdefault(key, Path(root) / name)
    return found


def find_reels(seq: Sequence, places: list[Path]) -> None:
    """Find each strip's file that isn't where the list says, by its file's name, its name or
    its reel, beside the list first and then among the files. Refuse when one isn't found."""
    lost = [
        s for s in seq.strips if s.kind != "colour" and not (s.source and Path(s.source).is_file())
    ]
    if not lost:
        return
    index = _index(places)
    unfound: list[str] = []
    for s in lost:
        reel = str((s.extra.get("cmx_3600") or {}).get("reel") or "")
        names = [Path(s.source).name if s.source else "", s.name, reel]
        hit = next((index[k] for n in names if n for k in _keys(n) if k in index), None)
        if hit is None:
            unfound.append(reel or s.name or Path(s.source or "").name or s.id)
            continue
        s.source = str(hit)
        if s.picture and hit.suffix.lower().lstrip(".") in PICTURES:
            s.kind, s.offset = "image", 0
    if unfound:
        raise Invalid(
            "Not found beside the list or among the files, by name or reel: {reels}",
            reels=Listed(unfound),
        )
