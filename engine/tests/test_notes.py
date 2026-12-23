"""Notes and MIDI (docs/nodes/notes.md): the Notes value, notes written as a pattern, MIDI files
written and read back by `mido`, the nodes, the endpoint, and a MIDI file as a strip in a
sequence, heard by the synth (the synth itself in `test_synth.py`)."""

import asyncio
import io
import os
import shutil
import struct

import mido
import pytest
from fastapi.testclient import TestClient
from helpers import link, node, sock
from test_files import run_root
from test_media import media_ops  # noqa: F401  (the ops fixture)

from jig import music, types
from jig.app import create_app
from jig.operations.errors import Invalid
from jig.paths import Paths


def test_a_note_is_made_whole_from_a_name_or_a_number():
    got = music.normalize('[{"pitch": "C4", "start": 4}, {"pitch": 36}, {"pitch": "Bb2"}]')
    assert [n["pitch"] for n in got] == [36, 46, 60]
    assert got[0] == {"pitch": 36, "start": 0.0, "length": 1.0, "velocity": 100, "channel": 1}
    assert music.normalize({"pitch": "F#3"})[0]["pitch"] == 54
    assert music.name_of(60) == "C4" and music.name_of(61) == "C#4"
    assert music.pitch_of("c-1") == 0 and music.pitch_of("G9") == 127
    for wrong, said in (
        ({"pitch": 128}, "from 0 to 127"),
        ({"pitch": "H2"}, "isn't a note's name"),
        ({"pitch": 60, "length": 0}, "more than 0 steps"),
        ({"pitch": 60, "velocity": 0}, "from 1 to 127"),
        ({"pitch": 60, "channel": 17}, "from 1 to 16"),
        ({"pitch": 60, "beat": 1}, "has no beat"),
        ({"start": 1}, "needs its pitch"),
    ):
        with pytest.raises(music.Invalid, match=said):
            music.normalize([wrong])
    # JSON links into Notes, made whole as it goes.
    assert types.convert('{"pitch": "A4"}', "json", "notes")[0]["pitch"] == 69
    assert types.coerce([{"pitch": "A4"}], "notes")[0]["velocity"] == 100


def test_a_pattern_is_a_line_a_voice_and_a_token_a_step():
    notes, steps = music.pattern(
        "kick: x...x...\nsnare: ....X...\n# the tune\nC4 - E4 . G4+B4@90 - | . .", pitch=60
    )
    assert steps == 8.0
    drums = [
        (n["pitch"], n["start"], n["velocity"], n["channel"]) for n in notes if n["channel"] == 10
    ]
    assert (36, 0.0, 100, 10) in drums and (36, 4.0, 100, 10) in drums
    assert (38, 4.0, 127, 10) in drums
    tune = [
        (n["pitch"], n["start"], n["length"], n["velocity"]) for n in notes if n["channel"] == 1
    ]
    assert tune == [
        (60, 0.0, 2.0, 100),
        (64, 2.0, 1.0, 100),
        (67, 4.0, 2.0, 100),
        (71, 4.0, 2.0, 90),
    ]

    # x plays the line's pitch, or the node's; Step Length, Start and Repeat.
    notes, steps = music.pattern("x-.x\n40: x", pitch=50, step=2, start=1, repeat=2)
    assert steps == 17.0
    got = [(n["pitch"], n["start"], n["length"]) for n in notes]
    assert got == [(40, 1.0, 2.0), (50, 1.0, 4.0), (50, 7.0, 2.0)] + [
        (40, 9.0, 2.0),
        (50, 9.0, 4.0),
        (50, 15.0, 2.0),
    ]
    with pytest.raises(music.Invalid, match="Line 2: Q4 isn't a note"):
        music.pattern("C4\nQ4")
    with pytest.raises(music.Invalid, match="from 1 to 127"):
        music.pattern("C4@200")
    assert music.pattern("") == ([], 0.0)


