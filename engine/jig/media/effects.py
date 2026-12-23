"""Sound effects as Media's steps (docs/nodes/media/reading-and-editing.md#sound-effects):
Equalizer's, Dynamics', Echo's, Modulation's and Pitch's, checked as a model or a link gives them,
and as FFmpeg's audio filters in the recipe's one graph. Reverb convolves the sound with an impulse,
a file's sound or a room made of noise dying away, by `afir`."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .filters import atempo
from .reading import Invalid, number

if TYPE_CHECKING:
    from .graph import Graph, Part

EQUALIZERS = [
    ("low_pass", "Low Pass"),
    ("high_pass", "High Pass"),
    ("band_pass", "Band Pass"),
    ("notch", "Notch"),
    ("low_shelf", "Low Shelf"),
    ("high_shelf", "High Shelf"),
    ("peak", "Peak"),
]
DYNAMICS = [("compressor", "Compressor"), ("limiter", "Limiter"), ("gate", "Gate")]
ECHOES = [("echo", "Echo"), ("reverb", "Reverb")]
MODULATIONS = [
    ("chorus", "Chorus"),
    ("flanger", "Flanger"),
    ("phaser", "Phaser"),
    ("tremolo", "Tremolo"),
    ("vibrato", "Vibrato"),
]
KINDS = {"equalize": EQUALIZERS, "dynamics": DYNAMICS, "echo": ECHOES, "modulate": MODULATIONS}

# Each step's numbers: its default, least and most, its name in messages and its unit.
_NUMBERS: dict[str, dict[str, tuple[float, float, float, str, str]]] = {
    "equalize": {
        "frequency": (1000.0, 10.0, 20000.0, "Frequency", " Hz"),
        "q": (0.707, 0.1, 20.0, "Q", ""),
        "gain": (0.0, -30.0, 30.0, "Gain", " dB"),
    },
    "dynamics": {
        "threshold": (-20.0, -60.0, 0.0, "Threshold", " dB"),
        "ratio": (4.0, 1.0, 20.0, "Ratio", ""),
        "attack": (20.0, 0.1, 2000.0, "Attack", " ms"),
        "release": (250.0, 1.0, 8000.0, "Release", " ms"),
        "makeup": (0.0, 0.0, 36.0, "Makeup", " dB"),
    },
    "echo": {
        "delay": (300.0, 1.0, 5000.0, "Delay", " ms"),
        "decay": (0.5, 0.0, 0.95, "Decay", ""),
        "room": (1.5, 0.1, 10.0, "Room", " s"),
        "mix": (0.3, 0.0, 1.0, "Mix", ""),
    },
    "modulate": {
        "rate": (1.0, 0.1, 20.0, "Rate", " Hz"),
        "depth": (0.5, 0.0, 1.0, "Depth", ""),
    },
    "pitch": {"semitones": (0.0, -24.0, 24.0, "Semitones", "")},
}
OPS = tuple(_NUMBERS)
# What each step takes besides its op: Echo's Reverb takes Media too, its impulse.
FIELDS = {
    op: (*(("kind",) if op in KINDS else ()), *numbers, *(("media",) if op == "echo" else ()))
    for op, numbers in _NUMBERS.items()
}
_EQ = {
    "low_pass": "lowpass",
    "high_pass": "highpass",
    "band_pass": "bandpass",
    "notch": "bandreject",
    "low_shelf": "lowshelf",
    "high_shelf": "highshelf",
    "peak": "equalizer",
}
# The longest impulse convolved, in seconds, as FFmpeg's afir takes by default.
LONGEST_IMPULSE = 30.0


def checked(step: dict[str, Any]) -> dict[str, Any]:
    """An effect's step, its numbers checked against their ranges and filled in."""
    op = step["op"]
    out: dict[str, Any] = {"op": op}
    if op in KINDS:
        kinds = dict(KINDS[op])
        kind = step.get("kind", KINDS[op][0][0])
        if kind not in kinds:
            raise Invalid(
                "Media's {op} step's kind is {kinds}, not {kind}",
                op=op,
                kinds=", ".join(kinds),
                kind=repr(kind),
            )
        out["kind"] = kind
    for key, (default, least, most, name, unit) in _NUMBERS[op].items():
        value = float(number(step.get(key, default)))
        if not least <= value <= most:
            raise Invalid(
                "{name} is from {least} to {most}{unit}, not {value}",
                name=name,
                least=f"{least:g}",
                most=f"{most:g}",
                unit=unit,
                value=f"{value:g}",
            )
        out[key] = value
    kind = out.get("kind")
    if kind == "limiter" and out["threshold"] < -24:
        raise Invalid("A limiter's Threshold is from -24 to 0 dB")
    if kind == "limiter" and out["attack"] > 80:
        raise Invalid("A limiter's Attack is at most 80 ms")
    if kind == "flanger" and out["rate"] > 10:
        raise Invalid("A flanger's Rate is at most 10 Hz")
    if kind == "phaser" and out["rate"] > 2:
        raise Invalid("A phaser's Rate is at most 2 Hz")
    if step.get("media") is not None:
        if kind != "reverb":
            raise Invalid("Only Reverb takes Media, its impulse response")
        out["media"] = step["media"]
    return out


