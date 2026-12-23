"""Notes played by JIG's synth (docs/nodes/notes.md#the-synth), over `music/synth.py`: Render
Notes' notes, and a MIDI file's at a sequence's Tempo for its strip, each written once as a WAV
in the cache's `synth/`, named by what made it, so the same notes played the same way are the
same file. One nothing has asked for in an hour is swept, as peaks are; asking again makes it
again."""

from __future__ import annotations

import functools
import json
import os
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .. import music, references
from ..media.peaks import Peaks
from ..music import synth
from .base import Cause, Invalid, OperationsBase


class Rendered(Peaks):
    """The cache's WAVs the synth wrote, `<id>.wav`, kept as peaks are."""

    SUFFIX = ".wav"


class SynthOps(OperationsBase):
    @functools.cached_property
    def rendered(self) -> Rendered:
        """The synth's WAVs in the cache."""
        return Rendered(self.paths.synth)

    def render_notes(
        self,
        notes: Any,
        *,
        tempo: float = music.TEMPO,
        steps_per_beat: int = 4,
        instrument: music.Instrument | None = None,
        volume: float = 0.5,
        steps: float = 0.0,
        channel: int = 0,
        drums: bool = True,
    ) -> Path:
        """Notes played by the synth (`synth.render`), as a WAV in the cache: made once, and
        its time set to now each time it's asked for again."""
        inst = instrument or music.Instrument()
        try:
            given = music.normalize(notes)
            key = {
                "synth": synth.VERSION,
                "notes": given,
                "tempo": tempo,
                "steps_per_beat": steps_per_beat,
                "instrument": asdict(inst),
                "volume": volume,
                "steps": steps,
                "channel": channel,
                "drums": drums,
            }
            found = references.content_id(json.dumps(key, sort_keys=True).encode())
            kept = self.rendered.find(found)
            if kept is not None:
                self.rendered.touch(kept)
                return kept
            samples = synth.render(
                given,
                tempo=tempo,
                steps_per_beat=steps_per_beat,
                instrument=inst,
                volume=volume,
                steps=steps,
                channel=channel,
                drums=drums,
            )
        except music.Invalid as e:
            raise Invalid(e.key, **e.values) from e
        if not len(samples):
            raise Invalid("There are no notes to play")
        path = self.rendered.path(found)
        self.rendered.write(path, synth.wav(samples))
        return path

    def render_midi(self, path: str | Path, tempo: float = 0.0, cause: Cause | None = None) -> Path:
        """A MIDI file's notes played by the synth as a strip plays them, its beats at `tempo`
        (the file's own when 0) and as long as the file, as a WAV in the cache."""
        found = self.load_midi(path, 1, cause)
        if not found["notes"]:
            raise Invalid("{name} has no notes", name=os.path.basename(str(path)))
        return self.render_notes(
            found["notes"],
            tempo=tempo or found["tempo"],
            steps_per_beat=1,
            steps=found["beats"],
        )
