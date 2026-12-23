"""JIG's synth (docs/nodes/notes.md#the-synth): notes played in NumPy, as one channel of 16-bit
samples at 48 kHz, written as a WAV.

Each note is an instrument's voice: an oscillator's waveform (sine, square, sawtooth or
triangle, the square and sawtooth band-limited at their jumps by PolyBLEP, so high notes don't
alias),
shaped by an ADSR envelope (attack, decay and release in seconds, sustain a level) and a
resonant low-pass filter, RBJ's biquad applied by its frequency response over the voice and a
tail long enough for it to ring out. Notes on General MIDI's drum channel, 10, are played by a
drum kit made of tones swept and noise instead, when Drums is on.

A voice depends only on its pitch and how long it's held, so each is made once and added at
each note's start at its velocity: a pattern repeated costs what one bar does. Notes that add up
past full scale are bent down softly rather than clipped (`limited`)."""

from __future__ import annotations

import io
import math
import wave
from dataclasses import dataclass
from typing import Any

import numpy as np

from .notes import DRUMS, Invalid, normalize

RATE = 48000
# The longest sound rendered, in seconds: what's held in memory while it's made.
LONGEST = 20 * 60.0
WAVEFORMS = ("sine", "square", "sawtooth", "triangle")
# The samples of voices kept to play again: 80 MB.
KEPT = 20_000_000
# Where the limiter starts to bend loud samples down (`limited`).
KNEE = 0.9
# Bumped when what the synth makes changes, so a render kept in the cache is made again.
VERSION = 1


@dataclass(frozen=True)
class Instrument:
    """How a note sounds: its waveform, its envelope (seconds, sustain a level from 0 to 1) and
    its filter's cutoff in Hz and resonance (Q, 0.707 none)."""

    waveform: str = "triangle"
    attack: float = 0.005
    decay: float = 0.2
    sustain: float = 0.6
    release: float = 0.15
    cutoff: float = 8000.0
    resonance: float = 0.707

    def checked(self) -> Instrument:
        if self.waveform not in WAVEFORMS:
            raise Invalid(
                "Waveform is sine, square, sawtooth or triangle, not {waveform}",
                waveform=repr(self.waveform),
            )
        for name in ("attack", "decay", "release"):
            v = getattr(self, name)
            if not 0 <= v <= 60:
                raise Invalid(
                    "{name} is seconds, from 0 to 60, not {value}",
                    name=name.title(),
                    value=f"{v:g}",
                )
        if not 0 <= self.sustain <= 1:
            raise Invalid("Sustain is a level from 0 to 1, not {value}", value=f"{self.sustain:g}")
        if not 20 <= self.cutoff <= 20000:
            raise Invalid("Cutoff is from 20 to 20000 Hz, not {value}", value=f"{self.cutoff:g}")
        if not 0.1 <= self.resonance <= 30:
            raise Invalid(
                "Resonance is a Q from 0.1 to 30, not {value}", value=f"{self.resonance:g}"
            )
        return self


def frequency(pitch: int) -> float:
    """A MIDI note number's frequency, A4 (69) at 440 Hz, in equal temperament."""
    return 440.0 * 2.0 ** ((pitch - 69) / 12)


def render(
    notes: Any,
    *,
    tempo: float = 120.0,
    steps_per_beat: int = 4,
    instrument: Instrument | None = None,
    volume: float = 0.5,
    steps: float = 0.0,
    channel: int = 0,
    drums: bool = True,
) -> np.ndarray:
    """Notes played, as float32 samples at RATE: those of `channel` (0 every one), each step
    `1 / steps_per_beat` of a beat at `tempo`, `steps` long at the least, else until the last
    sound has died away. Channel 10 is the drum kit's when `drums` is on."""
    inst = (instrument or Instrument()).checked()
    if not 1 <= tempo <= 1000:
        raise Invalid("Tempo is from 1 to 1000 beats a minute, not {tempo}", tempo=f"{tempo:g}")
    if not 0 <= volume <= 1:
        raise Invalid("Volume is from 0 to 1, not {volume}", volume=f"{volume:g}")
    found = [n for n in normalize(notes) if not channel or n["channel"] == channel]
    step = 60.0 / tempo / steps_per_beat
    voices: dict[tuple[bool, int, int], np.ndarray] = {}
    kept = 0
    end = round(max(0.0, steps) * step * RATE)
    # Checked before any voice is made, so a note too long isn't made to find out.
    last = max([0] + [round((n["start"] + n["length"]) * step * RATE) for n in found])
    _within(max(end, last))
    # Room for the longest tail after the last note: its release and filter's, or a cymbal's.
    out = np.zeros(max(end, last + round(inst.release * RATE) + 3 * RATE), dtype=np.float32)
    used = end
    for n in found:
        drum = drums and n["channel"] == DRUMS
        at = round(n["start"] * step * RATE)
        held = 0 if drum else max(1, round(n["length"] * step * RATE))
        key = (drum, n["pitch"], held)
        voice = voices.get(key)
        if voice is None:
            voice = drum_voice(n["pitch"]) if drum else note_voice(inst, *key[1:])
            # Kept to play again while they're few, so a file of every length isn't all held.
            if kept + len(voice) <= KEPT:
                voices[key] = voice
                kept += len(voice)
        out[at : at + len(voice)] += voice * np.float32(volume * n["velocity"] / 127)
        used = max(used, at + len(voice))
    _within(used)
    out = out[:used]
    return out


