"""Render Notes: notes played by JIG's synth as Media (docs/nodes/notes.md#the-synth), over the
`render_notes` operation, which writes them once as a WAV in the cache."""

from ... import media, music
from ...music import synth
from ...node import Input, Node, Output, Panel, node
from .notes import NOTES, steps_per_beat

SECONDS = "Seconds, from 0 to 60"


def seconds(default: float, what: str) -> Input:
    """An envelope's time, in the Envelope panel."""
    return Input(
        float,
        default=default,
        min=0.0,
        max=60.0,
        soft_max=2.0,
        description=f"{what}. {SECONDS}",
        panel="envelope",
    )


@node(
    "media.render_notes",
    label="Render Notes",
    category="Media",
    # Its WAV is the cache's, swept when unused, so it's asked for each run: made once all the same.
    cache=False,
    icon="lucide:piano",
    search=("synth", "synthesizer", "play notes", "midi", "music", "instrument", "drums", "adsr"),
    panels=(Panel("envelope", "Envelope"), Panel("filter", "Filter")),
)
class RenderNotes(Node):
    """Notes played by JIG's synth as Media, one channel at 48 kHz. Each note is the
    instrument's: Waveform's oscillator at its pitch, shaped by an ADSR envelope (Attack, Decay
    and Release in seconds, Sustain the level held) and a low-pass filter at Cutoff Hz with
    Resonance, at its velocity times Volume. Channel plays only that channel's notes (0 every
    one), so instruments are a Render Notes each, put together by Mix Audio. With Drums,
    channel 10's are played by a drum kit as General MIDI names them. Each step is 1 / Steps per
    Beat of a beat at Tempo; Length is how long it is in steps at the least, 0 until the last
    note dies away."""

    notes = Input("notes", description=NOTES)
    tempo = Input(
        float, default=120.0, min=1.0, max=1000.0, soft_max=300.0, description="Beats a minute"
    )
    steps_per_beat = steps_per_beat()
    waveform = Input(
        "enum", options=media.WAVEFORMS, default="triangle", description="The oscillator's shape"
    )
    attack = seconds(0.005, "How long a note takes to reach its loudest")
    decay = seconds(0.2, "How long it then takes to fall to Sustain")
    sustain = Input(
        float,
        default=0.6,
        min=0.0,
        max=1.0,
        step=0.05,
        description="The level held while the note is, from 0 to 1",
        panel="envelope",
    )
    release = seconds(0.15, "How long it takes to die away once the note ends")
    cutoff = Input(
        float,
        default=8000.0,
        min=20.0,
        max=20000.0,
        step=100.0,
        description="The filter's cutoff in Hz: higher sounds are taken away, 20000 none",
        panel="filter",
    )
    resonance = Input(
        float,
        default=0.707,
        min=0.1,
        max=30.0,
        soft_max=10.0,
        step=0.1,
        description="How much the filter rings at its cutoff (Q): 0.707 not at all",
        panel="filter",
    )
    volume = Input(
        float, default=0.5, min=0.0, max=1.0, step=0.05, description="How loud, from 0 to 1"
    )
    channel = Input(
        int, default=0, min=0, max=16, description="The only channel played, 0 every one"
    )
    drums = Input(bool, default=True, description="Play channel 10 on the drum kit")
    length = Input(
        float,
        default=0.0,
        min=0.0,
        description="How long it is in steps at the least; 0 until the last note dies away",
    )
    out = Output("media", id="media", name="Media")
    seconds_out = Output(float, id="seconds", name="Seconds", description="How long it is")

    def run(
        self,
        notes: list,
        tempo: float,
        steps_per_beat: int,
        waveform: str,
        attack: float,
        decay: float,
        sustain: float,
        release: float,
        cutoff: float,
        resonance: float,
        volume: float,
        channel: int,
        drums: bool,
        length: float,
    ) -> dict:
        inst = music.Instrument(waveform, attack, decay, sustain, release, cutoff, resonance)
        path = self.ctx.ops.render_notes(
            notes,
            tempo=tempo,
            steps_per_beat=steps_per_beat,
            instrument=inst,
            volume=volume,
            steps=length,
            channel=channel,
            drums=drums,
        )
        # A WAV's header is 44 bytes, then two bytes a sample.
        frames = (path.stat().st_size - 44) / 2
        return {"media": {"source": str(path), "steps": []}, "seconds": frames / synth.RATE}
