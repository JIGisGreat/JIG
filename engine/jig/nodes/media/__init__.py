"""Media nodes (docs/nodes/media/README.md), in the Add menu's Media: video and sound through
FFmpeg. Load Media, Images to Video, Tone, Noise, Silence (`generate.py`) and a path give Media, a
recipe that Trim, Speed, Transform, Concatenate, Filter, Audio, Mix Audio, Replace Audio and the
sound effects (`effects.py`: Equalizer, Dynamics, Echo, Modulation, Pitch) add to, and only Save
Media and Extract Frames encode, once (`jig/media/`, the `media_info`, `load_media`, `save_media`
and `extract_frames` operations). Media Info reads a file without changing it, so agents use it
without asking. Load Speech Model and Transcribe Audio hear what's said in Media's sound, on the
image runtime (`speech.py`, docs/ai/models/sound-and-3d.md#transcribing), and Load Music Model and
Generate Music make music with ACE-Step 1.5 there (`music.py`, #making-music). The Sequence submenu
makes and edits `.otio` sequences, Load Sequence makes one Media and Export Sequence an edit
decision list (`sequences.py`, `strips.py`, `sequence_lists.py`, docs/nodes/sequences.md). The Notes
submenu writes notes as a pattern, reads and writes MIDI files (`notes.py`) and plays them by JIG's
synth (`synth.py`, docs/nodes/notes.md)."""

from . import (
    audio,
    edit,
    effects,
    frames,
    generate,
    music,
    notes,
    read,
    save,
    sequence_lists,
    sequences,
    speech,
    strips,
    synth,
)

MODULES = (
    read,
    generate,
    edit,
    audio,
    effects,
    frames,
    save,
    sequences,
    sequence_lists,
    strips,
    notes,
    synth,
    speech,
    music,
)
