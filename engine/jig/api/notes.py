"""Endpoints: a MIDI file's notes (docs/nodes/notes.md#midi-files), which the Video Sequencer
draws in a MIDI strip, and the synth's WAV of them, which it plays. A thin adapter over
`Operations` (docs/architecture/operations/README.md)."""

from __future__ import annotations

from fastapi import FastAPI

from .common import Engine, op


def add(app: FastAPI, engine: Engine) -> None:
    ops = engine.ops

    @app.get("/api/media/notes")
    def media_notes(path: str, steps_per_beat: int = 4) -> dict:
        """A MIDI file's notes in steps, its tempo, and its length in beats and steps, as Load
        MIDI gives them."""
        return op(ops.load_midi, path, steps_per_beat)

    @app.get("/api/media/synth")
    def media_synth(path: str, tempo: float = 0.0) -> dict:
        """A MIDI file played by the synth at `tempo` (its own when 0), as a strip plays it: the
        WAV in the cache, made once (docs/nodes/notes.md#in-a-sequence)."""
        return {"path": str(op(ops.render_midi, path, tempo))}
