"""Edit decision lists (docs/nodes/sequences.md#edit-decision-lists): a sequence exported as
OpenTimelineIO or CMX 3600, saying what CMX 3600 left out; and another editor's list read by
Load Sequence, its files found by name or reel and rendered, with real FFmpeg on the media
tests' clip (two seconds at 25 fps)."""

import asyncio
import shutil

import pytest
from helpers import link, node, sock
from test_files import run_root
from test_media import media_ops  # noqa: F401  (the ops fixture)
from test_sequence_media import probe

from jig import sequences
from jig.operations.errors import Invalid

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg isn't installed"
)


def go(coro):
    return asyncio.run(coro)


@pytest.fixture(name="cut")
def cut_sequence(ops):
    """A sequence: the clip's movie and sound from frame 10, a red colour strip after it with a
    cross-dissolve between, and markers on the clip and past everything."""
    path = ops.new_sequence("", "cut")["path"]
    movie = go(ops.add_strip(path, "file", "clip.mp4", frame=10, length=40, offset=5))["added"][0]
    red = go(ops.add_strip(path, "colour", colour="#ff0000", frame=-1, length=25))["added"][0]
    go(ops.add_transition(path, [movie, red], 10))
    go(ops.add_marker(path, "Hit", 20, "green"))
    go(ops.add_marker(path, "Gone", 200, "blue"))
    return path


def test_an_otio_export_holds_everything_its_paths_from_its_folder(ops, cut):
    done = ops.export_sequence(cut, "otio", "out", "")
    assert done["path"].endswith("out/cut.otio") and done["left_out"] == []
    text = (ops.paths.files / "out" / "cut.otio").read_text()
    assert '"target_url": "../clip.mp4"' in text
    again = ops.sequence_info("out/cut.otio")
    original = ops.sequence_info(cut)
    assert again["strips"] == original["strips"] and again["markers"] == original["markers"]
    with pytest.raises(Invalid, match="exists"):
        ops.export_sequence(cut, "otio", "out", "")
    with pytest.raises(Invalid, match="otio or cmx_3600"):
        ops.export_sequence(cut, "aaf")


def test_a_file_url_keeps_another_machines_share_and_writes_it_back(ops):
    """H95: `file://host/share/…` is that machine's share, `//host/share/…`, not a local path;
    `file:///…` and `file://localhost/…` are local, and both are percent-decoded."""
    import opentimelineio as otio

    rt, tr = otio.opentime.RationalTime, otio.opentime.TimeRange
    timeline = otio.schema.Timeline(name="shares", global_start_time=rt(0, 25))
    video = otio.schema.Track(kind=otio.schema.TrackKind.Video)
    urls = ["file://nas/media/a%20b.mp4", "file:///abs/c%20d.mp4", "file://localhost/abs/e.mp4"]
    for url in urls:
        ref = otio.schema.ExternalReference(target_url=url)
        video.append(otio.schema.Clip(media_reference=ref, source_range=tr(rt(0, 25), rt(5, 25))))
    timeline.tracks.append(video)
    otio.adapters.write_to_file(timeline, str(ops.paths.files / "shares.otio"))
    sources = [s["source"] for s in ops.sequence_info("shares.otio")["strips"]]
    assert sources == ["//nas/media/a b.mp4", "/abs/c d.mp4", "/abs/e.mp4"]
    ops.export_sequence("shares.otio", "otio", "out", "")
    text = (ops.paths.files / "out" / "shares.otio").read_text()
    assert '"target_url": "file://nas/media/a%20b.mp4"' in text
    again = [s["source"] for s in ops.sequence_info("out/shares.otio")["strips"]]
    assert again == sources
    ops.export_sequence("shares.otio", "cmx_3600", "out", "")
    seq = sequences.read_list(
        (ops.paths.files / "out" / "shares.edl").read_text(), ".edl", ops.paths.files, 25
    )
    assert seq.strips[0].source == "//nas/media/a b.mp4"


