"""JIG's synth (docs/nodes/notes.md#the-synth): notes played in NumPy at their pitch, time and
velocity, the envelope and filter, the drum kit, the limiter, the WAV kept in the cache once,
and Render Notes."""

import io
import time
import wave

import numpy as np
import pytest
from helpers import link, node, sock
from test_files import run_root
from test_media import media_ops  # noqa: F401  (the ops fixture)

from jig import music
from jig.music import synth
from jig.operations.errors import Invalid

RATE = synth.RATE


def peak_hz(samples: np.ndarray) -> float:
    spectrum = np.abs(np.fft.rfft(samples * np.hanning(len(samples))))
    return float(np.argmax(spectrum)) * RATE / len(samples)


def test_a_note_is_played_at_its_pitch_time_and_velocity():
    inst = synth.Instrument(waveform="sine", attack=0, decay=0, sustain=1, release=0, cutoff=20000)
    # A4 (69) for a beat at 120, starting on the second beat: half a second each.
    notes = [{"pitch": 69, "start": 4, "length": 4, "velocity": 127}]
    out = synth.render(notes, instrument=inst, volume=1.0)
    assert len(out) == RATE  # silence for half a second, then the note's
    assert np.abs(out[: RATE // 2 - 1]).max() == 0
    assert abs(peak_hz(out[RATE // 2 :]) - 440) < 4
    assert abs(np.abs(out).max() - 1) < 1e-3
    # Half the velocity is half as loud; C5 an octave and a third higher.
    half = synth.render([{**notes[0], "velocity": 64}], instrument=inst, volume=1.0)
    assert abs(np.abs(half).max() - 64 / 127) < 1e-3
    high = synth.render([{**notes[0], "pitch": 72}], instrument=inst, volume=1.0)
    assert abs(peak_hz(high[RATE // 2 :]) - 523.25) < 4
    # Length keeps rests at the end; Channel plays only its notes.
    assert len(synth.render(notes, instrument=inst, steps=16)) == 2 * RATE
    assert not len(synth.render(notes, instrument=inst, channel=2))


def test_the_envelope_and_filter_shape_a_note():
    inst = synth.Instrument(attack=0.1, decay=0.1, sustain=0.5, release=0.2)
    env = synth.envelope(inst, RATE)  # held a second
    assert len(env) == RATE + RATE // 5
    assert env[0] == 0 and abs(env[RATE // 10] - 1) < 1e-3
    assert abs(env[RATE // 2] - 0.5) < 1e-6 and env[-1] == 0
    # Its waveforms, the filter taking a sawtooth's high harmonics away.
    for w in synth.WAVEFORMS:
        wave_ = synth.oscillator(w, 220, RATE)
        assert np.abs(wave_).max() <= 1.2 and abs(peak_hz(wave_) - 220) < 2
    saw = synth.oscillator("sawtooth", 220, RATE)
    dull = synth.lowpass(saw, 500, 0.707)[:RATE]

    def high(x: np.ndarray) -> float:
        spectrum = np.abs(np.fft.rfft(x)) ** 2
        return float(spectrum[2000 * len(x) // RATE :].sum() / spectrum.sum())

    assert high(dull) < high(saw) / 20
    for wrong, said in (
        (synth.Instrument(waveform="organ"), "Waveform is"),
        (synth.Instrument(sustain=2), "Sustain"),
        (synth.Instrument(cutoff=5), "Cutoff"),
    ):
        with pytest.raises(music.Invalid, match=said):
            synth.render([{"pitch": 60}], instrument=wrong)


def test_drums_are_played_on_channel_10_and_loud_notes_are_limited():
    notes, _ = music.pattern("kick: x...\nsnare: ..x.\nhat: x.x.\ncowbell: ...x")
    out = synth.render(notes, tempo=120)
    assert len(out) > RATE // 2 and np.isfinite(out).all()
    for pitch in range(27, 88):
        voice = synth.drum_voice(pitch)
        assert abs(np.abs(voice).max() - 0.8) < 1e-3
    # Without Drums, channel 10 is the instrument's like any other.
    plain = synth.render(notes, drums=False, instrument=synth.Instrument(release=0, cutoff=20000))
    assert len(plain) == round(1.0 * RATE / 2)
    # Eight notes together at full volume add past full scale, and are bent under it.
    chord = [{"pitch": p, "length": 4} for p in range(60, 68)]
    loud = synth.render(chord, volume=1.0)
    assert np.abs(loud).max() > 1
    kept = synth.limited(loud)
    assert np.abs(kept).max() <= 1 and np.allclose(
        kept[np.abs(loud) < 0.5], loud[np.abs(loud) < 0.5]
    )
    with wave.open(io.BytesIO(synth.wav(loud))) as w:
        assert (w.getnchannels(), w.getframerate(), w.getnframes()) == (1, RATE, len(loud))


def test_notes_are_rendered_once_into_the_cache(ops):
    notes, steps = music.pattern("C4 E4 G4 C5")
    path = ops.render_notes(notes, steps=steps)
    assert path.parent == ops.paths.synth and path.suffix == ".wav"
    made = path.stat().st_mtime_ns
    time.sleep(0.01)
    assert ops.render_notes(notes, steps=steps) == path  # kept, its time set to now
    assert path.stat().st_mtime_ns >= made
    other = ops.render_notes(notes, steps=steps, instrument=music.Instrument(waveform="square"))
    assert other != path
    with pytest.raises(Invalid, match="no notes to play"):
        ops.render_notes([])
    with pytest.raises(Invalid, match="longer than"):
        ops.render_notes(
            [{"pitch": 60, "start": 0, "length": 30 * 60 * 2}], tempo=60, steps_per_beat=1
        )
    # A MIDI file, at its own tempo or the one given.
    ops.save_midi(notes, "tune.mid", tempo=60, steps=steps)
    slow, fast = ops.render_midi("tune.mid"), ops.render_midi("tune.mid", 240)
    with wave.open(str(slow)) as a, wave.open(str(fast)) as b:
        # A beat: a second at 60, a quarter of one at 240.
        assert a.getnframes() >= RATE > b.getnframes() >= RATE // 4


def test_render_notes_is_media(ops, tmp_path):
    nodes = [
        node("pat", "media.notes_from_pattern", values={"pattern": "C4 - E4 -"}),
        node("play", "media.render_notes", values={"waveform": "sawtooth", "release": 0}),
    ]
    links = [
        link("pat", "notes", "play", "notes"),
        link("play", "media", "out", "media"),
        link("play", "seconds", "out", "seconds"),
    ]
    out, _ = run_root(
        nodes, links, [sock("media", "media"), sock("seconds", "float")], tmp_path, ops=ops
    )
    assert out["media"]["source"].endswith(".wav") and out["media"]["steps"] == []
    # Four steps at 120 and 4 a beat: half a second, and the filter's ringing after.
    assert 0.5 <= out["seconds"] < 0.6
