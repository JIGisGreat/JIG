"""Notes written as a pattern (docs/nodes/notes.md#patterns), as a step sequencer or a tracker
has them: a line a voice, all starting together, each step a token.

- A note's name or number plays it (`C4`, `F#3`, `60`), `@` its velocity (`C4@80`), and `+`
  plays several at once (`C4+E4+G4`).
- `x` plays the line's pitch, `X` the same accented; a token of only `x`, `X`, `.` and `-` is a
  step a character, so `x...x...` is eight steps.
- `-` holds what's playing a step longer, `.` is a rest, and `|` is a bar line, which is ignored.
- A line may start with its pitch for `x`, `36: x...`, or a drum's name, which plays it on
  General MIDI's drum channel, 10: `kick: x...x...`. A line starting with `#` is a comment."""

from __future__ import annotations

import re
from typing import Any

from .notes import DRUMS, MOST, Invalid, pitch_of

# General MIDI's drums, by the names people write them.
DRUM_NAMES = {
    "kick": 36,
    "rim": 37,
    "snare": 38,
    "clap": 39,
    "hat": 42,
    "pedal": 44,
    "open": 46,
    "tom": 47,
    "low tom": 45,
    "high tom": 50,
    "crash": 49,
    "ride": 51,
    "tambourine": 54,
    "cowbell": 56,
}
_HITS = re.compile(r"[xX.\-]+")
_HEAD = re.compile(r"\s*([^:]+?)\s*:\s*(.*)")


def _head(line: str, pitch: int, channel: int) -> tuple[str, int, int]:
    """A line's own pitch for `x` and its channel, from what it starts with, and the rest."""
    found = _HEAD.fullmatch(line)
    if not found:
        return line, pitch, channel
    name, rest = found.groups()
    if name.lower() in DRUM_NAMES:
        return rest, DRUM_NAMES[name.lower()], DRUMS
    return rest, pitch_of(name), channel


def _tokens(line: str) -> list[str]:
    out = []
    for token in line.replace("|", " ").split():
        out.extend(token if _HITS.fullmatch(token) else [token])
    return out


def _chord(token: str, row: int) -> list[tuple[int, int | None]]:
    """A token's notes and each one's velocity, None for the line's."""
    out = []
    for part in token.split("+"):
        name, _, velocity = part.partition("@")
        try:
            pitch = pitch_of(name)
        except Invalid as e:
            raise Invalid(
                "Line {line}: {token} isn't a note, x, X, - or .", line=row, token=token
            ) from e
        if velocity and not (velocity.isdigit() and 1 <= int(velocity) <= 127):
            raise Invalid("Line {line}: a velocity after @ is from 1 to 127", line=row)
        out.append((pitch, int(velocity) if velocity else None))
    return out


def pattern(
    text: str,
    *,
    pitch: int = 60,
    velocity: int = 100,
    accent: int = 127,
    step: float = 1.0,
    start: float = 0.0,
    repeat: int = 1,
    channel: int = 1,
) -> tuple[list[dict[str, Any]], float]:
    """A pattern's notes, each token `step` steps long, from `start`, `repeat` times, and where
    they end, in steps."""
    if step <= 0 or start < 0 or repeat < 1:
        raise Invalid("Step Length is more than 0, Start 0 or more and Repeat 1 or more")
    step, start = float(step), float(start)
    voices: list[tuple[list[str], int, int, int]] = []
    for row, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        rest, own, chan = _head(line, pitch, channel)
        voices.append((_tokens(rest), own, chan, row))
    once: list[dict[str, Any]] = []
    steps = 0
    for tokens, own, chan, row in voices:
        steps = max(steps, len(tokens))
        held: list[dict[str, Any]] = []
        for i, token in enumerate(tokens):
            if token == "-":
                for n in held:
                    n["length"] += step
                continue
            held = []
            if token == ".":
                continue
            if token in ("x", "X"):
                chord = [(own, accent if token == "X" else None)]
            else:
                chord = _chord(token, row)
            for p, v in chord:
                n = {"pitch": p, "start": i * step, "length": step, "velocity": v or velocity}
                held.append(n | {"channel": chan})
            once.extend(held)
    span = steps * step
    if len(once) * repeat > MOST:
        raise Invalid("Notes are at most {most} notes", most=MOST)
    notes = [
        {**n, "start": round(start + k * span + n["start"], 4), "length": round(n["length"], 4)}
        for k in range(repeat)
        for n in once
    ]
    notes.sort(key=lambda n: (n["start"], n["pitch"], n["channel"]))
    return notes, round(start + span * repeat, 4)
