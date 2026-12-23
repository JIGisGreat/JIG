"""Tone, Noise and Silence: sound made rather than read, as Media to save, mix, join or change as
any other (docs/nodes/media/reading-and-editing.md#generating-sound), made by FFmpeg when it's
saved."""

from typing import Any

from ... import media
from ...node import Input, Node, Output, node
from ...operations.errors import Invalid

DURATION = "Seconds of sound"
AMPLITUDE = "How loud, from 0 (silent) to 1 (full scale)"


def duration_input() -> Input:
    return Input(
        float, default=5.0, min=0.001, max=36000.0, soft_max=60.0, step=1.0, description=DURATION
    )


def amplitude_input() -> Input:
    return Input(float, default=0.5, min=0.0, max=1.0, step=0.05, description=AMPLITUDE)


def made(value: dict[str, Any]) -> dict:
    try:
        return {"media": media.generated(value)}
    except media.Invalid as e:
        raise Invalid(str(e)) from e


@node(
    "media.tone",
    label="Tone",
    category="Media",
    icon="lucide:audio-waveform",
    search=("sine", "square", "sawtooth", "triangle", "beep", "oscillator", "hz", "sound"),
)
class Tone(Node):
    """A tone as Media: Waveform's shape (Sine, Square, Sawtooth or Triangle) at Frequency Hz
    (440 is the A above middle C), at Amplitude, for Duration seconds, in stereo at 48 kHz."""

    waveform = Input("enum", options=media.WAVEFORMS, default="sine", description="Its shape")
    frequency = Input(
        float,
        default=440.0,
        min=1.0,
        max=20000.0,
        soft_max=2000.0,
        step=10.0,
        description="Cycles a second, in Hz: 440 is the A above middle C",
    )
    amplitude = amplitude_input()
    duration = duration_input()
    out = Output("media", id="media", name="Media")

    def run(self, waveform: str, frequency: float, amplitude: float, duration: float) -> dict:
        return made(
            {
                "kind": "tone",
                "waveform": waveform,
                "frequency": frequency,
                "amplitude": amplitude,
                "duration": duration,
            }
        )


@node(
    "media.noise",
    label="Noise",
    category="Media",
    icon="lucide:audio-lines",
    search=("white noise", "pink noise", "brown noise", "hiss", "static", "sound"),
)
class Noise(Node):
    """Noise as Media: White (every frequency alike, a hiss), Pink (less of the high ones, as
    rain) or Brown (less still, a rumble), at Amplitude, for Duration seconds, in stereo at
    48 kHz. The same Seed makes the same noise."""

    colour = Input("enum", options=media.NOISES, default="white", description="Its colour")
    amplitude = amplitude_input()
    seed = Input(int, default=0, min=0, description="The same seed makes the same noise")
    duration = duration_input()
    out = Output("media", id="media", name="Media")

    def run(self, colour: str, amplitude: float, seed: int, duration: float) -> dict:
        return made(
            {
                "kind": "noise",
                "colour": colour,
                "amplitude": amplitude,
                "seed": seed,
                "duration": duration,
            }
        )


@node(
    "media.silence",
    label="Silence",
    category="Media",
    icon="lucide:volume-x",
    search=("pause", "gap", "quiet", "blank", "sound"),
)
class Silence(Node):
    """Silence as Media, for Duration seconds, in stereo at 48 kHz: a pause to put between
    Media with Concatenate, or sound for Media that has none."""

    duration = duration_input()
    out = Output("media", id="media", name="Media")

    def run(self, duration: float) -> dict:
        return made({"kind": "silence", "duration": duration})