def _within(end: int) -> None:
    if end > LONGEST * RATE:
        raise Invalid(
            "The notes last {minutes} minutes, longer than the {most} the synth plays",
            minutes=f"{end / RATE / 60:.1f}",
            most=f"{LONGEST / 60:g}",
        )


def limited(samples: np.ndarray) -> np.ndarray:
    """Samples kept under full scale: as they are up to KNEE, and bent smoothly towards 1 past
    it, so notes played together that add up past full scale don't crack as clipping does."""
    out = samples.astype(np.float32, copy=True)
    over = np.abs(out) > KNEE
    x = np.abs(out[over])
    out[over] = np.sign(out[over]) * (KNEE + (1 - KNEE) * np.tanh((x - KNEE) / (1 - KNEE)))
    return out


def wav(samples: np.ndarray) -> bytes:
    """Samples as a WAV of one channel of 16-bit samples at RATE, `limited` first."""
    pcm = np.clip(np.rint(limited(samples) * 32767.0), -32768, 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


# ── Voices ───────────────────────────────────────────────────────────────────


def _blep(phase: np.ndarray, dt: float) -> np.ndarray:
    """PolyBLEP's correction near a waveform's jump at phase 0, `dt` a sample's phase."""
    out = np.zeros_like(phase)
    lo = phase < dt
    x = phase[lo] / dt
    out[lo] = 2 * x - x * x - 1
    hi = phase > 1 - dt
    x = (phase[hi] - 1) / dt
    out[hi] = x * x + 2 * x + 1
    return out


def oscillator(waveform: str, hz: float, n: int) -> np.ndarray:
    """`n` samples of a waveform at `hz`, from -1 to 1, starting at phase 0."""
    dt = min(hz / RATE, 0.5)
    phase = (np.arange(n, dtype=np.float64) * dt) % 1.0
    if waveform == "sine":
        out = np.sin(2 * math.pi * phase)
    elif waveform == "sawtooth":
        out = 2 * phase - 1 - _blep(phase, dt)
    elif waveform == "square":
        out = np.where(phase < 0.5, 1.0, -1.0) + _blep(phase, dt) - _blep((phase + 0.5) % 1, dt)
    else:
        out = 1 - 4 * np.abs(phase - 0.5)
    return out


def envelope(inst: Instrument, held: int) -> np.ndarray:
    """ADSR over a note held `held` samples, then its release from the level it reached."""
    a = round(inst.attack * RATE)
    d = round(inst.decay * RATE)
    r = round(inst.release * RATE)
    i = np.arange(held, dtype=np.float64)
    attack = i / a if a else np.ones(held)
    decay = 1 - (1 - inst.sustain) * np.clip((i - a) / d if d else 1.0, 0, 1)
    env = np.where(i < a, attack, decay)
    tail = env[-1] * (1 - np.arange(1, r + 1) / r) if r else np.zeros(0)
    return np.concatenate([env, tail])


def lowpass(samples: np.ndarray, cutoff: float, q: float) -> np.ndarray:
    """RBJ's resonant low-pass biquad, applied through its frequency response with enough
    silence after for its ringing to die away (which the result keeps)."""
    w0 = 2 * math.pi * min(cutoff, RATE * 0.45) / RATE
    alpha = math.sin(w0) / (2 * q)
    c = math.cos(w0)
    b = np.array([(1 - c) / 2, 1 - c, (1 - c) / 2])
    a = np.array([1 + alpha, -2 * c, 1 - alpha])
    # The resonance's ringing decays by e in 2Q/w0 samples: eight of those, at most a second.
    tail = min(RATE, int(8 * 2 * q / w0) + 64)
    n = len(samples) + tail
    size = 1 << (n - 1).bit_length()
    z = np.exp(-1j * np.linspace(0, math.pi, size // 2 + 1))
    h = (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
    return np.fft.irfft(np.fft.rfft(samples, size) * h, size)[:n]


def note_voice(inst: Instrument, pitch: int, held: int) -> np.ndarray:
    """A note of the instrument's at full velocity, held `held` samples, its release after."""
    env = envelope(inst, held)
    out = oscillator(inst.waveform, frequency(pitch), len(env)) * env
    if inst.cutoff < 20000:
        out = lowpass(out, inst.cutoff, inst.resonance)
    return out.astype(np.float32)


def _noise(pitch: int, n: int) -> np.ndarray:
    """White noise, the same for a drum each time it's played."""
    return np.random.default_rng(pitch).uniform(-1, 1, n)


def _bright(pitch: int, n: int) -> np.ndarray:
    """Noise with its low end taken away, for cymbals and hats."""
    noise = _noise(pitch, n + 2)
    return (noise[2:] - 2 * noise[1:-1] + noise[:-2]) / 4


def _decay(t: np.ndarray, seconds: float) -> np.ndarray:
    return np.exp(-t / seconds)


def _sweep(t: np.ndarray, low: float, high: float, seconds: float) -> np.ndarray:
    """A sine falling from `high` Hz to `low`, as a drum's skin does."""
    hz = low + (high - low) * np.exp(-t / seconds)
    return np.sin(2 * math.pi * np.cumsum(hz) / RATE)


_KICKS, _SNARES = {35, 36}, {38, 40}
_HATS = {42: 0.02, 44: 0.012, 46: 0.15}
_TOMS = {41, 43, 45, 47, 48, 50}
_CYMBALS = {49: 0.6, 52: 0.5, 55: 0.3, 57: 0.6}
_RIDES = {51, 53, 59}


def drum_voice(pitch: int) -> np.ndarray:
    """A General MIDI drum's sound, at full velocity: kicks, snares, rim, clap, hats, toms,
    cymbals, rides, tambourine and cowbell; another note a short tick at its pitch. Each peaks at
    0.8."""

    def span(seconds: float) -> np.ndarray:
        return np.arange(round(seconds * RATE), dtype=np.float64) / RATE

    if pitch in _KICKS:
        t = span(0.5)
        out = (
            _sweep(t, 48, 160, 0.035) * _decay(t, 0.16)
            + _noise(pitch, len(t)) * _decay(t, 0.002) * 0.3
        )
    elif pitch in _SNARES:
        t = span(0.3)
        out = _bright(pitch, len(t)) * 1.6 * _decay(t, 0.07) + _sweep(t, 180, 260, 0.01) * 0.5 * (
            _decay(t, 0.06)
        )
    elif pitch == 37:  # rim
        t = span(0.06)
        out = np.sin(2 * math.pi * 1700 * t) * _decay(t, 0.008) + _bright(pitch, len(t)) * _decay(
            t, 0.004
        )
    elif pitch == 39:  # clap: three quick bursts and a tail
        t = span(0.35)
        bursts = sum(_decay(np.maximum(t - s, 0), 0.004) * (t >= s) for s in (0, 0.011, 0.022))
        out = _bright(pitch, len(t)) * 1.8 * (bursts + 0.6 * _decay(t, 0.09) * (t >= 0.022))
    elif pitch in _HATS:
        t = span(_HATS[pitch] * 6)
        out = _bright(pitch, len(t)) * 2 * _decay(t, _HATS[pitch])
    elif pitch in _TOMS:
        t = span(0.5)
        hz = frequency(pitch)
        out = _sweep(t, hz, hz * 1.6, 0.03) * _decay(t, 0.18)
    elif pitch in _CYMBALS:
        t = span(_CYMBALS[pitch] * 4)
        out = _bright(pitch, len(t)) * 1.5 * _decay(t, _CYMBALS[pitch])
    elif pitch in _RIDES:
        t = span(1.5)
        bell = sum(np.sin(2 * math.pi * hz * t) for hz in (3150, 4720, 6210)) / 3
        out = (_bright(pitch, len(t)) + bell * 0.4) * _decay(t, 0.4)
    elif pitch == 54:  # tambourine
        t = span(0.3)
        out = _bright(pitch, len(t)) * 2 * _decay(t, 0.06)
    elif pitch == 56:  # cowbell
        t = span(0.35)
        out = np.sign(np.sin(2 * math.pi * 540 * t)) + np.sign(np.sin(2 * math.pi * 800 * t))
        out = out * 0.3 * _decay(t, 0.07)
    else:
        t = span(0.15)
        out = (np.sin(2 * math.pi * frequency(pitch) * t) + _bright(pitch, len(t))) * _decay(
            t, 0.03
        )
    return (out * (0.8 / max(float(np.abs(out).max()), 1e-9))).astype(np.float32)
