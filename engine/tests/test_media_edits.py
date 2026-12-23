"""The Media nodes that edit (docs/nodes/media/README.md): timing, sound, joins, filters and frames,
with real FFmpeg on clips made for the test: a couple of seconds of FFmpeg's test pattern and a
tone."""

import asyncio
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from helpers import link, node, sock
from test_files import run_root
from test_media import fresh_encoders, info, make, media_ops, save  # noqa: F401  (fixtures)
from test_media_encoding import graph, plan

from jig import media
from jig.executor import NodeError
from jig.media import recipes

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg isn't installed"
)


def saved_as(ops, recipe, file, **kw):
    """Save Media's operation on a recipe written out, as a model or a chain of nodes gives
    it."""
    path, _ = asyncio.run(ops.save_media(recipe, "", file, **kw))
    return path


def loudness(path) -> float:
    """A file's loudest sample, in dB."""
    run = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(run.stderr.split("max_volume:")[1].split("dB")[0])


def test_speed_changes_timing_and_a_trim_after_it_counts_in_the_new_time(ops, tmp_path):
    fast = {"source": "clip.mp4", "steps": [{"op": "speed", "factor": 2}]}
    got = info(ops, tmp_path, saved_as(ops, fast, "fast.mp4").name)
    assert got["duration"] == pytest.approx(1.0, abs=0.1) and got["audio_codec"] == "aac"
    # Half a second at twice the speed is a second of the clip; before Speed, a trim is a seek.
    steps = [{"op": "trim", "start": 0.5}, {"op": "speed", "factor": 2}]
    steps.append({"op": "trim", "start": 0.25, "end": 0.5})
    p = plan(tmp_path, steps=steps)
    # Speed only scales time, so the trim after it is a seek too: 1 s to 1.5 s of the source.
    argv = p.argv
    assert argv[argv.index("-ss") + 1] == "1.000000" and argv[argv.index("-t") + 1] == "0.500000"
    assert graph(p) == "[0:V:0]setpts=PTS/2,fps=25[v1];[0:a:0]atempo=2[a2]"
    assert p.duration == pytest.approx(0.25)
    # After a step that changes timing otherwise, a trim is a filter.
    p = plan(tmp_path, steps=[{"op": "fade", "in": 1}, *steps[1:]])
    assert "[0:a:0]afade=t=in:st=0:d=1.000000,atempo=2,atrim=start=0.250000:end=0.500000," in (
        graph(p)
    )
    assert "[0:V:0]setpts=PTS/2,fps=25,trim=start=0.250000:end=0.500000,setpts" in graph(p)
    # Slower than half is atempo chained.
    p = plan(tmp_path, steps=[{"op": "speed", "factor": 0.2}])
    assert "atempo=0.5,atempo=0.5,atempo=0.8" in graph(p) and p.duration == 50
    with pytest.raises(media.Invalid, match="Factor is more than 0"):
        recipes._step({"op": "speed", "factor": 0})


def test_audio_changes_the_sound_only(ops, tmp_path):
    loud = loudness(ops.paths.files / "clip.mp4")
    half = saved_as(
        ops, {"source": "clip.mp4", "steps": [{"op": "volume", "volume": 0.5}]}, "h.mp4"
    )
    assert loudness(half) == pytest.approx(loud - 6, abs=1)
    muted = saved_as(ops, {"source": "clip.mp4", "steps": [{"op": "mute"}]}, "m.mp4")
    assert loudness(muted) < -80 and info(ops, tmp_path, "m.mp4")["audio_codec"] == "aac"
    steps = [{"op": "normalize", "loudness": -23}, {"op": "fade", "in": 0.5, "out": 0.5}]
    normal = saved_as(ops, {"source": "clip.mp4", "steps": steps}, "n.wav")
    got = info(ops, tmp_path, normal.name)
    assert got["sample_rate"] == 44100 and got["duration"] == pytest.approx(2.0, abs=0.1)
    p = plan(tmp_path, steps=steps)
    assert "loudnorm=I=-23:TP=-1.5:LRA=11,aresample=44100" in graph(p)
    assert "afade=t=in:st=0:d=0.500000,afade=t=out:st=9.500000:d=0.500000" in graph(p)
    # Video passes through untouched, so it can still be copied.
    p = plan(tmp_path, steps=[{"op": "volume", "volume": 2}], video_codec="copy")
    assert p.video == "copy" and "-c:v" in p.argv and graph(p) == "[0:a:0]volume=2[a1]"