def test_notes_are_saved_as_a_midi_file_and_read_back(ops):
    notes, steps = music.pattern("kick: x...x...\nC4 - E4 . G4 . . .", step=1)
    path = ops.save_midi(notes, "song", tempo=100, steps_per_beat=4, steps=steps)
    assert path.name == "song.mid" and path.exists()
    mid = mido.MidiFile(path)
    assert mid.type == 1 and len(mid.tracks) == 3  # the tempo's, channel 1's and channel 10's
    back = ops.load_midi("song.mid")
    assert back["notes"] == notes
    assert (back["tempo"], back["steps"], back["beats"]) == (100.0, 8.0, 2.0)
    # At 2 steps a beat the same notes are half as many steps.
    assert ops.load_midi("song.mid", 2)["notes"][1]["length"] == 1.0
    assert ops.save_midi(notes, "song", if_exists="number").name == "song.001.mid"
    with pytest.raises(Invalid, match="exists"):
        ops.save_midi(notes, "song.mid", if_exists="error")
    with pytest.raises(Invalid, match="velocity"):
        ops.save_midi([{"pitch": 60, "velocity": 300}], "bad")
    with pytest.raises(Invalid, match="isn't a MIDI file"):
        ops.load_midi("clip.mp4")
    (ops.paths.files / "junk.mid").write_bytes(b"not midi")
    with pytest.raises(Invalid, match="isn't a MIDI file JIG reads"):
        ops.load_midi("junk.mid")
    # QA-128: a header whose count of tracks is 0, or a track's length past the end, says so.
    header = b"MThd" + struct.pack(">LHHH", 6, 0, 0, 480)
    (ops.paths.files / "empty.mid").write_bytes(header)
    with pytest.raises(Invalid, match="it has no tracks"):
        ops.load_midi("empty.mid")
    long = b"MThd" + struct.pack(">LHHH", 6, 0, 1, 480) + b"MTrk" + struct.pack(">L", 0xFFFFFFFF)
    (ops.paths.files / "long.mid").write_bytes(long + bytes([0, 0x90, 60, 100]))
    with pytest.raises(Invalid, match="ends too soon"):
        ops.load_midi("long.mid")


def test_a_file_from_elsewhere_is_read_as_its_notes(ops):
    # Running status's Note On at 0 ending a note, a note never ended, and no tempo.
    mid = mido.MidiFile(type=0, ticks_per_beat=96)
    track = mido.MidiTrack(
        [
            mido.Message("note_on", note=60, velocity=80, channel=9, time=0),
            mido.Message("note_on", note=60, velocity=0, channel=9, time=48),
            mido.Message("note_on", note=62, velocity=70, time=48),
            mido.MetaMessage("end_of_track", time=96),
        ]
    )
    mid.tracks.append(track)
    out = io.BytesIO()
    mid.save(file=out)
    (ops.paths.files / "drum.midi").write_bytes(out.getvalue())
    got = ops.load_midi("drum.midi")
    assert got["tempo"] == 120.0 and got["beats"] == 2.0
    assert [(n["pitch"], n["start"], n["length"], n["channel"]) for n in got["notes"]] == [
        (60, 0.0, 2.0, 10),
        (62, 4.0, 4.0, 1),
    ]


def test_a_files_notes_are_kept_whole_and_as_many_as_notes_take(monkeypatch):
    # A tick at a fine resolution is still a note, not one rounded to no length.
    mid = mido.MidiFile(type=0, ticks_per_beat=30000)
    on = [mido.Message("note_on", note=60 + i, velocity=80, time=0) for i in range(3)]
    off = [mido.Message("note_off", note=60 + i, time=1 if i == 0 else 0) for i in range(3)]
    mid.tracks.append(mido.MidiTrack(on + off))
    out = io.BytesIO()
    mid.save(file=out)
    got = music.midi.read(out.getvalue(), "fine.mid", 1)
    assert [n["length"] for n in got["notes"]] == [0.0001] * 3
    assert music.normalize(got["notes"]) == got["notes"]
    # One with more notes than Notes take is refused as it's read.
    monkeypatch.setattr(music.midi, "MOST", 2)
    with pytest.raises(music.Invalid, match="fine.mid has more than 2 notes"):
        music.midi.read(out.getvalue(), "fine.mid", 1)


