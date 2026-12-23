"""Notes from Pattern, Load MIDI and Save MIDI: notes as a value (docs/nodes/notes.md), written
as a pattern, read from a MIDI file and written as one (`jig/music/`, the `load_midi` and
`save_midi` operations)."""

from ... import music
from ...node import Input, Node, Output, node
from ...operations.errors import Invalid
from ..common import FILE, FOLDER, RELATIVE, if_exists_inputs, join, saved

STEPS_PER_BEAT = "Steps a beat is cut into: 4 makes a step a sixteenth note in 4/4"
NOTES = "Notes, each its pitch, start and length in steps, velocity and channel"


def steps_per_beat() -> Input:
    return Input(int, default=4, min=1, max=64, description=STEPS_PER_BEAT)


@node(
    "media.notes_from_pattern",
    label="Notes from Pattern",
    category="Media",
    icon="lucide:grid-3x3",
    search=("step sequencer", "drum", "beat", "melody", "tracker", "midi", "music", "rhythm"),
)
class NotesFromPattern(Node):
    """Notes written as a pattern, a line a voice, all starting together, each token a step:
    a note's name or number plays it (C4, F#3, Bb2, 60; C4 is middle C), @ its velocity (C4@80),
    + several at once (C4+E4+G4); x plays the line's pitch and X the same accented, a token of
    x, X, . and - a step a character (x...x... is eight steps); - holds what's playing a step
    longer, . is a rest, | a bar line, ignored. A line may start with its pitch for x (36:
    x...) or a drum's name, played on General MIDI's drum channel, 10: kick, rim, snare, clap,
    hat, pedal, open, tom, low tom, high tom, crash, ride, tambourine, cowbell. A line starting
    with # is a comment. Outputs the notes and where they end, in steps."""

    pattern = Input(
        str,
        multiline=True,
        default="kick: x... x... x... x...\nsnare: .... x... .... x...\nhat: x.x. x.x. x.x. x.x.",
        description="The pattern, a line a voice: notes (C4, C4+E4+G4, C4@80), x and X for the "
        "line's pitch, - to hold, . for a rest; a line may start with a pitch or a drum's name "
        "and a colon",
    )
    pitch = Input(int, default=60, min=0, max=127, description="The pitch x plays, 60 middle C")
    velocity = Input(int, default=100, min=1, max=127, description="How hard each note is played")
    accent = Input(int, default=127, min=1, max=127, description="How hard X is played")
    step_length = Input(
        float,
        default=1.0,
        min=0.001,
        soft_max=16.0,
        description="Steps each token lasts: 1 a step, 4 a beat at 4 Steps per Beat",
    )
    start = Input(float, default=0.0, min=0.0, description="The step the pattern starts at")
    repeat = Input(int, default=1, min=1, soft_max=64, description="How many times it plays")
    channel = Input(
        int, default=1, min=1, max=16, description="The channel of lines not named for a drum"
    )
    notes = Output("notes", name="Notes")
    steps = Output(float, description="Where the pattern ends, in steps, its rests included")

    def run(
        self,
        pattern: str,
        pitch: int,
        velocity: int,
        accent: int,
        step_length: float,
        start: float,
        repeat: int,
        channel: int,
    ) -> dict:
        try:
            notes, steps = music.pattern(
                pattern,
                pitch=pitch,
                velocity=velocity,
                accent=accent,
                step=step_length,
                start=start,
                repeat=repeat,
                channel=channel,
            )
        except music.Invalid as e:
            raise Invalid(e.key, **e.values) from e
        return {"notes": notes, "steps": steps}


@node(
    "media.load_midi",
    label="Load MIDI",
    category="Media",
    cache=False,
    icon="lucide:piano",
    search=("mid", "midi file", "notes", "music", "score", "import", "open"),
)
class LoadMIDI(Node):
    """A MIDI file's notes, every track's, in steps at Steps per Beat, a note's channel from 1
    to 16 (10 is General MIDI's drums); its Tempo (its first, 120 when it has none), and how
    long it is in steps and beats."""

    path = Input(str, subtype="file_path", description=f"A .mid or .midi file. {RELATIVE}")
    steps_per_beat = steps_per_beat()
    notes = Output("notes", name="Notes")
    tempo = Output(float, description="Beats a minute")
    steps = Output(float, description="How long it is, in steps")
    beats = Output(float, description="How long it is, in beats")

    def run(self, path: str, steps_per_beat: int) -> dict:
        found = self.ctx.ops.load_midi(path, steps_per_beat, self.ctx.cause)
        return {k: found[k] for k in ("notes", "tempo", "steps", "beats")}


@node(
    "media.save_midi",
    label="Save MIDI",
    category="Media",
    side_effects="Writes a file",
    icon="lucide:save",
    search=("mid", "midi file", "notes", "music", "export", "write"),
)
class SaveMIDI(Node):
    """Write notes as a MIDI file (type 1, a track per channel) at Tempo, each step 1 / Steps
    per Beat of a beat, Length steps long or to where the last note ends; File is given .mid
    when it hasn't .mid or .midi. Outputs the notes, and the file written: its path, folder and
    name."""

    notes = Input("notes", description=NOTES)
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(str, default="notes.mid", subtype="file_path", folder="folder", description=FILE)
    tempo = Input(
        float, default=120.0, min=1.0, max=1000.0, soft_max=300.0, description="Beats a minute"
    )
    steps_per_beat = steps_per_beat()
    length = Input(
        float,
        default=0.0,
        min=0.0,
        description="How long the file is, in steps, so rests at the end are kept; 0 ends it "
        "with the last note",
    )
    if_exists, delimiter, padding = if_exists_inputs()
    passed = Output("notes", id="notes", name="Notes")
    saved = Output(str, id="path", name="Path")
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)

    def run(
        self,
        notes: list,
        folder: str,
        file: str,
        tempo: float,
        steps_per_beat: int,
        length: float,
        if_exists: str,
        delimiter: str,
        padding: int,
    ) -> dict:
        path = self.ctx.ops.save_midi(
            notes,
            join(self.ctx, folder, file),
            tempo=tempo,
            steps_per_beat=steps_per_beat,
            steps=length,
            if_exists=if_exists,
            padding=padding,
            delimiter=delimiter,
            cause=self.ctx.cause,
        )
        return {"notes": music.normalize(notes), **saved(path)}
