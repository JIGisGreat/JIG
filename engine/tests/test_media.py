"""The Media nodes (docs/nodes/media/README.md) reading and saving clips, with real FFmpeg on clips
made for the test: a couple of seconds of FFmpeg's test pattern and a tone."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from helpers import link, node, sock
from test_files import SETTINGS, run_root

from jig import media
from jig.environment import Environment
from jig.executor import NodeError
from jig.log import EngineLog
from jig.media import encoders, reading
from jig.operations import Operations
from jig.paths import Paths

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg isn't installed"
)


INFO = {
    "duration": "float",
    "width": "int",
    "height": "int",
    "frame_rate": "float",
    "frames": "int",
    "video_codec": "string",
    "audio_codec": "string",
    "sample_rate": "int",
    "channels": "int",
    "bit_rate": "int",
    "streams": "json",
    "tags": "json",
}


SAVED = {
    "media": "media",
    "path": "string",
    "folder": "string",
    "file_name": "string",
    "encoder": "string",
}


def make(path: Path, *args: str, seconds: float = 2, size: str = "160x120") -> Path:
    """A clip of FFmpeg's test pattern with a tone, as `path`'s kind of file."""
    subprocess.run(
        [
            *("ffmpeg", "-v", "error", "-y"),
            *("-f", "lavfi", "-i", f"testsrc=size={size}:rate=25:duration={seconds}"),
            *("-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}"),
            *("-shortest", *args, str(path)),
        ],
        check=True,
    )
    return path


@pytest.fixture(autouse=True)
def fresh_encoders():
    # What FFmpeg has and which GPU encoders work are found once per program; each test asks.
    encoders._encoders.clear()
    encoders._working.clear()
    yield
    encoders._encoders.clear()
    encoders._working.clear()


@pytest.fixture(name="ops")
def media_ops(tmp_path):
    paths = Paths.under(tmp_path)
    paths.prepare()
    paths.files.mkdir(parents=True, exist_ok=True)
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home")}
    ops = Operations(paths, Environment(paths.settings, env), EngineLog(), lambda: SETTINGS)
    make(paths.files / "clip.mp4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac")
    return ops


def info(ops, tmp_path, path):
    out, _ = run_root(
        [node("i", "media.info", values={"path": path})],
        [link("i", o, "out", o) for o in INFO],
        [sock(o, t) for o, t in INFO.items()],
        tmp_path,
        ops=ops,
    )
    return out


def save(ops, tmp_path, steps=(), source: str | None = "clip.mp4", **values):
    """Load Media (or a path given straight to Save Media, with `source=None` and `media`),
    then each step's node in turn, then Save Media, File's extension deciding unless the
    test picks a Container."""
    values.setdefault("container", "file")
    nodes = []
    links = []
    last = None
    if source is not None:
        nodes.append(node("load", "media.load", values={"path": source}))
        last = "load"
    for i, (type, step) in enumerate(steps):
        nodes.append(node(f"s{i}", type, values=step))
        if last:
            links.append(link(last, "media", f"s{i}", "media"))
        last = f"s{i}"
    nodes.append(node("save", "media.save", values=values))
    if last:
        links.append(link(last, "media", "save", "media"))
    out, events = run_root(
        nodes,
        [*links, *(link("save", o, "out", o) for o in SAVED)],
        [sock(o, t) for o, t in SAVED.items()],
        tmp_path,
        ops=ops,
    )
    return out, events


def test_media_info_reads_a_clip(ops, tmp_path):
    got = info(ops, tmp_path, "clip.mp4")
    assert got["duration"] == pytest.approx(2.0, abs=0.1)
    assert (got["width"], got["height"], got["frame_rate"]) == (160, 120, 25.0)
    assert got["frames"] == 50
    assert (got["video_codec"], got["audio_codec"]) == ("h264", "aac")
    assert got["sample_rate"] == 44100 and got["channels"] == 1 and got["bit_rate"] > 0
    assert [s["type"] for s in got["streams"]] == ["video", "audio"]
    assert got["streams"][0]["width"] == 160 and got["streams"][1]["channels"] == 1
    # A picture is media too; a song has no size.
    make(ops.paths.files / "tone.mp3", "-vn")
    song = info(ops, tmp_path, "tone.mp3")
    assert (song["video_codec"], song["width"], song["audio_codec"]) == ("", 0, "mp3")


def test_a_phones_turned_video_is_as_shown(ops, tmp_path):
    turned = ops.paths.files / "turned.mp4"
    subprocess.run(
        [
            *("ffmpeg", "-v", "error", "-display_rotation", "90"),
            *("-i", str(ops.paths.files / "clip.mp4"), "-c", "copy", str(turned)),
        ],
        check=True,
    )
    got = info(ops, tmp_path, "turned.mp4")
    assert (got["width"], got["height"]) == (120, 160)


def test_a_chain_of_steps_is_one_encode(ops, tmp_path):
    out, events = save(
        ops,
        tmp_path,
        [
            ("media.trim", {"start": 0.5, "end": 1.7}),
            ("media.transform", {"operation": "scale", "width": 80}),
            ("media.trim", {"start": 0.2}),
            ("media.transform", {"operation": "rotate", "angle": 90}),
            ("media.transform", {"operation": "flip", "axis": "x"}),
        ],
        folder="out",
        file="short.webm",
        speed="realtime",
    )
    assert out["path"] == str(ops.paths.files / "out" / "short.webm")
    assert out["file_name"] == "short.webm" and out["encoder"] == "libvpx-vp9"
    assert out["media"] == {"source": out["path"], "steps": []}
    got = info(ops, tmp_path, "out/short.webm")
    # 0.7 s to 1.7 s; 80×60, turned on its side.
    assert got["duration"] == pytest.approx(1.0, abs=0.1)
    assert (got["width"], got["height"]) == (60, 80)
    assert (got["video_codec"], got["audio_codec"]) == ("vp9", "opus")
    fractions = [e["fraction"] for e in events if e.get("type") == "node_progress"]
    assert fractions and fractions[-1] == 1.0
    assert "Saved clip.mp4 as" in repr(ops.log.entries)
    assert not [p for p in ops.paths.files.rglob("*") if ".jig-tmp" in p.name]


def test_a_path_is_media_and_sound_alone_is_saved(ops, tmp_path):
    out, _ = save(ops, tmp_path, source=None, media="clip.mp4", file="tone.mp3")
    got = info(ops, tmp_path, "tone.mp3")
    assert (got["video_codec"], got["audio_codec"]) == ("", "mp3") and out["encoder"] == ""
    # Video alone, with a crop and an odd size made even.
    out, _ = save(
        ops,
        tmp_path,
        [("media.transform", {"operation": "crop", "x": 10, "y": 5, "width": 101, "height": 0})],
        file="silent.mp4",
        audio_codec="none",
        hardware="cpu",
    )
    got = info(ops, tmp_path, "silent.mp4")
    assert (got["width"], got["height"], got["audio_codec"]) == (100, 114, "")
    assert out["encoder"] == "libx264"


def test_copy_keeps_streams_and_cant_be_transformed(ops, tmp_path):
    out, _ = save(ops, tmp_path, file="same.mkv", video_codec="copy", audio_codec="copy")
    assert out["encoder"] == "copy"
    got = info(ops, tmp_path, "same.mkv")
    assert (got["video_codec"], got["audio_codec"], got["width"]) == ("h264", "aac", 160)
    with pytest.raises(NodeError, match="Copy keeps the video as it is"):
        save(
            ops,
            tmp_path,
            [("media.transform", {"operation": "flip"})],
            file="x.mp4",
            video_codec="copy",
        )


def test_container_gives_file_its_extension(ops, tmp_path):
    # A media file's extension is replaced, anything else's kept, as Blender's File Format does.
    assert media.named("clip.MOV", "mp4", "") == "clip.mp4"
    assert media.named("clip.v2", "webm", "") == "clip.v2.webm"
    assert media.named("notes/clip", "gif", "") == "notes/clip.gif"
    assert media.named("clip.m4v", "file", "") == "clip.m4v"
    assert media.named("cut.mp4", "source", "/files/a.MKV") == "cut.mkv"
    with pytest.raises(media.Invalid, match="can't write a.avi's kind of file"):
        media.named("cut", "source", "/files/a.avi")
    # The node's own default writes MPEG-4 whatever File ends in.
    out, _ = save(ops, tmp_path, file="holiday.webm", container="mp4")
    assert out["file_name"] == "holiday.mp4"
    assert info(ops, tmp_path, "holiday.mp4")["video_codec"] == "h264"
    out, _ = save(
        ops,
        tmp_path,
        [("media.trim", {"end": 1})],
        file="start",
        container="source",
        video_codec="copy",
        audio_codec="copy",
    )
    assert out["file_name"] == "start.mp4" and out["encoder"] == "copy"


def test_if_exists_numbers_or_stops(ops, tmp_path):
    save(ops, tmp_path, file="a.gif")
    out, _ = save(ops, tmp_path, file="a.gif", if_exists="number")
    assert out["file_name"] == "a.001.gif"
    with pytest.raises(NodeError, match="exists and If Exists is Error"):
        save(ops, tmp_path, file="a.gif", if_exists="error")
    # Saving over its own source reads it whole before it's replaced.
    save(ops, tmp_path, [("media.trim", {"end": 1})], source="a.gif", file="a.gif")
    assert info(ops, tmp_path, "a.gif")["duration"] == pytest.approx(1.0, abs=0.1)


def test_what_ffmpeg_cant_do_is_said(ops, tmp_path, caplog):
    caplog.set_level("INFO", logger="jig.media")
    with pytest.raises(NodeError, match="there's no file"):
        info(ops, tmp_path, "missing.mp4")
    (ops.paths.files / "notes.txt").write_text("not a video")
    with pytest.raises(NodeError, match="notes.txt can't be read as media") as e:
        save(ops, tmp_path, source="notes.txt", file="x.mp4")
    # QA-131: in JIG's words, without FFmpeg's "[… @ 0x…]" or the file's path; its own in Info.
    assert "it isn't media FFmpeg reads, or it's damaged" in str(e.value)
    assert "@ 0x" not in str(e.value) and str(ops.paths.files) not in str(e.value)
    assert any("FFprobe said about notes.txt:" in r.getMessage() for r in caplog.records)
    (ops.paths.files / "cut.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42" + bytes(64))
    with pytest.raises(NodeError, match="cut.mp4 can't be read as media: it"):
        info(ops, tmp_path, "cut.mp4")
    with pytest.raises(NodeError, match="Scale's width and height are at most 16384 pixels"):
        save(
            ops, tmp_path, [("media.transform", {"width": 100000, "height": 100000})], file="x.mp4"
        )
    with pytest.raises(NodeError, match=r"end File in one of \.mp4"):
        save(ops, tmp_path, file="x.doc")
    with pytest.raises(NodeError, match="Trim starts at 5 s, after the end of clip.mp4"):
        save(ops, tmp_path, [("media.trim", {"start": 5})], file="x.mp4")
    with pytest.raises(NodeError, match=r"End \(1 s\) is before Start \(2 s\)"):
        save(ops, tmp_path, [("media.trim", {"start": 2, "end": 1})], file="x.mp4")
    with pytest.raises(NodeError, match="goes past the frame, which is 160×120"):
        save(
            ops,
            tmp_path,
            [("media.transform", {"operation": "crop", "x": 100, "width": 100})],
            file="x.mp4",
        )
    with pytest.raises(NodeError, match="holds only sound"):
        save(ops, tmp_path, file="x.mp3", video_codec="h264")
    with pytest.raises(NodeError, match="Extra Arguments can't have -no-such-option"):
        save(ops, tmp_path, file="x.mp4", extra="-no-such-option 1")
    with pytest.raises(NodeError, match="Unknown|Invalid argument|Error"):
        save(ops, tmp_path, file="x.mp4", extra="-pix_fmt no-such-format")
    with pytest.raises(NodeError, match="Media is a media file's path"):
        save(ops, tmp_path, source=None, media={"steps": []}, file="x.mp4")
    with pytest.raises(NodeError, match="'blur' isn't a step Media has"):
        save(ops, tmp_path, source=None, media={"source": "clip.mp4", "steps": [{"op": "blur"}]})
    assert not [p for p in ops.paths.files.rglob("*") if p.name.startswith(".x.")]
    ops.environment.environ["PATH"] = str(tmp_path / "nowhere")
    with pytest.raises(NodeError, match="FFmpeg isn't installed"):
        info(ops, tmp_path, "clip.mp4")


def test_ffmpeg_and_ffprobe_are_stopped_when_they_take_too_long(ops, tmp_path, monkeypatch):
    with pytest.raises(NodeError, match="FFmpeg took longer than 0.01 s and was stopped"):
        save(ops, tmp_path, file="slow.mp4", timeout=0.01)
    assert not (ops.paths.files / "slow.mp4").exists()
    # FFprobe has a minute; one that hangs (a stalled network folder) is stopped.
    monkeypatch.setattr(reading, "QUICK", 0.5)
    bin = tmp_path / "bin"
    bin.mkdir()
    (bin / "ffprobe").write_text("#!/bin/sh\nsleep 10\n")
    (bin / "ffprobe").chmod(0o755)
    ops.environment.environ["PATH"] = f"{bin}{os.pathsep}{os.environ['PATH']}"
    with pytest.raises(NodeError, match="FFprobe took longer than 0.5 s"):
        info(ops, tmp_path, "clip.mp4")


def test_a_known_ffmpeg_meaning_is_a_message_and_the_log_names_the_file(caplog):
    # H167 review: a meaning filled into {error} was plain text the editor couldn't translate.
    from jig import process
    from jig.media import reading
    from jig.messages import Message

    caplog.set_level("INFO", logger="jig.media")
    for said, expect in (
        ("x.mp4: Invalid data found when processing input", "it isn't media FFmpeg reads"),
        ("Task finished with error code: -22 (Invalid argument)", "refused its settings or one"),
    ):
        result = process.CommandResult(exit_code=1, stdout="", stderr=said)
        got = reading.reason(result, "FFprobe", "/a/b/x.mp4")
        assert isinstance(got, Message) and expect in str(got) and got.said()["id"]
    assert any("FFprobe said about x.mp4:" in r.getMessage() for r in caplog.records)
    unknown = process.CommandResult(exit_code=1, stdout="", stderr="odd thing")
    assert reading.reason(unknown) == "odd thing"