def test_concatenate_fits_each_part_to_the_first(ops, tmp_path):
    files = ops.paths.files
    make(files / "wide.mp4", "-an", "-r", "30", seconds=1, size="320x240")
    make(files / "tone.mp3", "-vn", seconds=1)
    parts = [{"source": p, "steps": []} for p in ("clip.mp4", "wide.mp4", "tone.mp3")]
    joined = saved_as(ops, media.concatenate(parts), "joined.mp4")
    got = info(ops, tmp_path, joined.name)
    assert got["duration"] == pytest.approx(4.0, abs=0.15)
    assert (got["width"], got["height"], got["frame_rate"]) == (160, 120, 25.0)
    assert got["audio_codec"] == "aac"
    infos = {
        str(files / "clip.mp4"): info(ops, tmp_path, "clip.mp4") | {"pixel_format": "yuv420p"},
        str(files / "wide.mp4"): info(ops, tmp_path, "wide.mp4") | {"pixel_format": "yuv420p"},
        str(files / "tone.mp3"): info(ops, tmp_path, "tone.mp3") | {"pixel_format": ""},
    }
    recipe = media.recipe(media.concatenate(parts), files)
    p = asyncio.run(
        media.plan(
            recipe, infos, tmp_path / "x.mp4", tmp_path / "x.mp4", {"PATH": os.environ["PATH"]}
        )
    )
    text = graph(p)
    # The wider part fitted with black bars at the first's rate; black and silence for the parts
    # without.
    assert "[1:V:0]scale=160:120:force_original_aspect_ratio=decrease," in text
    assert "fps=25" in text and "color=black:size=160x120:rate=25:duration=1.0" in text
    assert "anullsrc=channel_layout=stereo:sample_rate=44100,atrim=duration=1.0" in text
    assert "concat=n=3:v=1:a=1" in text and p.duration == pytest.approx(4.0, abs=0.1)
    # A Concatenate of Concatenates is one join.
    nested = media.concatenate([media.concatenate(parts[:2]), parts[2]])
    assert len(nested["concat"]) == 3
    with pytest.raises(media.Invalid, match="Concatenate needs Media linked"):
        media.concatenate([])


def test_mix_and_replace_audio_take_another_medias_sound(ops, tmp_path):
    files = ops.paths.files
    make(files / "silent.mp4", "-an", seconds=3)
    make(files / "song.mp3", "-vn", seconds=1)
    song = {"source": "song.mp3", "steps": []}
    replaced = {
        "source": "silent.mp4",
        "steps": [{"op": "replace_audio", "media": song, "start": 0.5}],
    }
    got = info(ops, tmp_path, saved_as(ops, replaced, "dubbed.mp4").name)
    assert got["audio_codec"] == "aac" and got["duration"] == pytest.approx(3.0, abs=0.1)
    mixed = {
        "source": "clip.mp4",
        "steps": [{"op": "mix_audio", "media": song, "start": 1, "volume": 0.5}],
    }
    got = info(ops, tmp_path, saved_as(ops, mixed, "mixed.mp4").name)
    assert got["duration"] == pytest.approx(2.0, abs=0.1)
    # Sound from videos joined: only their sound is made.
    twice = media.concatenate(
        [{"source": "silent.mp4", "steps": []}, {"source": "clip.mp4", "steps": []}]
    )
    over = {"source": "clip.mp4", "steps": [{"op": "replace_audio", "media": twice}]}
    got = info(ops, tmp_path, saved_as(ops, over, "over.mp4").name)
    assert got["duration"] == pytest.approx(2.0, abs=0.1) and got["audio_codec"] == "aac"
    # Joined videos with no sound give none.
    dumb = media.concatenate([{"source": "silent.mp4", "steps": []}] * 2)
    over = {"source": "clip.mp4", "steps": [{"op": "replace_audio", "media": dumb}]}
    assert info(ops, tmp_path, saved_as(ops, over, "dumb.mp4").name)["audio_codec"] == ""
    itself = {"source": str(tmp_path / "in.mp4"), "steps": []}
    p = plan(tmp_path, steps=[{"op": "mix_audio", "media": itself, "volume": 0.5}])
    assert "amix=inputs=2:duration=first:dropout_transition=0:normalize=0" in graph(p)
    assert "volume=0.5" in graph(p)


