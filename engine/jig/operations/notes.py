"""Notes and MIDI files (docs/nodes/notes.md), over `jig/music/`: a MIDI file's notes read, for
Load MIDI and for the Video Sequencer's MIDI strips, and notes written as one by Save MIDI,
logged and announced as any file written."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import files, music
from .base import Cause, Invalid, OperationsBase


def _invalid(e: music.Invalid) -> Invalid:
    return Invalid(e.key, **e.values)


class NoteOps(OperationsBase):
    def load_midi(
        self, path: str | Path, steps_per_beat: int = 4, cause: Cause | None = None
    ) -> dict[str, Any]:
        """A MIDI file's notes in steps at `steps_per_beat`, its first tempo, and its length in
        beats and steps (`music.read`)."""
        found = self.path(path)
        if not music.is_midi(found):
            raise Invalid("{name} isn't a MIDI file (.mid or .midi)", name=found.name)
        data = self.read_file(found, cause)
        try:
            return music.read(data, found.name, steps_per_beat)
        except music.Invalid as e:
            raise _invalid(e) from e

    def save_midi(
        self,
        notes: Any,
        path: str | Path,
        *,
        tempo: float = music.TEMPO,
        steps_per_beat: int = 4,
        steps: float = 0,
        if_exists: str = "overwrite",
        padding: int = 3,
        delimiter: str = ".",
        cause: Cause | None = None,
    ) -> Path:
        """Notes written as a MIDI file at `tempo`, each step `1 / steps_per_beat` of a beat,
        `steps` long or to where the last note ends; `.mid` is added to a name without it. If
        Exists is `files.REPLACE`'s. Returns the file written."""
        if if_exists not in files.REPLACE:
            raise Invalid(
                "If Exists is one of {list}, not {if_exists}",
                list=", ".join(files.REPLACE),
                if_exists=repr(if_exists),
            )
        target = Path(path)
        if not music.is_midi(target):
            target = target.with_name(target.name + ".mid")
        try:
            data = music.write(music.normalize(notes), tempo, steps_per_beat, steps)
        except music.Invalid as e:
            raise _invalid(e) from e
        return self.write_file(
            target,
            data,
            cause=cause,
            if_exists=if_exists,
            padding=padding,
            delimiter=delimiter,
        )
