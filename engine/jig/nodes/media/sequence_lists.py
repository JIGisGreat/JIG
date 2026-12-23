"""Sequences in and out (docs/nodes/sequences.md#edit-decision-lists), in Media › Sequence:
Load Sequence, a sequence or another editor's list made Media, and Export Sequence, a sequence
written as an edit decision list for another editor."""

from ...node import Input, Node, Output, node
from ..common import FILE, RELATIVE, if_exists_inputs
from .sequences import SEARCH, sequence_input

LISTS = ("edl", "edit decision list", "cmx 3600", "export", "import", "conform")
FORMATS = [("otio", "OpenTimelineIO"), ("cmx_3600", "CMX 3600")]


@node(
    "media.load_sequence",
    label="Load Sequence",
    category="Media",
    cache=False,
    icon="lucide:film",
    search=(*SEARCH, *LISTS, "render"),
)
class LoadSequence(Node):
    """A sequence as Media, to render with Save Media or edit further as any Media: each video
    channel's strips over the lower channels', cross-dissolves at their cuts, and every audio
    channel's sound strips mixed, over its range. Muted strips are left out. It reads another
    editor's .otio or CMX 3600 .edl too; a file the list names that isn't there is looked for
    beside the list and among the files, by its name or its reel."""

    sequence = Input(
        str,
        subtype="file_path",
        description=f"A sequence's .otio file, or another editor's .otio or .edl. {RELATIVE}",
    )
    frame_rate = Input(
        float,
        default=24.0,
        min=1,
        max=1000,
        description="An .edl's frames a second, which it doesn't say; an .otio says its own",
    )
    media = Output("media", name="Media")

    def run(self, sequence: str, frame_rate: float) -> dict:
        return {"media": self.ctx.ops.load_sequence(sequence, frame_rate, self.ctx.cause)}


@node(
    "media.export_sequence",
    label="Export Sequence",
    category="Media",
    side_effects="Writes a file",
    icon="lucide:file-output",
    search=(*SEARCH, *LISTS),
)
class ExportSequence(Node):
    """Write a sequence as an edit decision list for another video editor: OpenTimelineIO
    (.otio), everything in it, or CMX 3600 (.edl), V1's strips shown with their cross-dissolves
    and markers, colour strips as black and reels named in eight letters and digits. Outputs the
    list's path and what it left out, one sentence each."""

    sequence = sequence_input()
    format = Input("enum", options=FORMATS, default="otio", description="The list's format")
    folder = Input(
        str, subtype="dir_path", description=f"A folder. {RELATIVE}; empty is the sequence's own"
    )
    file = Input(
        str,
        subtype="file_path",
        folder="folder",
        description=f"{FILE}; empty is the sequence's name. Its format's extension is added",
    )
    if_exists, delimiter, padding = if_exists_inputs("error")
    path = Output(str, description="The list's path")
    left_out = Output(
        "json", description="What the list couldn't hold, a sentence each; empty when nothing"
    )

    def run(
        self,
        sequence: str,
        format: str,
        folder: str,
        file: str,
        if_exists: str,
        delimiter: str,
        padding: int,
    ) -> dict:
        done = self.ctx.ops.export_sequence(
            sequence,
            format,
            folder,
            file,
            if_exists=if_exists,
            padding=padding,
            delimiter=delimiter,
            cause=self.ctx.cause,
        )
        return {"path": done["path"], "left_out": done["left_out"]}