def test_filter_adds_ffmpegs_own(ops, tmp_path):
    grey = {"source": "clip.mp4", "steps": [{"op": "filter", "video": "hue=s=0", "audio": ""}]}
    saved_as(ops, grey, "grey.mp4")
    p = plan(tmp_path, steps=[{"op": "filter", "video": "hue=s=0", "audio": "highpass=f=200"}])
    assert "[0:V:0]hue=s=0[v1]" in graph(p) and "[0:a:0]highpass=f=200[a2]" in graph(p)
    with pytest.raises(media.Invalid, match="one chain of filters"):
        recipes._step({"op": "filter", "video": "null;[0:v]null"})
    with pytest.raises(NodeError, match="Option not found|Error|error"):
        bad = {"source": "clip.mp4", "steps": [{"op": "filter", "video": "hue=nope=1"}]}
        save(ops, tmp_path, source=None, media=bad, file="x.mp4")


def pictures(folder: Path, count: int, size: str = "64x48") -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(1, count + 1):
        subprocess.run(
            [
                *("ffmpeg", "-v", "error", "-y", "-f", "lavfi"),
                *("-i", f"testsrc=size={size}:rate=1", "-frames:v", "1"),
                str(folder / f"shot{i}.png"),
            ],
            check=True,
        )


def test_images_to_video_is_a_frame_a_picture(ops, tmp_path):
    files = ops.paths.files
    pictures(files / "shots", 11)
    pictures(files / "odd", 1, size="30x60")
    (files / "shots" / "notes.txt").write_text("not a picture")
    out, _ = run_root(
        [
            node("seq", "media.images_to_video", values={"folder": "shots", "frame_rate": 5}),
            node("save", "media.save", values={"file": "seq.mp4", "container": "file"}),
        ],
        [link("seq", "media", "save", "media"), link("save", "path", "out", "path")],
        [sock("path", "string")],
        tmp_path,
        ops=ops,
    )
    got = info(ops, tmp_path, "seq.mp4")
    assert got["frames"] == 11 and got["frame_rate"] == 5.0
    assert (got["width"], got["height"]) == (64, 48)
    # By name, numbers as numbers; a picture of another size fitted.
    found = media.folder_pictures(files / "shots")
    assert [Path(p).name for p in found[:3]] == ["shot1.png", "shot2.png", "shot3.png"]
    assert Path(found[-1]).name == "shot11.png"
    seq = media.recipe({"images": [*found[:2], "odd/shot1.png"], "frame_rate": 2}, files)
    got = info(ops, tmp_path, saved_as(ops, seq, "mixed.webm").name)
    assert (got["width"], got["height"]) == (64, 48)
    assert got["duration"] == pytest.approx(1.5, abs=0.1)
    with pytest.raises(media.Invalid, match="notes.txt isn't a picture"):
        media.recipe({"images": ["shots/notes.txt"]}, files)
    with pytest.raises(media.Invalid, match="needs pictures"):
        media.recipe({"images": []}, files)
    with pytest.raises(media.Invalid, match="has no pictures"):
        media.folder_pictures(files)


def frames(ops, tmp_path, **values):
    out, _ = run_root(
        [
            node("load", "media.load", values={"path": "clip.mp4"}),
            node("x", "media.extract_frames", values=values),
        ],
        [
            link("load", "media", "x", "media"),
            *(link("x", o, "out", o) for o in ("paths", "folder", "count")),
        ],
        [sock("paths", "json"), sock("folder", "string"), sock("count", "int")],
        tmp_path,
        ops=ops,
    )
    return out


