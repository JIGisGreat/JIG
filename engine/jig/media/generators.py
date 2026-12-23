"""Sound made rather than read (docs/nodes/media/reading-and-editing.md#generating-sound): a recipe
that starts from `generate`, a tone, noise or silence, checked as a model or a link gives it, and as
the FFmpeg source filter that makes it, `aevalsrc`, `anoisesrc` or `anullsrc`, in stereo at 48
kHz."""

from __future__ import annotations

from typing import Any

from .reading import Invalid, number

KINDS = ("tone", "noise", "silence")
WAVEFORMS = [
    ("sine", "Sine"),
    ("square", "Square"),
    ("sawtooth", "Sawtooth"),
    ("triangle", "Triangle"),
]
NOISES = [("white", "White"), ("pink", "Pink"), ("brown", "Brown")]
# What each kind takes, besides its kind.
FIELDS: dict[str, tuple[str, ...]] = {
    "tone": ("waveform", "frequency", "amplitude", "duration"),
    "noise": ("colour", "amplitude", "seed", "duration"),
    "silence": ("duration",),
}
RATE = 48000
# The longest sound made, in seconds: ten hours.
LONGEST = 36000.0
# A tone's highest frequency: the most anyone hears, under half of RATE.
HIGHEST = 20000.0

# Each waveform's sample at time t, from -1 to 1, for aevalsrc: `{f}` the frequency. The naive
# ones, which alias a little at high frequencies, as Blender's and most synths' simple ones do.
_SAW = "2*({f}*t-floor({f}*t+0.5))"
_WAVES = {
    "sine": "sin(2*PI*{f}*t)",
    "square": "sgn(sin(2*PI*{f}*t))",
    "sawtooth": _SAW,
    "triangle": f"(2*abs({_SAW})-1)",
}


def checked(value: Any) -> dict[str, Any]:
    """A recipe's `generate`, its fields checked and filled in, since a model can write one."""
    if not isinstance(value, dict) or value.get("kind") not in KINDS:
        raise Invalid("Media's generate is an object whose kind is tone, noise or silence")
    kind = value["kind"]
    extra = [k for k in value if k != "kind" and k not in FIELDS[kind]]
    if extra:
        raise Invalid(
            "A {kind}'s generate has {extra}, which it doesn't take: it takes {takes}",
            kind=kind,
            extra=", ".join(map(repr, extra)),
            takes=", ".join(FIELDS[kind]),
        )
    duration = float(number(value.get("duration", 5.0)))
    if not 0 < duration <= LONGEST:
        raise Invalid(
            "Duration is seconds, more than 0 and at most {most}, not {duration}",
            most=f"{LONGEST:g}",
            duration=f"{duration:g}",
        )
    out: dict[str, Any] = {"kind": kind, "duration": duration}
    if kind == "silence":
        return out
    amplitude = float(number(value.get("amplitude", 0.5)))
    if not 0 <= amplitude <= 1:
        raise Invalid(
            "Amplitude is from 0 (silent) to 1 (full scale), not {amplitude}",
            amplitude=f"{amplitude:g}",
        )
    out["amplitude"] = amplitude
    if kind == "tone":
        waveform = value.get("waveform", "sine")
        if waveform not in _WAVES:
            raise Invalid(
                "Waveform is sine, square, sawtooth or triangle, not {waveform}",
                waveform=repr(waveform),
            )
        frequency = float(number(value.get("frequency", 440.0)))
        if not 1 <= frequency <= HIGHEST:
            raise Invalid(
                "Frequency is from 1 to {most} Hz, not {frequency}",
                most=f"{HIGHEST:g}",
                frequency=f"{frequency:g}",
            )
        return {**out, "waveform": waveform, "frequency": frequency}
    colour = value.get("colour", "white")
    if colour not in dict(NOISES):
        raise Invalid("Colour is white, pink or brown, not {colour}", colour=repr(colour))
    seed = int(number(value.get("seed", 0), int))
    if not 0 <= seed < 2**31:
        raise Invalid("Seed is a whole number from 0, not {seed}", seed=seed)
    return {**out, "colour": colour, "seed": seed}


def generated(value: Any) -> dict[str, Any]:
    """Generated sound as Media: a recipe that starts from it, with no steps."""
    return {"generate": checked(value), "steps": []}


def source(g: dict[str, Any]) -> str:
    """FFmpeg's source filter for a checked `generate`: stereo at RATE, as long as its
    duration."""
    d = f"{g['duration']:.6f}"
    if g["kind"] == "silence":
        return f"anullsrc=channel_layout=stereo:sample_rate={RATE},atrim=duration={d}"
    a = f"{g['amplitude']:.6g}"
    if g["kind"] == "tone":
        wave = _WAVES[g["waveform"]].format(f=f"{g['frequency']:.6g}")
        return f"aevalsrc=exprs={a}*{wave}:channel_layout=stereo:sample_rate={RATE}:duration={d}"
    # anoisesrc makes one channel: both sides the same.
    return (
        f"anoisesrc=colour={g['colour']}:amplitude={a}:seed={g['seed']}:sample_rate={RATE}:"
        f"duration={d},pan=stereo|c0=c0|c1=c0"
    )


def title(g: dict[str, Any]) -> str:
    """What generated sound is called in messages."""
    if g["kind"] == "tone":
        return f"a {g['frequency']:g} Hz {g['waveform']} tone"
    if g["kind"] == "noise":
        return f"{g['colour']} noise"
    return "silence"
