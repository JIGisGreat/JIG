"""The sound effects (docs/nodes/media/reading-and-editing.md#sound-effects): Equalizer, Dynamics,
Echo, Modulation and Pitch as Media's steps, with real FFmpeg on tones made for the test."""

import shutil
import subprocess

import pytest
from helpers import link, node, sock
from test_files import run_root
from test_media import fresh_encoders, info, make, media_ops  # noqa: F401  (fixtures)
from test_media_edits import loudness, saved_as
from test_media_encoding import graph, plan

from jig import media

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg isn't installed"
)


def tone(frequency=1000.0, seconds=2.0, *steps):
    made = media.generated({"kind": "tone", "frequency": frequency, "duration": seconds})
    return {**made, "steps": list(steps)}


def pitch_of(path) -> float:
    """A tone's frequency, from how often it crosses zero."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-f", "s16le", "-"],
        capture_output=True,
        check=True,
    ).stdout
    samples = memoryview(raw).cast("h")
    ups = sum(1 for a, b in zip(samples, samples[1:], strict=False) if a < 0 <= b)
    return ups / (len(samples) / 48000)


EVERY = [
    *({"op": "equalize", "kind": k} for k, _ in media.EQUALIZERS),
    *({"op": "dynamics", "kind": k} for k, _ in media.DYNAMICS),
    *({"op": "echo", "kind": k} for k, _ in media.ECHOES),
    *({"op": "modulate", "kind": k} for k, _ in media.MODULATIONS),
    {"op": "pitch", "semitones": -5},
]


def test_every_effect_runs_through_ffmpeg_and_keeps_its_length(ops, tmp_path):
    for n, step in enumerate(EVERY):
        got = info(ops, tmp_path, saved_as(ops, tone(440, 2, step), f"{n}.wav").name)
        assert got["duration"] == pytest.approx(2.0, abs=0.05), step
        assert got["channels"] == 2, step


def test_effects_change_the_sound_as_they_say(ops, tmp_path):
    def level(name, *steps, frequency=1000.0):
        return loudness(saved_as(ops, tone(frequency, 2, *steps), name))

    # A 1000 Hz tone through a low pass at 200 Hz is mostly gone; a high pass keeps it.
    cut = {"op": "equalize", "kind": "low_pass", "frequency": 200}
    assert level("low.wav", cut) < -20
    assert level("high.wav", {**cut, "kind": "high_pass"}) == pytest.approx(-6, abs=1)
    assert level("peak.wav", {"op": "equalize", "kind": "peak", "gain": 6}) == pytest.approx(
        0, abs=1
    )
    # A limiter at -12 dB holds the tone's -6 dB peaks under it; Makeup raises it after.
    limit = {"op": "dynamics", "kind": "limiter", "threshold": -12}
    assert level("limited.wav", limit) == pytest.approx(-12, abs=1)
    assert level("made-up.wav", {**limit, "makeup": 3}) == pytest.approx(-9, abs=1)
    # A compressor at -20 dB, 4:1, brings the tone well down once it has started.
    squeeze = {"op": "dynamics", "kind": "compressor", "threshold": -20, "ratio": 4}
    assert level("squeezed.wav", squeeze, {"op": "trim", "start": 1}) < -12
    # A fifth up is 1.5 times the frequency, its length kept.
    up = saved_as(ops, tone(440, 2, {"op": "pitch", "semitones": 7}), "up.wav")
    assert pitch_of(up) == pytest.approx(440 * 2 ** (7 / 12), rel=0.02)
    assert info(ops, tmp_path, "up.wav")["duration"] == pytest.approx(2, abs=0.05)
    # An echo with Mix 0 is the sound as it was.
    assert level("dry.wav", {"op": "echo", "mix": 0}) == pytest.approx(-6, abs=0.5)


def test_reverb_convolves_with_a_room_or_an_impulse(ops, tmp_path):
    p = plan(tmp_path, steps=[{"op": "echo", "kind": "reverb", "room": 2, "mix": 0.4}])
    text = graph(p)
    assert "anoisesrc=colour=white:seed=1:sample_rate=44100:duration=2" in text
    assert "aeval=exprs=val(ch)*exp(-6.9*t/2):c=same" in text
    assert "afir,volume=0.4" in text and "volume=0.6" in text
    # A file's sound as the impulse, compiled before the step that uses it.
    make(ops.paths.files / "click.wav", "-vn", seconds=0.5)
    impulse = {"source": "click.wav", "steps": []}
    step = {"op": "echo", "kind": "reverb", "mix": 1, "media": impulse}
    got = info(ops, tmp_path, saved_as(ops, tone(440, 2, step), "verb.wav").name)
    assert got["duration"] == pytest.approx(2, abs=0.05)
    checked = media.recipe(tone(440, 2, step), ops.paths.files)
    assert checked["steps"][0]["media"]["source"].endswith("click.wav")
    assert media.leaves(checked)[-1].endswith("click.wav")
    # Echo repeats every Delay, each Decay times the last, the sound at 1 - Mix.
    p = plan(tmp_path, steps=[{"op": "echo", "delay": 250, "decay": 0.1, "mix": 0.5}])
    assert "aecho=in_gain=0.5:out_gain=1:delays=250|500|750:decays=0.5|0.05|0.005" in graph(p)


def test_effects_are_checked_as_a_model_may_write_them(ops, tmp_path):
    for wrong, said in (
        ({"op": "equalize", "kind": "boost"}, "kind is low_pass, high_pass"),
        ({"op": "equalize", "frequency": 5}, "Frequency is from 10 to 20000 Hz"),
        ({"op": "dynamics", "ratio": 50}, "Ratio is from 1 to 20"),
        ({"op": "dynamics", "kind": "limiter", "threshold": -40}, "limiter's Threshold"),
        ({"op": "modulate", "kind": "phaser", "rate": 5}, "phaser's Rate is at most 2"),
        ({"op": "pitch", "semitones": 30}, "Semitones is from -24 to 24"),
        ({"op": "pitch", "kind": "up"}, "doesn't take: it takes semitones"),
        ({"op": "echo", "colour": "red"}, "it takes kind, delay, decay, room, mix, media"),
        ({"op": "echo", "kind": "echo", "media": tone()}, "Only Reverb takes Media"),
    ):
        with pytest.raises(media.Invalid, match=said):
            media.recipe({**tone(), "steps": [wrong]}, ops.paths.files)
    # Under half the sound's sample rate, where a filter's frequency means something.
    high = [{"op": "equalize", "frequency": 15000}]
    with pytest.raises(media.Invalid, match="under half the sound's sample rate, 11025 Hz"):
        plan(tmp_path, info={"sample_rate": 22050}, steps=high)


def test_the_effects_nodes_add_steps(ops, tmp_path):
    run_root(
        [
            node("tone", "media.tone", values={"duration": 1}),
            node("room", "media.noise", values={"duration": 0.3}),
            node("eq", "media.equalizer", values={"operation": "high_shelf", "gain": -6}),
            node("verb", "media.echo", values={"operation": "reverb", "mix": 0.5}),
            node("wobble", "media.modulation", values={"operation": "tremolo", "rate": 4}),
            node("down", "media.pitch", values={"semitones": -12}),
            node("save", "media.save", values={"file": "fx.wav", "container": "file"}),
        ],
        [
            link("tone", "media", "eq", "media"),
            link("eq", "media", "verb", "media"),
            link("room", "media", "verb", "impulse"),
            link("verb", "media", "wobble", "media"),
            link("wobble", "media", "down", "media"),
            link("down", "media", "save", "media"),
            link("save", "path", "out", "path"),
        ],
        [sock("path", "string")],
        tmp_path,
        ops=ops,
    )
    assert info(ops, tmp_path, "fx.wav")["duration"] == pytest.approx(1.0, abs=0.05)
    # Impulse is only Reverb's, and empty is a room: Echo and Reverb run with it unlinked.
    for operation in ("echo", "reverb"):
        run_root(
            [
                node("tone", "media.tone", values={"duration": 1}),
                node("echo", "media.echo", values={"operation": operation}),
                node(
                    "save", "media.save", values={"file": f"{operation}.wav", "container": "file"}
                ),
            ],
            [
                link("tone", "media", "echo", "media"),
                link("echo", "media", "save", "media"),
                link("save", "path", "out", "path"),
            ],
            [sock("path", "string")],
            tmp_path,
            ops=ops,
        )
        assert info(ops, tmp_path, f"{operation}.wav")["duration"] == pytest.approx(1, abs=0.05)