def test_extract_frames_names_them_as_blender_does(ops, tmp_path):
    files = ops.paths.files
    out = frames(ops, tmp_path, folder="stills", rate=5)
    assert out["count"] == 10 and out["folder"] == str(files / "stills")
    assert [Path(p).name for p in out["paths"][:2]] == ["frame_0001.png", "frame_0002.png"]
    out = frames(ops, tmp_path, folder="every", mode="every", every=10, file="f_##.png")
    assert [Path(p).name for p in out["paths"]] == [f"f_0{i}.png" for i in range(1, 6)]
    out = frames(ops, tmp_path, mode="one", time=1.5, file="thumb.png", format="jpg", quality=50)
    assert [Path(p).name for p in out["paths"]] == ["thumb.jpg"]
    assert info(ops, tmp_path, "thumb.jpg")["video_codec"] == "mjpeg"
    with pytest.raises(NodeError, match="thumb.jpg exists and Overwrite is off"):
        frames(ops, tmp_path, mode="one", file="thumb", format="jpg", overwrite=False)
    with pytest.raises(NodeError, match=r"Time \(9 s\) is after the end of clip.mp4"):
        frames(ops, tmp_path, mode="one", time=9)
    assert not [p for p in files.rglob("*") if ".jig-tmp" in p.name]
    # Blender's #s, and four digits for a name without them.
    assert media.frame_name("shot_###.jpg", "png", True) == "shot_%03d.png"
    assert media.frame_name("100%", "jpg", True) == "100%%%04d.jpg"
    assert media.frame_name("cover", "webp", False) == "cover.webp"


def test_nodes_build_recipes_and_deep_ones_need_no_recursion(ops, tmp_path):
    files = ops.paths.files
    make(files / "song.mp3", "-vn", seconds=1)
    links = [
        link("a", "media", "join", "media") | {"order": 0},
        link("b", "media", "join", "media") | {"order": 1},
        link("join", "media", "speed", "media"),
        link("speed", "media", "mix", "media"),
        link("song", "media", "mix", "audio"),
        link("mix", "media", "sound", "media"),
        link("sound", "media", "save", "media"),
        link("save", "path", "out", "path"),
    ]
    run_root(
        [
            node("a", "media.load", values={"path": "clip.mp4"}),
            node("b", "media.load", values={"path": "clip.mp4"}),
            node("join", "media.concatenate"),
            node("speed", "media.speed", values={"factor": 2}),
            node("song", "media.load", values={"path": "song.mp3"}),
            node("mix", "media.mix_audio", values={"volume": 0.5}),
            node("sound", "media.audio", values={"operation": "fade", "fade_out": 0.5}),
            node("save", "media.save", values={"file": "all.mp4", "container": "file"}),
        ],
        links,
        [sock("path", "string")],
        tmp_path,
        ops=ops,
    )
    assert info(ops, tmp_path, "all.mp4")["duration"] == pytest.approx(2.0, abs=0.1)
    # Thousands deep, from a model or a long chain, checked and planned with stacks.
    deep: dict = {"source": "clip.mp4", "steps": []}
    for _ in range(3000):
        deep = {"concat": [deep], "steps": [{"op": "volume", "volume": 1}]}
    checked = media.recipe(json.dumps(deep), files)
    assert media.leaves(checked) == [str(files / "clip.mp4")]
    clip = info(ops, tmp_path, "clip.mp4") | {"pixel_format": "yuv420p"}
    p = asyncio.run(
        media.plan(
            checked,
            {str(files / "clip.mp4"): clip},
            tmp_path / "x.mp4",
            tmp_path / "x.mp4",
            {"PATH": os.environ["PATH"]},
        )
    )
    assert "-filter_complex" in p.argv and p.argv.count("-i") == 1


