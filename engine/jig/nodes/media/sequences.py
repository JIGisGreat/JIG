"""Sequences (docs/nodes/sequences.md), in Media › Sequence: New Sequence, Sequence Info, Change
Sequence and the markers' nodes; the strips' are in `strips.py`, Load Sequence and Export
Sequence in `sequence_lists.py`."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ...sequences import MARKER_COLOURS
from ..common import FIELDS, FILE, FOLDER, RELATIVE, changes_with, if_exists_inputs

SEQUENCE = f"A sequence's .otio file, from New Sequence. {RELATIVE}"
MARKERS = "Markers' ids, from Sequence Info's Markers"
COLOURS = [(c, c.title()) for c in MARKER_COLOURS]
SEARCH = ("otio", "opentimelineio", "timeline", "edit", "video editing", "sequencer")


def sequence_input() -> Input:
    return Input(str, subtype="file_path", description=SEQUENCE)


def sequence_output() -> Output:
    return Output(str, id="sequence", name="Sequence", description="The sequence's path")


@node(
    "media.new_sequence",
    label="New Sequence",
    category="Media",
    side_effects="Writes a file",
    icon="lucide:film",
    search=SEARCH,
)
class NewSequence(Node):
    """Make an empty sequence: an OpenTimelineIO (.otio) file of channels of strips, to add
    video, sound, pictures and colours to with Add Strip and render with Load Sequence and Save
    Media. Frame Rate counts its frames (the first movie added to it gives its own); Width and
    Height are its size, 0 taking its lowest, earliest video's or picture's. Outputs its path."""

    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str,
        default="sequence.otio",
        subtype="file_path",
        folder="folder",
        description=f"{FILE}. .otio is added when it hasn't it",
    )
    if_exists, delimiter, padding = if_exists_inputs("error")
    frame_rate = Input(float, default=24.0, min=1, max=1000, description="Frames a second")
    width = Input(int, default=0, min=0, max=16384, description="Pixels; 0 from its first video")
    height = Input(int, default=0, min=0, max=16384, description="Pixels; 0 from its first video")
    out = sequence_output()

    def run(
        self,
        folder: str,
        file: str,
        if_exists: str,
        delimiter: str,
        padding: int,
        frame_rate: float,
        width: int,
        height: int,
    ) -> dict:
        made = self.ctx.ops.new_sequence(
            folder,
            file,
            frame_rate=frame_rate,
            width=width,
            height=height,
            if_exists=if_exists,
            padding=padding,
            delimiter=delimiter,
            cause=self.ctx.cause,
        )
        return {"sequence": made["path"]}


@node(
    "media.sequence_info",
    label="Sequence Info",
    category="Media",
    cache=False,
    icon="lucide:film",
    search=SEARCH,
)
class SequenceInfo(Node):
    """What a sequence holds. Frames are counted from 0 at its Frame Rate; Start and End are the
    range rendered, End where the last strip ends unless it's set. Strips are objects with id,
    kind (movie, sound, image or colour), channel (1 lowest, in its section: audio for sound
    strips, video for the rest), track (its channel's name, V1 or A1), start, end and length in
    frames, name, source (its file), offset (frames into the file), colour, volume, mute and
    link (shared by strips added together, which move together). Transitions are
    cross-dissolves: id, a and b (the strips it joins at a cut), before and after (frames
    either side of it) and length. Markers have id, name, frame and colour."""

    sequence = sequence_input()
    name = Output(str)
    frame_rate = Output(float)
    width = Output(int, description="0 when it's taken from its first video")
    height = Output(int, description="0 when it's taken from its first video")
    start = Output(int)
    end = Output(int)
    frames = Output(int, description="How many frames it renders")
    duration = Output(float, description="Seconds")
    video_channels = Output(int, description="Its highest video channel with a strip")
    audio_channels = Output(int, description="Its highest audio channel with a strip")
    strips = Output("json")
    transitions = Output("json")
    markers = Output("json")
    tempo = Output(float, description="Beats a minute, for counting in steps")
    steps_per_beat = Output(int)

    def run(self, sequence: str) -> dict:
        found = self.ctx.ops.sequence_info(sequence)
        found.pop("path", None)
        return found


@node(
    "media.change_sequence",
    label="Change Sequence",
    category="Media",
    side_effects="Changes a sequence",
    icon="lucide:film",
)
class ChangeSequence(Node):
    """Change a sequence's settings. Changes' fields: name, frame_rate (its strips keep their
    frames), width and height (0 from its first video), start and end (the
    range rendered, in frames; end 0 ends it with its last strip), tempo and steps_per_beat.
    Outputs its path."""

    sequence = sequence_input()
    changes = Input("json", default={}, description="The fields to change, as an object")
    fields = Items(
        fields=[
            Input(str, id="name", default="", description="Its name"),
            Input(
                float, id="frame_rate", default=24.0, min=1, max=1000, description="Frames a second"
            ),
            Input(int, id="width", default=0, min=0, description="Pixels; 0 from its first video"),
            Input(int, id="height", default=0, min=0, description="Pixels; 0 from its first video"),
            Input(int, id="start", default=0, min=0, description="The first frame rendered"),
            Input(
                int,
                id="end",
                default=0,
                min=0,
                description="The frame it ends at; 0 its last strip's end",
            ),
            Input(float, id="tempo", default=120.0, min=1, max=1000, description="Beats a minute"),
            Input(int, id="steps_per_beat", default=4, min=1, max=64, description="Steps a beat"),
        ],
        description=FIELDS,
    )
    out = sequence_output()

    async def run(self, sequence: str, changes: Any, fields: dict[str, Any]) -> dict:
        done = await self.ctx.ops.change_sequence(
            sequence, changes_with(changes, fields), self.ctx.cause
        )
        return {"sequence": done["path"]}


@node(
    "media.add_marker",
    label="Add Marker",
    category="Media",
    side_effects="Changes a sequence",
    icon="lucide:bookmark",
)
class AddMarker(Node):
    """Add a marker to a sequence at a frame, named and coloured; with no name it's named
    F_ and the frame. Outputs the sequence's path and the marker's id."""

    sequence = sequence_input()
    name = Input(str, description="Its name; empty for F_ and its frame")
    frame = Input(int, default=0, min=0, description="The frame it marks, from 0")
    colour = Input("enum", options=COLOURS, default="red", description="Its colour")
    out = sequence_output()
    marker = Output(str, description="The marker's id")

    async def run(self, sequence: str, name: str, frame: int, colour: str) -> dict:
        done = await self.ctx.ops.add_marker(sequence, name, frame, colour, self.ctx.cause)
        return {"sequence": done["path"], "marker": done["marker"]}


@node(
    "media.change_markers",
    label="Change Markers",
    category="Media",
    side_effects="Changes a sequence",
    icon="lucide:bookmark",
)
class ChangeMarkers(Node):
    """Move markers by Move frames, and change their fields. Changes' fields: name, frame,
    colour (red, pink, orange, yellow, green, cyan, blue, purple, magenta, black or white) and
    run, what playback passing it runs: an object with a workflow asset's key and its inputs'
    bindings by Group Input socket id, or null for nothing; a run set here doesn't start until
    the user allows it in the Timeline. Outputs the sequence's path."""

    sequence = sequence_input()
    markers = Input("json", default=[], description=MARKERS)
    move = Input(int, default=0, description="Frames to move them by, back when less than 0")
    changes = Input("json", default={}, description="The fields to change, as an object")
    fields = Items(
        fields=[
            Input(str, id="name", default="", description="Its name"),
            Input(int, id="frame", default=0, min=0, description="The frame it marks"),
            Input("enum", id="colour", options=COLOURS, default="red", description="Its colour"),
        ],
        description=FIELDS,
    )
    out = sequence_output()

    async def run(
        self, sequence: str, markers: Any, move: int, changes: Any, fields: dict[str, Any]
    ) -> dict:
        done = await self.ctx.ops.change_markers(
            sequence,
            markers,
            move=move,
            changes=changes_with(changes, fields),
            cause=self.ctx.cause,
        )
        return {"sequence": done["path"]}


@node(
    "media.remove_markers",
    label="Remove Markers",
    category="Media",
    side_effects="Changes a sequence",
    icon="lucide:bookmark-x",
)
class RemoveMarkers(Node):
    """Remove markers from a sequence. Outputs its path."""

    sequence = sequence_input()
    markers = Input("json", default=[], description=MARKERS)
    out = sequence_output()

    async def run(self, sequence: str, markers: Any) -> dict:
        done = await self.ctx.ops.remove_markers(sequence, markers, self.ctx.cause)
        return {"sequence": done["path"]}
