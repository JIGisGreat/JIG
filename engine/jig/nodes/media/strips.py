"""A sequence's strips and cross-dissolves (docs/nodes/sequences.md#editing), in Media ›
Sequence: Add Strip, Change Strips, Remove Strips, Split Strips, Add Transition, Change
Transitions and Remove Transitions."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ..common import FIELDS, RELATIVE, changes_with
from .sequences import sequence_input, sequence_output

STRIPS = "Strips' ids, from Sequence Info's Strips or Add Strip's Strips"
TRANSITIONS = "Transitions' ids, from Sequence Info's Transitions or Add Transition's"
KINDS = [("file", "File"), ("sound", "Sound"), ("colour", "Colour")]


@node(
    "media.add_strip",
    label="Add Strip",
    category="Media",
    side_effects="Changes a sequence",
    icon="lucide:square-plus",
    search=("movie strip", "sound strip", "image strip", "colour strip", "clip", "timeline"),
)
class AddStrip(Node):
    """Add a strip to a sequence. Movie, image and colour strips go in video channels (V1,
    V2…, higher ones drawn over lower), sound strips in audio channels (A1, A2…, all mixed).
    Kind file: a video's movie strip with its sound in a sound strip in the audio channel of
    the same number (V1 and A1), linked so they move together (With Sound off leaves the sound
    out), a sound file's sound strip, or a picture's image strip; sound: only a file's sound;
    colour: a strip of one colour. It goes at Frame (-1 after the last strip) in Channel, or
    the lowest channel above with room. Length is frames: 0 is the
    rest of the file from Offset, or 25 for a picture or a colour. Outputs the sequence's path,
    the new strips' ids and the frame they end at."""

    sequence = sequence_input()
    kind = Input("enum", options=KINDS, default="file", description="What the strip shows")
    path = Input(
        str,
        subtype="file_path",
        description=f"A video, sound or picture file. {RELATIVE}",
        usage_by_menu=("kind", ["file", "sound"]),
    )
    colour = Input(
        "colour",
        default="#808080ff",
        description="A colour strip's colour",
        usage_by_menu=("kind", ["colour"]),
    )
    with_sound = Input(
        bool,
        default=True,
        description="A video's sound in a sound strip as well",
        usage_by_menu=("kind", ["file"]),
    )
    channel = Input(
        int,
        default=1,
        min=1,
        max=128,
        description="The channel's number in its section, 1 the lowest",
    )
    frame = Input(
        int, default=-1, min=-1, description="The frame it starts at; -1 after the last strip"
    )
    length = Input(int, default=0, min=0, description="Frames; 0 the rest of the file, or 25")
    offset = Input(
        int,
        default=0,
        min=0,
        description="Frames into the file it starts from",
        usage_by_menu=("kind", ["file", "sound"]),
    )
    name = Input(str, description="Its name; empty for the file's name")
    out = sequence_output()
    strips = Output("json", description="The new strips' ids, the movie's first")
    end = Output(int, description="The frame they end at")

    async def run(
        self,
        sequence: str,
        kind: str,
        path: str,
        colour: str,
        with_sound: bool,
        channel: int,
        frame: int,
        length: int,
        offset: int,
        name: str,
    ) -> dict:
        done = await self.ctx.ops.add_strip(
            sequence,
            kind,
            path,
            colour=colour,
            sound=with_sound,
            channel=channel,
            frame=frame,
            length=length,
            offset=offset,
            name=name,
            cause=self.ctx.cause,
        )
        new = [s for s in done["strips"] if s["id"] in done["added"]]
        return {"sequence": done["path"], "strips": done["added"], "end": new[0]["end"]}


@node(
    "media.change_strips",
    label="Change Strips",
    category="Media",
    side_effects="Changes a sequence",
    icon="lucide:move-horizontal",
)
class ChangeStrips(Node):
    """Move strips by Move frames and Channels channels, and
    change their fields. A strip's linked strips (a movie's sound) move and are trimmed with
    it. Changes' fields: start (moving them so the first starts there), channel, length and
    offset (frames into its file), which trim it, name, mute, volume, colour (a colour
    strip's), and linked (false unlinks them, true links them). Channels count within each
    strip's section, video or audio. Strips moved or trimmed onto others go up together to the
    nearest channels above with room. Outputs the sequence's
    path."""

    sequence = sequence_input()
    strips = Input("json", default=[], description=STRIPS)
    move = Input(int, default=0, description="Frames to move them by, back when less than 0")
    channels = Input(
        int, default=0, description="Channels to move them up by, down when less than 0"
    )
    changes = Input("json", default={}, description="The fields to change, as an object")
    fields = Items(
        fields=[
            Input(int, id="start", default=0, min=0, description="The frame it starts at"),
            Input(int, id="channel", default=1, min=1, max=128, description="Its channel"),
            Input(int, id="length", default=25, min=1, description="Frames it lasts"),
            Input(int, id="offset", default=0, min=0, description="Frames into its file"),
            Input(str, id="name", default="", description="Its name"),
            Input(bool, id="mute", default=False, description="Left out when rendered"),
            Input(float, id="volume", default=1.0, min=0, soft_max=2, description="1 as it is"),
            Input("colour", id="colour", default="#808080ff", description="A colour strip's"),
            Input(bool, id="linked", default=True, description="Linked to move together"),
        ],
        description=FIELDS,
    )
    out = sequence_output()

    async def run(
        self,
        sequence: str,
        strips: Any,
        move: int,
        channels: int,
        changes: Any,
        fields: dict[str, Any],
    ) -> dict:
        done = await self.ctx.ops.change_strips(
            sequence,
            strips,
            move=move,
            channels=channels,
            changes=changes_with(changes, fields),
            cause=self.ctx.cause,
        )
        return {"sequence": done["path"]}