def test_the_nodes_write_a_pattern_and_read_it_back(ops, tmp_path):
    nodes = [
        node("pat", "media.notes_from_pattern", values={"pattern": "C4 E4 G4 .", "repeat": 2}),
        node("save", "media.save_midi", values={"file": "tune", "tempo": 90}),
        node("load", "media.load_midi"),
    ]
    links = [
        link("pat", "notes", "save", "notes"),
        link("pat", "steps", "save", "length"),
        link("save", "path", "load", "path"),
        link("load", "notes", "out", "notes"),
        link("load", "tempo", "out", "tempo"),
        link("load", "steps", "out", "steps"),
    ]
    outputs = [sock("notes", "notes"), sock("tempo", "float"), sock("steps", "float")]
    out, _ = run_root(nodes, links, outputs, tmp_path, ops=ops)
    assert [n["pitch"] for n in out["notes"]] == [60, 64, 67] * 2
    assert (out["tempo"], out["steps"]) == (90.0, 8.0)


def test_the_endpoint_gives_a_files_notes(tmp_path):
    paths = Paths.under(tmp_path)
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home")}
    app = create_app(static_dir=tmp_path / "none", paths=paths, environ=env, log_stderr=False)
    with TestClient(app) as c:
        paths.files.mkdir(parents=True, exist_ok=True)
        (paths.files / "a.mid").write_bytes(music.write(music.normalize([{"pitch": 60}]), 140))
        r = c.get("/api/media/notes", params={"path": "a.mid", "steps_per_beat": 1})
        assert r.status_code == 200
        assert (r.json()["tempo"], r.json()["notes"][0]["length"]) == (140.0, 0.25)
        assert c.get("/api/media/notes", params={"path": "gone.mid"}).status_code in (400, 404)
        # The synth's WAV of it, as a strip plays it, the same file asked again.
        played = c.get("/api/media/synth", params={"path": "a.mid", "tempo": 60}).json()["path"]
        assert played.endswith(".wav") and played.startswith(str(paths.synth))
        assert c.get("/api/media/synth", params={"path": "a.mid", "tempo": 60}).json() == {
            "path": played
        }


@pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg isn't installed"
)
def test_a_midi_file_is_a_sound_strip_at_the_sequences_tempo(ops):
    made = ops.new_sequence("", "song")["path"]
    # Eight beats at the sequence's 120 a minute are four seconds, 96 frames at 24.
    notes, steps = music.pattern("C4 . . . " * 8)
    ops.save_midi(notes, "tune.mid", steps=steps)
    info = asyncio.run(ops.add_strip(made, "file", "tune.mid", frame=0))
    (strip,) = info["strips"]
    assert (strip["kind"], strip["track"], strip["length"]) == ("sound", "A1", 96)
    assert strip["media_length"] == 96
    # It's heard as the synth plays it at the sequence's Tempo: a WAV in the cache.
    (heard,) = ops.load_sequence(made)["sequence"]["strips"]
    assert heard["source"].startswith(str(ops.paths.synth)) and heard["source"].endswith(".wav")
    asyncio.run(ops.add_strip(made, "file", "clip.mp4", frame=0, channel=2))
    strips = ops.load_sequence(made)["sequence"]["strips"]
    assert {os.path.splitext(s["source"])[1] for s in strips} == {".mp4", ".wav"}
    ops.save_midi([], "empty.mid")
    with pytest.raises(Invalid, match="has no notes"):
        asyncio.run(ops.add_strip(made, "file", "empty.mid"))
