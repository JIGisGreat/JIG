"""The Notes socket's value (docs/nodes/notes.md#notes): notes as a list, each its pitch, where it
starts and how long it lasts in steps, how hard it's played and its channel, as MIDI has them.

A note is `{"pitch": 60, "start": 0, "length": 4, "velocity": 100, "channel": 1}`: pitch a MIDI
note number, 60 middle C (C4), or its name; start and length in steps, which a sequence's Tempo
and Steps per Beat make seconds (docs/editors/timeline.md#frames-seconds-or-steps); velocity
from 1 to 127; channel from 1 to 16, 10 being General MIDI's drums."""

from __future__ import annotations

import json
import math
import re
from typing import Any

from ..messages import Said, quoted


class Invalid(Said, ValueError):
    """Notes that can't be what was given."""


FIELDS = ("pitch", "start", "length", "velocity", "channel")
DEFAULTS = {"start": 0.0, "length": 1.0, "velocity": 100, "channel": 1}
# More than a long piece has, to keep a value from a model or a file a size to work on.
MOST = 100_000
DRUMS = 10
_LETTERS = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
_NAME = re.compile(r"([A-Ga-g])([#b♯♭]?)(-?\d+)")


def pitch_of(value: Any) -> int:
    """A pitch as a MIDI note number, from a number or a name with its octave, C4 being 60
    (middle C) as scientific pitch has it: `F#3`, `Bb2`, `c-1` (0)."""
    if isinstance(value, bool):
        raise Invalid("A note's pitch is a number from 0 to 127 or a name such as C4")
    if isinstance(value, str):
        text = value.strip()
        found = _NAME.fullmatch(text)
        if found:
            letter, accidental, octave = found.groups()
            shift = {"#": 1, "♯": 1, "b": -1, "♭": -1}.get(accidental, 0)
            value = _LETTERS[letter.lower()] + shift + (int(octave) + 1) * 12
        elif re.fullmatch(r"\d+", text):
            value = int(text)
        else:
            raise Invalid("{pitch} isn't a note's name, such as C4 or F#3", pitch=repr(value))
    if not isinstance(value, int | float) or value != int(value) or not 0 <= value <= 127:
        raise Invalid("A note's pitch is from 0 to 127 (C-1 to G9), not {pitch}", pitch=value)
    return int(value)


def name_of(pitch: int) -> str:
    """A MIDI note number's name, with sharps: 60 is C4."""
    return f"{_NAMES[pitch % 12]}{pitch // 12 - 1}"


def _number(note: dict[str, Any], key: str) -> float:
    v = note.get(key, DEFAULTS[key])
    if isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(v):
        # The field as it's typed, an id, quoted
        # (docs/architecture/i18n/engine.md#the-engines-messages).
        raise Invalid("A note's {field} is a number, not {value}", field=quoted(key), value=repr(v))
    return float(v)


def note(value: Any) -> dict[str, Any]:
    """One note made whole and checked, what it leaves out its default."""
    if not isinstance(value, dict):
        raise Invalid("A note is an object with its pitch, start, length, velocity and channel")
    unknown = sorted(set(value) - set(FIELDS))
    if unknown:
        raise Invalid(
            "A note has no {field}: it takes {fields}",
            field=unknown[0],
            fields=", ".join(FIELDS),
        )
    if "pitch" not in value:
        raise Invalid("A note needs its pitch, a number from 0 to 127 or a name such as C4")
    start, length = _number(value, "start"), _number(value, "length")
    velocity, channel = _number(value, "velocity"), _number(value, "channel")
    if start < 0 or length <= 0:
        raise Invalid("A note starts at step 0 or later and lasts more than 0 steps")
    if velocity != int(velocity) or not 1 <= velocity <= 127:
        raise Invalid("A note's velocity is a whole number from 1 to 127")
    if channel != int(channel) or not 1 <= channel <= 16:
        raise Invalid("A note's channel is a whole number from 1 to 16")
    return {
        "pitch": pitch_of(value["pitch"]),
        "start": round(start, 4),
        "length": round(length, 4),
        "velocity": int(velocity),
        "channel": int(channel),
    }


def normalize(value: Any) -> list[dict[str, Any]]:
    """Notes from JSON, a list of notes or its text (one note alone is a list of one), each made
    whole and checked, in order of when they start, then pitch; an `Invalid` for anything else."""
    if isinstance(value, str):
        try:
            value = json.loads(value) if value.strip() else []
        except json.JSONDecodeError as e:
            raise Invalid("Notes are a JSON list of notes: {error}", error=str(e)) from e
    if value is None:
        return []
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list | tuple):
        raise Invalid("Notes are a list of notes, each with its pitch, start and length")
    if len(value) > MOST:
        raise Invalid("Notes are at most {most} notes", most=MOST)
    return sorted((note(n) for n in value), key=lambda n: (n["start"], n["pitch"], n["channel"]))


def extent(notes: list[dict[str, Any]]) -> float:
    """Where the last note ends, in steps."""
    return max((n["start"] + n["length"] for n in notes), default=0.0)
