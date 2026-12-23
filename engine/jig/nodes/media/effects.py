"""Equalizer, Dynamics, Echo, Modulation and Pitch: Media's sound changed by FFmpeg's audio
filters, each a step added to its recipe (docs/nodes/media/reading-and-editing.md#sound-effects),
video passing through."""

from typing import Any

from ...media import DYNAMICS, ECHOES, EQUALIZERS, MODULATIONS
from ...node import Input, Node, Output, node
from .inputs import media_input, recipe, step

SEARCH = ("effect", "ffmpeg", "sound", "audio")


def _out() -> Output:
    return Output("media", id="media", name="Media")


@node(
    "media.equalizer",
    label="Equalizer",
    category="Media",
    icon="lucide:sliders-vertical",
    search=("eq", "low pass", "high pass", "bass", "treble", "shelf", "notch", "tone", *SEARCH),
)
class Equalizer(Node):
    """Change how much of some frequencies Media's sound has, by its Operation: Low Pass keeps
    those under Frequency, High Pass those over it, Band Pass those around it, Notch takes those
    around it out; Low Shelf and High Shelf raise or lower everything under or over it by Gain
    dB (bass and treble), and Peak those around it. Q is how narrow: 0.707 is even, higher is
    narrower."""

    media = media_input()
    operation = Input("enum", options=EQUALIZERS, default="low_pass", description="What to do")
    frequency = Input(
        float,
        default=1000.0,
        min=10.0,
        max=20000.0,
        soft_max=10000.0,
        step=100.0,
        description="Where it cuts or changes, in Hz",
    )
    q = Input(
        float,
        name="Q",
        default=0.707,
        min=0.1,
        max=20.0,
        step=0.1,
        description="How narrow: 0.707 is even, higher is narrower",
    )
    gain = Input(
        float,
        default=0.0,
        min=-30.0,
        max=30.0,
        step=1.0,
        description="dB to raise (more than 0) or lower (less) those frequencies",
        usage_by_menu=("operation", ["low_shelf", "high_shelf", "peak"]),
    )
    out = _out()

    def run(self, media: Any, operation: str, frequency: float, q: float, gain: float) -> dict:
        change = {"op": "equalize", "kind": operation, "frequency": frequency, "q": q}
        return {"media": step(self, media, {**change, "gain": gain})}


COMPRESSING = ["compressor", "gate"]


@node(
    "media.dynamics",
    label="Dynamics",
    category="Media",
    icon="lucide:gauge",
    search=("compressor", "limiter", "gate", "noise gate", "loudness", "peak", *SEARCH),
)
class Dynamics(Node):
    """Bring Media's loud and quiet parts closer, by its Operation: Compressor lowers what's
    over Threshold dB by Ratio (4 makes 4 dB over it 1 dB over); Limiter keeps every peak under
    Threshold; Gate lowers what's under Threshold, the hiss between words, by Ratio. Attack and
    Release are how quickly it starts and stops, in ms; Makeup raises it all after, in dB."""

    media = media_input()
    operation = Input("enum", options=DYNAMICS, default="compressor", description="What to do")
    threshold = Input(
        float,
        default=-20.0,
        min=-60.0,
        max=0.0,
        step=1.0,
        description="dB from full scale where it starts working: a limiter's from -24",
    )
    ratio = Input(
        float,
        default=4.0,
        min=1.0,
        max=20.0,
        step=0.5,
        description="How hard: 4 makes 4 dB past Threshold 1 dB",
        usage_by_menu=("operation", COMPRESSING),
    )
    attack = Input(
        float,
        default=20.0,
        min=0.1,
        max=2000.0,
        soft_max=200.0,
        step=1.0,
        description="Milliseconds it takes to start: a limiter's at most 80",
    )
    release = Input(
        float,
        default=250.0,
        min=1.0,
        max=8000.0,
        soft_max=1000.0,
        step=10.0,
        description="Milliseconds it takes to stop",
    )
    makeup = Input(
        float,
        default=0.0,
        min=0.0,
        max=36.0,
        step=1.0,
        description="dB to raise it all by after, for what was lowered",
    )
    out = _out()

    def run(
        self,
        media: Any,
        operation: str,
        threshold: float,
        ratio: float,
        attack: float,
        release: float,
        makeup: float,
    ) -> dict:
        change = {"op": "dynamics", "kind": operation, "threshold": threshold, "ratio": ratio}
        times = {"attack": attack, "release": release, "makeup": makeup}
        return {"media": step(self, media, {**change, **times})}