def _db(value: float) -> str:
    """Decibels as the gain FFmpeg's dynamics filters take."""
    return f"{10 ** (value / 20):.6g}"


def chain(s: dict[str, Any], rate: int) -> list[str]:
    """An effect but Reverb as filters on the sound, at its sample rate (0 when not known)."""
    op, kind = s["op"], s.get("kind", "")
    if op == "equalize":
        if rate and s["frequency"] >= rate / 2:
            raise Invalid(
                "Frequency is under half the sound's sample rate, {most} Hz",
                most=f"{rate / 2:g}",
            )
        out = f"{_EQ[kind]}=f={s['frequency']:g}:t=q:w={s['q']:g}"
        return [out + (f":g={s['gain']:g}" if kind in ("low_shelf", "high_shelf", "peak") else "")]
    if op == "dynamics":
        times = f"attack={s['attack']:g}:release={s['release']:g}"
        threshold = _db(s["threshold"])
        out = {
            "compressor": f"acompressor=threshold={threshold}:ratio={s['ratio']:g}:{times}",
            "limiter": f"alimiter=limit={threshold}:{times}:level=0",
            "gate": f"agate=threshold={threshold}:ratio={s['ratio']:g}:{times}",
        }[kind]
        return [out, *([f"volume={s['makeup']:g}dB"] if s["makeup"] else [])]
    if op == "echo":
        # Repeats every Delay, the first at Mix and each Decay times the last, until they're
        # too quiet to hear or past aecho's longest delay; the sound itself at 1 - Mix.
        mix, decay, delay = s["mix"], s["decay"], s["delay"]
        if not mix:
            return []
        taps, level = [], mix
        while level >= 0.001 and delay * (len(taps) + 1) <= 90000 and len(taps) < 32:
            taps.append((delay * (len(taps) + 1), level))
            level *= decay
        delays = "|".join(f"{d:g}" for d, _ in taps)
        decays = "|".join(f"{v:.6g}" for _, v in taps)
        return [f"aecho=in_gain={1 - mix:.6g}:out_gain=1:delays={delays}:decays={decays}"]
    if op == "modulate":
        r, d = s["rate"], s["depth"]
        return [
            {
                "chorus": f"chorus=0.7:0.9:45|60:0.5|0.4:{r:g}|{r * 1.3:.6g}:"
                f"{0.1 + 3 * d:.6g}|{0.1 + 4 * d:.6g}",
                "flanger": f"flanger=delay=0:depth={10 * d:.6g}:regen=0:width=71:speed={r:g}",
                "phaser": f"aphaser=in_gain=0.4:out_gain=0.74:delay=3:decay={0.2 + 0.7 * d:.6g}:"
                f"speed={r:g}:type=t",
                "tremolo": f"tremolo=f={r:g}:d={d:g}",
                "vibrato": f"vibrato=f={r:g}:d={d:g}",
            }[kind]
        ]
    # Pitch: played faster or slower at the same rate, then back to its length.
    if not s["semitones"]:
        return []
    rate = rate or 48000
    factor = 2 ** (s["semitones"] / 12)
    return [
        f"aresample={rate}",
        f"asetrate={round(rate * factor)}",
        f"aresample={rate}",
        *atempo(1 / factor),
    ]


def apply(graph: Graph, part: Part, s: dict[str, Any], parts: dict[int, Part]) -> None:
    """An effect's step on a part's sound; nothing when it has none."""
    audio = part.audio
    if not audio:
        return
    if s.get("kind") != "reverb":
        audio.filters += chain(s, part.sample_rate)
        if s.get("kind") in ("echo", "chorus") and part.duration:
            # Their delays ring on past the end: kept to the sound's length, as Reverb is.
            audio.filters.append(f"atrim=end={part.duration:.6f}")
        return
    rate = part.sample_rate or 48000
    if "media" in s:
        impulse = parts[id(s["media"])].audio
        if not impulse:
            raise Invalid("Reverb's Impulse has no sound to convolve with")
        impulse.filters.append(f"atrim=duration={LONGEST_IMPULSE:g}")
        ir = graph.flush(impulse, "a")
    else:
        # A room: noise on each side, different, dying away to -60 dB over Room seconds,
        # its highs softened.
        room = s["room"]
        sides = []
        for seed in (1, 2):
            sides.append(
                graph.made(
                    f"anoisesrc=colour=white:seed={seed}:sample_rate={rate}:duration={room:g}", "a"
                )
            )
        ir = graph.label("a")
        graph.chains.append(
            f"{''.join(sides)}join=inputs=2:channel_layout=stereo,"
            f"aeval=exprs=val(ch)*exp(-6.9*t/{room:g}):c=same,lowpass=f=6000{ir}"
        )
    dry, wet, quiet, effect, out = (graph.label("a") for _ in range(5))
    mix = s["mix"]
    graph.chains += [
        f"{graph.flush(audio, 'a')}asplit{dry}{wet}",
        f"{dry}volume={1 - mix:.6g}{quiet}",
        f"{wet}{ir}afir,volume={mix:.6g}{effect}",
        f"{quiet}{effect}amix=inputs=2:duration=first:normalize=0{out}",
    ]
    audio.label, audio.filters = out, []
