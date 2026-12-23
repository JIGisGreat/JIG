"""Sequences (docs/nodes/sequences.md): an `.otio` file's strips in channels, cross-dissolves
and markers, read and written with OpenTimelineIO (`files.py`), held as a `Sequence` while an
edit changes it (`model.py`, `edits.py`, `transitions.py`), and made Media for Save Media and
the players (`model.as_media`, compiled by `media/sequences.py`); written for other editors and
read from them as edit decision lists (`lists.py`)."""

from .edits import (
    MARKER_CHANGES,
    SEQUENCE_CHANGES,
    STRIP_CHANGES,
    add_marker,
    add_strips,
    change_markers,
    change_sequence,
    change_strips,
    ids,
    remove_markers,
    remove_strips,
    split_strips,
)
from .files import read, written
from .lists import EXTENSIONS, FORMATS, LISTS, exported, find_reels, read_list
from .model import (
    KINDS,
    MARKER_COLOURS,
    Invalid,
    Marker,
    Sequence,
    Strip,
    as_media,
    check,
    described,
)
from .transitions import (
    TRANSITION_CHANGES,
    add_transition,
    change_transitions,
    remove_transitions,
)

__all__ = [
    "EXTENSIONS",
    "FORMATS",
    "LISTS",
    "KINDS",
    "MARKER_CHANGES",
    "MARKER_COLOURS",
    "SEQUENCE_CHANGES",
    "STRIP_CHANGES",
    "TRANSITION_CHANGES",
    "Invalid",
    "Marker",
    "Sequence",
    "Strip",
    "add_marker",
    "add_strips",
    "add_transition",
    "as_media",
    "change_markers",
    "change_sequence",
    "change_strips",
    "change_transitions",
    "check",
    "described",
    "exported",
    "find_reels",
    "ids",
    "read",
    "read_list",
    "remove_markers",
    "remove_strips",
    "remove_transitions",
    "split_strips",
    "written",
]