def test_a_cmx_export_lists_v1_and_says_what_it_left_out(ops, cut):
    done = ops.export_sequence(cut, "cmx_3600", "", "for avid")
    assert done["path"].endswith("for avid.edl")
    text = (ops.paths.files / "for avid.edl").read_text()
    lines = text.splitlines()
    assert lines[0] == "TITLE: cut"
    events = [line.split() for line in lines if line[:3].isdigit()]
    # Black before the clip, the clip, then the dissolve into the colour, black too.
    assert [e[1] for e in events] == ["BL", "clip", "clip", "BL"]
    assert events[2][3] == "C" and events[3][3:5] == ["D", "010"]
    assert "* FROM CLIP: clip.mp4" in lines
    assert any(line.startswith("* LOC: ") and "HIT" in line for line in lines)
    left = done["left_out"]
    assert left == [
        "1 sound strip: JIG lists only the picture in CMX 3600",
        "Colour strips are listed as black: CMX 3600 has no colours",
        "1 marker away from V1's strips: CMX 3600 keeps markers on its events",
    ]
    assert done["left_out_said"][0] == {
        "id": "{n} sound strip: JIG lists only the picture in CMX 3600",
        "plural": "{n} sound strips: JIG lists only the picture in CMX 3600",
        "values": {"n": "1"},
    }


def test_long_and_shared_names_make_short_reels_said(ops):
    path = ops.new_sequence("", "reels")["path"]
    (ops.paths.files / "a").mkdir()
    for name in ("a long clip name.mp4", "a/a long clip name.mp4"):
        shutil.copy(ops.paths.files / "clip.mp4", ops.paths.files / name)
        go(ops.add_strip(path, "file", name, frame=-1, sound=False))
    done = ops.export_sequence(path, "cmx_3600")
    with open(done["path"]) as f:
        reels = [line.split()[1] for line in f if line[:3].isdigit()]
    assert reels == ["alongcli", "alongcl2"]
    assert done["left_out"] == [
        "Reels are named in eight letters and digits: a long clip name.mp4 as alongcli and "
        "a long clip name.mp4 as alongcl2"
    ]


def test_a_cmx_list_is_read_back_and_rendered(ops, cut):
    ops.export_sequence(cut, "cmx_3600", "lists", "")
    recipe = ops.load_sequence("lists/cut.edl", 25)
    strips = recipe["sequence"]["strips"]
    # Black is nothing, so the colour strip is gone and the clip ends where its dissolve
    # started, frame 45; its file is found from the list's folder.
    assert [(s["kind"], s["start"]) for s in strips] == [("movie", 10)]
    assert strips[0]["source"].endswith("/clip.mp4")
    path, _ = go(ops.save_media(recipe, "", "back.mp4"))
    assert abs(float(probe(path)["format"]["duration"]) - 1.8) < 0.1


EDL = """TITLE: From Elsewhere
FCM: NON-DROP FRAME

001  CLIP     V     C        00:00:00:05 00:00:01:05 01:00:00:00 01:00:01:00
002  NOWHERE  V     C        00:00:00:00 00:00:00:10 01:00:01:00 01:00:01:10
"""


def test_reels_are_found_among_the_files_or_said(ops):
    (ops.paths.files / "lists").mkdir()
    (ops.paths.files / "lists" / "elsewhere.edl").write_text(EDL)
    with pytest.raises(Invalid, match="NOWHERE"):
        ops.load_sequence("lists/elsewhere.edl", 25)
    (ops.paths.files / "lists" / "short.edl").write_text("\n".join(EDL.splitlines()[:4]) + "\n")
    recipe = ops.load_sequence("lists/short.edl", 25)
    strip = recipe["sequence"]["strips"][0]
    assert (strip["source"], strip["offset"], strip["length"]) == (
        str(ops.paths.files / "clip.mp4"),
        5,
        25,
    )
    with pytest.raises(Invalid, match=r"\.otio or \.edl"):
        ops.load_sequence("clip.mp4")


def test_export_sequence_the_node(ops, cut, tmp_path):
    nodes = [node("x", "media.export_sequence", values={"sequence": cut, "format": "cmx_3600"})]
    links = [link("x", "path", "out", "path"), link("x", "left_out", "out", "left")]
    outputs = [sock("path", "string"), sock("left", "json")]
    out, _ = run_root(nodes, links, outputs, tmp_path, ops=ops)
    assert out["path"].endswith("cut.edl") and len(out["left"]) == 3


def test_markers_on_a_lists_events_are_the_sequences_once(ops, cut):
    """The adapter writes the outgoing clip's notes again under a dissolve; read, each marker
    is the sequence's once, at its frame."""
    done = ops.export_sequence(cut, "cmx_3600")
    with open(done["path"]) as f:
        text = f.read()
    assert text.count("HIT") == 2
    seq = sequences.read_list(text, ".edl", ops.paths.files, 25)
    assert [(m.name, m.frame, m.colour) for m in seq.markers] == [("HIT", 20, "green")]