@node(
    "media.remove_strips",
    label="Remove Strips",
    category="Media",
    side_effects="Changes a sequence",
    icon="lucide:square-minus",
)
class RemoveStrips(Node):
    """Remove strips from a sequence, with the strips linked to them (a movie's sound) and
    their cross-dissolves. Outputs the sequence's path and how many were removed."""

    sequence = sequence_input()
    strips = Input("json", default=[], description=STRIPS)
    out = sequence_output()
    removed = Output(int)

    async def run(self, sequence: str, strips: Any) -> dict:
        done = await self.ctx.ops.remove_strips(sequence, strips, self.ctx.cause)
        return {"sequence": done["path"], "removed": len(done["removed"])}


@node(
    "media.split_strips",
    label="Split Strips",
    category="Media",
    side_effects="Changes a sequence",
    icon="lucide:scissors",
    search=("cut", "blade", "razor"),
)
class SplitStrips(Node):
    """Cut strips in two at a frame: each strip crossing it (of Strips
    and those linked to them, or every strip when Strips is empty) ends there, and a new strip
    goes on from it. Outputs the sequence's path and the new strips' ids."""

    sequence = sequence_input()
    strips = Input("json", default=[], description=f"{STRIPS}; empty for every strip there")
    frame = Input(int, default=0, min=0, description="The frame to cut at")
    out = sequence_output()
    new = Output("json", id="strips", name="Strips", description="The new strips' ids")

    async def run(self, sequence: str, strips: Any, frame: int) -> dict:
        done = await self.ctx.ops.split_strips(sequence, strips, frame, self.ctx.cause)
        return {"sequence": done["path"], "strips": done["added"]}


@node(
    "media.add_transition",
    label="Add Transition",
    category="Media",
    side_effects="Changes a sequence",
    icon="lucide:blend",
    search=("cross", "dissolve", "crossfade", "fade"),
)
class AddTransition(Node):
    """Add a cross-dissolve between two strips that meet at a cut in a video channel, or a
    crossfade between two in an audio channel, centred on the cut. Outputs the sequence's path
    and the transition's id."""

    sequence = sequence_input()
    strips = Input("json", default=[], description=f"The two strips it joins. {STRIPS}")
    length = Input(int, default=24, min=1, description="Frames it lasts, half each side of the cut")
    out = sequence_output()
    transition = Output(str, description="The transition's id")

    async def run(self, sequence: str, strips: Any, length: int) -> dict:
        done = await self.ctx.ops.add_transition(sequence, strips, length, self.ctx.cause)
        return {"sequence": done["path"], "transition": done["transition"]}


@node(
    "media.change_transitions",
    label="Change Transitions",
    category="Media",
    side_effects="Changes a sequence",
    icon="lucide:blend",
    search=("cross", "dissolve", "crossfade", "fade"),
)
class ChangeTransitions(Node):
    """Change cross-dissolves' fields. Changes is an object of any of: length (frames it
    lasts, centred on its cut), before (frames of it before the cut) and after (frames after
    it); each stays within both strips it joins. Outputs the sequence's path."""

    sequence = sequence_input()
    transitions = Input("json", default=[], description=TRANSITIONS)
    changes = Input("json", default={}, description="The fields to change, as an object")
    fields = Items(
        fields=[
            Input(int, id="length", default=24, min=1, description="Frames it lasts, centred"),
            Input(int, id="before", default=12, min=0, description="Frames before the cut"),
            Input(int, id="after", default=12, min=0, description="Frames after the cut"),
        ],
        description=FIELDS,
    )
    out = sequence_output()

    async def run(
        self, sequence: str, transitions: Any, changes: Any, fields: dict[str, Any]
    ) -> dict:
        done = await self.ctx.ops.change_transitions(
            sequence, transitions, changes_with(changes, fields), self.ctx.cause
        )
        return {"sequence": done["path"]}


@node(
    "media.remove_transitions",
    label="Remove Transitions",
    category="Media",
    side_effects="Changes a sequence",
    icon="lucide:blend",
)
class RemoveTransitions(Node):
    """Remove cross-dissolves from a sequence, leaving cuts. Outputs its path."""

    sequence = sequence_input()
    transitions = Input("json", default=[], description=TRANSITIONS)
    out = sequence_output()

    async def run(self, sequence: str, transitions: Any) -> dict:
        done = await self.ctx.ops.remove_transitions(sequence, transitions, self.ctx.cause)
        return {"sequence": done["path"]}
