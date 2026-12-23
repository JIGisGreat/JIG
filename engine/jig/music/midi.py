"""MIDI files (docs/nodes/notes.md#midi-files), read and written with `mido`: notes in steps,
counted from the file's beats at a number of steps per beat.

A file's notes are its Note On and Note Off pairs in every track, each Note Off ending the
earliest of its pitch and channel still playing; one never ended ends with its track. Its tempo
is its first Set Tempo (120 without one); later changes aren't followed, as notes play at the
tempo they're given. One written is a type 1 file: a track for the tempo and 4/4, then a track
per channel, named so, 960 ticks a beat."""

from __future__ import annotations

import io
from collections import defaultdict
from pathlib import Path
from typing import Any

import mido

from .notes import MOST, Invalid, extent

EXTENSIONS = (".mid", ".midi")
TEMPO = 120.0
TICKS = 960


def is_midi(path: str | Path) -> bool:
    return Path(path).suffix.lower() in EXTENSIONS


def _opened(data: bytes, name: str) -> mido.MidiFile:
    try:
        return mido.MidiFile(file=io.BytesIO(data), clip=True)
    except (OSError, EOFError, ValueError, KeyError, IndexError) as e:
        why = str(e) or "it ends too soon"
        raise Invalid("{name} isn't a MIDI file JIG reads: {error}", name=name, error=why) from e


def read(data: bytes, name: str, steps_per_beat: int = 4) -> dict[str, Any]:
    """A MIDI file's notes, in steps at `steps_per_beat`, its tempo, and its length in beats
    (its longest track's) and in steps."""
    if not 1 <= steps_per_beat <= 64:
        raise Invalid("Steps per Beat is from 1 to 64")
    mid = _opened(data, name)
    if not mid.tracks:
        # A file JIG or any program writes has a track, if only its tempo's: none is a header
        # alone, or one whose count of tracks is wrong.
        raise Invalid("{name} isn't a MIDI file JIG reads: it has no tracks", name=name)
    per = mid.ticks_per_beat or 480
    tempo, notes, end = None, [], 0
    for track in mid.tracks:
        tick = 0
        playing: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)

        def ended(at: int, key: tuple[int, int], started: tuple[int, int]) -> None:
            begun, velocity = started
            if at > begun:
                if len(notes) >= MOST:
                    raise Invalid("{name} has more than {most} notes", name=name, most=MOST)
                notes.append(
                    {
                        "pitch": key[1],
                        "start": round(begun / per * steps_per_beat, 4),
                        # At least what a note's length is rounded to, so a tick at a fine
                        # resolution isn't rounded to none.
                        "length": max(0.0001, round((at - begun) / per * steps_per_beat, 4)),
                        "velocity": max(1, velocity),
                        "channel": key[0] + 1,
                    }
                )

        for msg in track:
            tick += msg.time
            if msg.type == "set_tempo" and tempo is None:
                tempo = round(mido.tempo2bpm(msg.tempo), 3)
            elif msg.type == "note_on" and msg.velocity > 0:
                playing[(msg.channel, msg.note)].append((tick, msg.velocity))
            elif msg.type in ("note_off", "note_on"):
                waiting = playing.get((msg.channel, msg.note))
                if waiting:
                    ended(tick, (msg.channel, msg.note), waiting.pop(0))
        for key, waiting in playing.items():
            for started in waiting:
                ended(tick, key, started)
        end = max(end, tick)
    notes.sort(key=lambda n: (n["start"], n["pitch"], n["channel"]))
    beats = max(end / per, extent(notes) / steps_per_beat)
    return {
        "notes": notes,
        "tempo": tempo or TEMPO,
        "beats": round(beats, 4),
        "steps": round(beats * steps_per_beat, 4),
    }


def write(
    notes: list[dict[str, Any]], tempo: float = TEMPO, steps_per_beat: int = 4, steps: float = 0
) -> bytes:
    """Notes, already checked (`notes.normalize`), as a type 1 MIDI file's bytes, `steps` long
    (where the last note ends when that's later), so a pattern's rests at its end are kept."""
    if not 0 < tempo <= 1000 or not 1 <= steps_per_beat <= 64:
        raise Invalid("Tempo is more than 0 and at most 1000, Steps per Beat from 1 to 64")
    if steps < 0:
        raise Invalid("Length is in steps, 0 or more")
    ticks = TICKS / steps_per_beat
    end = round(max(steps, extent(notes)) * ticks)
    mid = mido.MidiFile(type=1, ticks_per_beat=TICKS)
    head = mido.MidiTrack()
    head.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(tempo), time=0))
    head.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    head.append(mido.MetaMessage("end_of_track", time=end))
    mid.tracks.append(head)
    for channel in sorted({n["channel"] for n in notes}):
        track = mido.MidiTrack()
        track.append(mido.MetaMessage("track_name", name=f"Channel {channel}", time=0))
        # Each note's start and end, an end before a start at the same tick.
        events = []
        for n in notes:
            if n["channel"] != channel:
                continue
            on = round(n["start"] * ticks)
            off = max(on + 1, round((n["start"] + n["length"]) * ticks))
            events.append((on, 1, "note_on", n["pitch"], n["velocity"]))
            events.append((off, 0, "note_off", n["pitch"], 0))
        events.sort()
        last = 0
        for at, _, kind, pitch, velocity in events:
            track.append(
                mido.Message(
                    kind, channel=channel - 1, note=pitch, velocity=velocity, time=at - last
                )
            )
            last = at
        track.append(mido.MetaMessage("end_of_track", time=max(0, end - last)))
        mid.tracks.append(track)
    out = io.BytesIO()
    mid.save(file=out)
    return out.getvalue()
