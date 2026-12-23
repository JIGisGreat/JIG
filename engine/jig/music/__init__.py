"""Music (docs/nodes/notes.md): the Notes value (`notes.py`), notes written as a pattern
(`patterns.py`), MIDI files read and written with `mido` (`midi.py`), and notes played by
JIG's synth in NumPy (`synth.py`). Errors are `Invalid`s, a message with its values."""

from .midi import EXTENSIONS, TEMPO, is_midi, read, write
from .notes import DRUMS, FIELDS, MOST, Invalid, extent, name_of, normalize, note, pitch_of
from .patterns import DRUM_NAMES, pattern
from .synth import Instrument

__all__ = [
    "DRUMS",
    "DRUM_NAMES",
    "EXTENSIONS",
    "FIELDS",
    "MOST",
    "TEMPO",
    "Instrument",
    "Invalid",
    "extent",
    "is_midi",
    "name_of",
    "normalize",
    "note",
    "pattern",
    "pitch_of",
    "read",
    "write",
]