def test_tone_noise_and_silence_are_media_made_by_ffmpeg(ops, tmp_path):
    tone = media.generated({"kind": "tone", "frequency": 1000, "duration": 2})
    got = info(ops, tmp_path, saved_as(ops, tone, "tone.wav").name)
    assert got["duration"] == pytest.approx(2.0, abs=0.01)
    assert (got["sample_rate"], got["channels"]) == (48000, 2)
    # Amplitude 0.5 is 6 dB under full scale, whatever the waveform.
    assert loudness(ops.paths.files / "tone.wav") == pytest.approx(-6, abs=0.5)
    for wave in ("square", "sawtooth", "triangle"):
        made = media.generated({"kind": "tone", "waveform": wave, "duration": 0.5})
        assert loudness(saved_as(ops, made, f"{wave}.wav")) == pytest.approx(-6, abs=0.5)
    noise = {"kind": "noise", "colour": "pink", "amplitude": 0.2, "seed": 7, "duration": 1}
    first = saved_as(ops, media.generated(noise), "a.wav").read_bytes()
    assert first == saved_as(ops, media.generated(noise), "b.wav").read_bytes()
    assert first != saved_as(ops, media.generated({**noise, "seed": 8}), "c.wav").read_bytes()
    quiet = saved_as(ops, media.generated({"kind": "silence", "duration": 1}), "quiet.wav")
    assert loudness(quiet) < -80
    # Media like any other: a second of silence between two clips, which is black there.
    gap = media.concatenate(
        [
            {"source": "clip.mp4", "steps": []},
            media.generated({"kind": "silence", "duration": 1}),
            {"source": "clip.mp4", "steps": []},
        ]
    )
    got = info(ops, tmp_path, saved_as(ops, gap, "gap.mp4").name)
    assert got["duration"] == pytest.approx(5.0, abs=0.15) and got["width"] == 160
    p = plan(tmp_path, steps=[{"op": "mix_audio", "media": tone}])
    assert "aevalsrc=exprs=0.5*sin(2*PI*1000*t):channel_layout=stereo" in graph(p)
    assert media.title(tone) == "a 1000 Hz sine tone"
    # Checked, as a model may write them.
    for wrong, said in (
        ({"kind": "hum"}, "kind is tone, noise or silence"),
        ({"kind": "tone", "waveform": "saw"}, "Waveform is sine, square"),
        ({"kind": "tone", "frequency": 0}, "Frequency is from 1 to 20000 Hz"),
        ({"kind": "silence", "duration": 0}, "Duration is seconds, more than 0"),
        ({"kind": "noise", "amplitude": 2}, "Amplitude is from 0"),
        ({"kind": "noise", "colour": "blue"}, "Colour is white, pink or brown"),
        ({"kind": "silence", "frequency": 440}, "doesn't take: it takes duration"),
    ):
        with pytest.raises(media.Invalid, match=said):
            media.recipe({"generate": wrong, "steps": []}, ops.paths.files)


def test_the_generators_nodes_give_media(ops, tmp_path):
    links = [
        link("tone", "media", "mix", "audio"),
        link("clip", "media", "mix", "media"),
        link("mix", "media", "save", "media"),
        link("save", "path", "out", "path"),
    ]
    run_root(
        [
            node("tone", "media.tone", values={"waveform": "triangle", "duration": 1}),
            node("clip", "media.load", values={"path": "clip.mp4"}),
            node("mix", "media.mix_audio"),
            node("save", "media.save", values={"file": "beep.mp4", "container": "file"}),
        ],
        links,
        [sock("path", "string")],
        tmp_path,
        ops=ops,
    )
    assert info(ops, tmp_path, "beep.mp4")["duration"] == pytest.approx(2.0, abs=0.1)
    for kind, values in (("media.noise", {"colour": "brown"}), ("media.silence", {})):
        run_root(
            [
                node("made", kind, values={**values, "duration": 0.5}),
                node("save", "media.save", values={"file": f"{kind}.wav", "container": "file"}),
            ],
            [link("made", "media", "save", "media"), link("save", "path", "out", "path")],
            [sock("path", "string")],
            tmp_path,
            ops=ops,
        )
        assert info(ops, tmp_path, f"{kind}.wav")["duration"] == pytest.approx(0.5, abs=0.01)