@node(
    "media.echo",
    label="Echo",
    category="Media",
    icon="lucide:repeat",
    search=("reverb", "delay", "room", "hall", "impulse", "convolution", *SEARCH),
)
class Echo(Node):
    """Add Media's sound again later, by its Operation: Echo repeats it every Delay ms, each
    repeat Decay times the last; Reverb puts it in a room, its sound dying away over Room
    seconds, or in the place an Impulse was recorded (its sound convolved with Media's). Mix is
    how much is the effect: 0 none, 1 only it."""

    media = media_input()
    operation = Input("enum", options=ECHOES, default="echo", description="What to do")
    delay = Input(
        float,
        default=300.0,
        min=1.0,
        max=5000.0,
        soft_max=1000.0,
        step=10.0,
        description="Milliseconds between repeats",
        usage_by_menu=("operation", "echo"),
    )
    decay = Input(
        float,
        default=0.5,
        min=0.0,
        max=0.95,
        step=0.05,
        description="Each repeat's level beside the last: 0.5 half",
        usage_by_menu=("operation", "echo"),
    )
    room = Input(
        float,
        default=1.5,
        min=0.1,
        max=10.0,
        step=0.1,
        description="Seconds the room's sound takes to die away: 0.5 a small room, 3 a hall",
        usage_by_menu=("operation", "reverb"),
    )
    impulse = Input(
        "media",
        default="",
        description="A recording of a place's sound (an impulse response), to use instead of "
        "Room; empty for Room",
        usage_by_menu=("operation", "reverb"),
    )
    mix = Input(
        float,
        default=0.3,
        min=0.0,
        max=1.0,
        step=0.05,
        subtype="factor",
        description="How much is the effect: 0 none, 1 only it",
    )
    out = _out()

    def run(
        self,
        media: Any,
        operation: str,
        delay: float,
        decay: float,
        room: float,
        impulse: Any,
        mix: float,
    ) -> dict:
        change: dict[str, Any] = {"op": "echo", "kind": operation, "mix": mix}
        if operation == "reverb":
            change["room"] = room
            if impulse not in (None, ""):
                change["media"] = recipe(self, impulse)
        else:
            change |= {"delay": delay, "decay": decay}
        return {"media": step(self, media, change)}


@node(
    "media.modulation",
    label="Modulation",
    category="Media",
    icon="lucide:waves",
    search=("chorus", "flanger", "phaser", "tremolo", "vibrato", "wobble", *SEARCH),
)
class Modulation(Node):
    """Make Media's sound move, Rate times a second, by Depth, by its Operation: Chorus as many
    voices, Flanger and Phaser a sweep, Tremolo its volume going up and down, Vibrato its pitch.
    A flanger's Rate is at most 10, a phaser's 2."""

    media = media_input()
    operation = Input("enum", options=MODULATIONS, default="chorus", description="What to do")
    rate = Input(
        float,
        default=1.0,
        min=0.1,
        max=20.0,
        step=0.1,
        description="Times a second it moves, in Hz",
    )
    depth = Input(
        float,
        default=0.5,
        min=0.0,
        max=1.0,
        step=0.05,
        subtype="factor",
        description="How much it moves",
    )
    out = _out()

    def run(self, media: Any, operation: str, rate: float, depth: float) -> dict:
        change = {"op": "modulate", "kind": operation, "rate": rate, "depth": depth}
        return {"media": step(self, media, change)}


@node(
    "media.pitch",
    label="Pitch",
    category="Media",
    icon="lucide:music",
    search=("pitch shift", "transpose", "semitone", "key", "higher", "lower", *SEARCH),
)
class Pitch(Node):
    """Make Media's sound higher or lower by Semitones (12 an octave), keeping its length."""

    media = media_input()
    semitones = Input(
        float,
        default=0.0,
        min=-24.0,
        max=24.0,
        step=1.0,
        description="How much higher (more than 0) or lower (less): 12 an octave",
    )
    out = _out()

    def run(self, media: Any, semitones: float) -> dict:
        return {"media": step(self, media, {"op": "pitch", "semitones": semitones})}
