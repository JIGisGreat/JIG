"""Sequences (docs/nodes/sequences.md): an `.otio` file made, edited as Blender's Video
Sequencer edits, read back by OpenTimelineIO, and rendered through Load Sequence, with real
FFmpeg on the media tests' clip."""

import asyncio
import shutil

import opentimelineio as otio
import pytest
from helpers import link, node, sock
from test_files import run_root
from test_media import media_ops  # noqa: F401  (the ops fixture)
from test_media_proxies import made as played
from test_sequence_media import probe

from jig.operations.errors import Invalid

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg isn't installed"
)


def go(coro):
    return asyncio.run(coro)


@pytest.fixture(name="made")
def made_sequence(ops):
    """A new sequence, its path."""
    return ops.new_sequence("", "cut")["path"]


def strips_of(info, kind=None):
    return [s for s in info["strips"] if kind is None or s["kind"] == kind]


def test_a_new_sequence_is_an_empty_otio_file(ops, made):
    assert made.endswith("cut.otio")
    info = ops.sequence_info(made)
    got = (info["name"], info["frame_rate"], info["strips"], info["frames"])
    assert got == ("cut", 24.0, [], 0)
    timeline = otio.adapters.read_from_file(made)
    assert isinstance(timeline, otio.schema.Timeline)
    with pytest.raises(Invalid, match="exists"):
        ops.new_sequence("", "cut.otio")
    with pytest.raises(Invalid, match=r"\.otio file"):
        ops.sequence_info("clip.mp4")


def test_a_video_adds_its_movie_in_v1_and_its_sound_in_a1_linked(ops, made):
    info = go(ops.add_strip(made, "file", "clip.mp4", frame=-1))
    movie, sound = info["added"]
    by = {s["id"]: s for s in info["strips"]}
    # The clip's frame rate, as Blender's Use Movie Framerate, and its 50 frames.
    assert info["frame_rate"] == 25.0
    assert (by[sound]["kind"], by[sound]["track"]) == ("sound", "A1")
    assert (by[movie]["kind"], by[movie]["track"], by[movie]["length"]) == ("movie", "V1", 50)
    assert by[sound]["link"] == by[movie]["link"] is not None
    assert by[movie]["source"] == "clip.mp4"
    # The next goes after the last; a colour where they are goes in the lowest free video
    # channel, V2, and the file's two tracks are a Video and an Audio track.
    after = go(ops.add_strip(made, "file", "clip.mp4", frame=-1, offset=10))
    assert [s["start"] for s in strips_of(after) if s["id"] in after["added"]] == [50, 50]
    assert {s["length"] for s in strips_of(after) if s["id"] in after["added"]} == {40}
    colour = go(ops.add_strip(made, "colour", colour="#ff0000ff", frame=0, length=10))
    added = next(s for s in colour["strips"] if s["id"] in colour["added"])
    assert (added["track"], added["colour"], added["length"]) == ("V2", "#ff0000", 10)
    timeline = otio.adapters.read_from_file(made)
    assert [(t.name, t.kind) for t in timeline.tracks] == [
        ("V1", "Video"),
        ("V2", "Video"),
        ("A1", "Audio"),
    ]
    with pytest.raises(Invalid, match="past the end"):
        go(ops.add_strip(made, "file", "clip.mp4", length=60))


def test_strips_move_trim_split_and_go_with_those_linked(ops, made):
    movie, sound = go(ops.add_strip(made, "file", "clip.mp4", frame=0))["added"]
    info = go(ops.change_strips(made, [movie], move=10, channels=1))
    by = {s["id"]: s for s in info["strips"]}
    assert (by[movie]["start"], by[movie]["track"]) == (10, "V2")
    assert (by[sound]["start"], by[sound]["track"]) == (10, "A2")
    info = go(ops.change_strips(made, [movie], changes={"length": 30, "offset": 5}))
    assert {(s["length"], s["offset"]) for s in info["strips"]} == {(30, 5)}
    other = go(ops.add_strip(made, "colour", frame=0, length=10, channel=2))["added"][0]
    # Moved onto the movie in V2, it's shuffled up to V3, as Blender's G shuffles; so is a
    # trim onto it, and a move with no channel above with room is refused.
    info = go(ops.change_strips(made, [other], move=5))
    assert [(s["start"], s["track"]) for s in info["strips"] if s["id"] == other] == [(5, "V3")]
    go(ops.change_strips(made, [other], move=-5, channels=-1))
    info = go(ops.change_strips(made, [other], changes={"length": 20}))
    assert [(s["length"], s["track"]) for s in info["strips"] if s["id"] == other] == [(20, "V3")]
    go(ops.change_strips(made, [other], channels=-1, changes={"length": 10}))
    top = go(ops.add_strip(made, "colour", frame=0, length=10, channel=128))["added"][0]
    with pytest.raises(Invalid, match="no room"):
        go(ops.change_strips(made, [other], changes={"channel": 128}))
    go(ops.remove_strips(made, [top]))
    info = go(ops.split_strips(made, [movie], 20))
    right = info["added"]
    by = {s["id"]: s for s in info["strips"]}
    assert (by[movie]["start"], by[movie]["length"]) == (10, 10)
    new_movie = next(by[i] for i in right if by[i]["kind"] == "movie")
    assert (new_movie["start"], new_movie["length"], new_movie["offset"]) == (20, 20, 15)
    assert len({by[i]["link"] for i in right}) == 1 and by[right[0]]["link"] != by[movie]["link"]
    # Unlinked, the sound stays; removed, the movie takes nothing else with it.
    for changes, said in (
        ({"volume": float("nan")}, "Volume is a number"),
        ({"volume": "loud"}, "Volume is a number"),
        ({"mute": "maybe"}, "Mute is true or false"),
        ({"length": float("inf")}, "Length is a whole number"),
    ):
        with pytest.raises(Invalid, match=said):
            go(ops.change_strips(made, [movie], changes=changes))
    info = go(ops.change_strips(made, [movie], changes={"mute": "false", "volume": "0.5"}))
    assert {(s["mute"], s["volume"]) for s in info["strips"] if s["id"] == movie} == {(False, 0.5)}
    go(ops.change_strips(made, [movie], changes={"linked": "false"}))
    info = go(ops.remove_strips(made, [movie]))
    assert info["removed"] == [movie] and sound in {s["id"] for s in info["strips"]}
    with pytest.raises(Invalid, match="no strip"):
        go(ops.remove_strips(made, ["strip-99"]))


def test_a_cross_dissolve_is_written_as_otio_and_rendered(ops, made):
    first = go(ops.add_strip(made, "file", "clip.mp4", frame=0, sound=False))["added"][0]
    second = go(ops.add_strip(made, "colour", frame=-1, length=25, channel=1))["added"][0]
    info = go(ops.add_transition(made, [second, first], 10))
    assert info["transitions"] == [
        {"id": info["transition"], "a": first, "b": second, "before": 5, "after": 5, "length": 10}
    ]
    # The timeline held, as a track alone is let go with it.
    timeline = otio.adapters.read_from_file(made)
    track = timeline.tracks[0]
    assert [type(i).__name__ for i in track] == ["Clip", "Transition", "Clip"]
    assert track[1].transition_type == otio.schema.TransitionTypes.SMPTE_Dissolve
    with pytest.raises(Invalid, match="at a cut"):
        go(ops.add_transition(made, [first, first], 4))
    # Moving one strip away lets the dissolve go; a gap is written between.
    info = go(ops.change_strips(made, [second], move=5))
    assert info["transitions"] == []
    timeline = otio.adapters.read_from_file(made)
    assert [type(i).__name__ for i in timeline.tracks[0]] == [
        "Clip",
        "Gap",
        "Clip",
    ]
    go(ops.change_strips(made, [second], move=-5))
    go(ops.add_transition(made, [first, second], 10))
    recipe = ops.load_sequence(made)
    path, _ = go(ops.save_media(recipe, "", "cut.mp4"))
    assert abs(float(probe(path)["format"]["duration"]) - 3.0) < 0.1
    # A Preview plays it through a proxy, at the clip's size.
    shown = played(ops, recipe)
    assert (shown["width"], shown["duration"], shown["video"]) == (160, 3.0, True)
    assert ops.proxies.shown(shown["proxy"]) is not None


def test_a_cross_dissolve_is_changed_within_its_strips_and_removed(ops, made):
    first = go(ops.add_strip(made, "colour", frame=0, length=20))["added"][0]
    second = go(ops.add_strip(made, "colour", frame=-1, length=10))["added"][0]
    tid = go(ops.add_transition(made, [first, second], 6))["transition"]
    info = go(ops.change_transitions(made, [tid], {"length": 9}))
    assert [(t["before"], t["after"], t["length"]) for t in info["transitions"]] == [(4, 5, 9)]
    info = go(ops.change_transitions(made, [tid], {"before": 15, "after": 2}))
    assert [(t["before"], t["after"]) for t in info["transitions"]] == [(15, 2)]
    for changes, said in (
        ({"after": 11}, "within both strips"),
        ({"before": 0, "after": 0}, "1 frame or more"),
        ({"kind": "wipe"}, "can't change"),
        ({"length": "long"}, "whole number"),
    ):
        with pytest.raises(Invalid, match=said):
            go(ops.change_transitions(made, [tid], changes))
    with pytest.raises(Invalid, match="no transition"):
        go(ops.change_transitions(made, ["transition-99"], {"length": 4}))
    # A refused change leaves the file as it was.
    assert ops.sequence_info(made)["transitions"][0]["before"] == 15
    assert go(ops.remove_transitions(made, [tid]))["transitions"] == []


def test_markers_and_settings(ops, made):
    info = go(ops.add_marker(made, "", 0, "green"))
    mid = info["marker"]
    assert info["markers"] == [{"id": mid, "name": "F_01", "frame": 0, "colour": "green"}]
    info = go(ops.change_markers(made, [mid], move=12, changes={"name": "Drop"}))
    assert info["markers"][0] == {"id": mid, "name": "Drop", "frame": 12, "colour": "green"}
    timeline = otio.adapters.read_from_file(made)
    marker = timeline.tracks.markers[0]
    assert (marker.name, marker.color) == ("Drop", "GREEN")
    info = go(ops.change_sequence(made, {"start": 5, "end": 20, "tempo": 90, "width": 320}))
    assert (info["start"], info["end"], info["frames"], info["tempo"]) == (5, 20, 15, 90)
    info = go(ops.change_sequence(made, {"end": 0}))
    assert info["end"] == 0
    with pytest.raises(Invalid, match="can't change"):
        go(ops.change_sequence(made, {"speed": 2}))
    # A value that isn't a number, or isn't finite, is refused by name.
    for bad in ("abc", "nan", float("inf"), None, True):
        with pytest.raises(Invalid, match="Frame Rate is a number"):
            go(ops.change_sequence(made, {"frame_rate": bad}))
    assert go(ops.remove_markers(made, [mid]))["markers"] == []


def test_an_otio_file_from_elsewhere_is_read(ops):
    rt, tr = otio.opentime.RationalTime, otio.opentime.TimeRange
    timeline = otio.schema.Timeline(name="Elsewhere", global_start_time=rt(0, 25))
    video = otio.schema.Track(kind=otio.schema.TrackKind.Video)
    video.append(otio.schema.Gap(source_range=tr(rt(0, 25), rt(10, 25))))
    video.append(
        otio.schema.Clip(
            name="shot",
            media_reference=otio.schema.ExternalReference(target_url="clip.mp4"),
            source_range=tr(rt(5, 25), rt(20, 25)),
        )
    )
    audio = otio.schema.Track(kind=otio.schema.TrackKind.Audio)
    audio.append(
        otio.schema.Clip(
            media_reference=otio.schema.ExternalReference(
                target_url=(ops.paths.files / "clip.mp4").as_uri()
            ),
            source_range=tr(rt(0, 25), rt(25, 25)),
        )
    )
    timeline.tracks.extend([video, audio])
    otio.adapters.write_to_file(timeline, str(ops.paths.files / "elsewhere.otio"))
    info = ops.sequence_info("elsewhere.otio")
    assert info["frame_rate"] == 25.0
    shape = [
        (s["kind"], s["channel"], s["start"], s["length"], s["offset"]) for s in info["strips"]
    ]
    assert shape == [
        ("movie", 1, 10, 20, 5),
        ("sound", 1, 0, 25, 0),
    ]
    assert len({s["id"] for s in info["strips"]}) == 2
    # Edited, it's written back with JIG's ids and what it didn't change.
    go(ops.add_marker("elsewhere.otio", "Here", 3, "blue"))
    again = ops.sequence_info("elsewhere.otio")
    assert again["strips"] == info["strips"]


def test_a_clip_that_lasts_no_frames_is_left_out_and_the_rest_opens(ops, caplog):
    # QA-128: a clip of -10 frames was read as a strip running backwards; H167 review: one such
    # clip made the whole file unopenable, so it's left out with a warning instead.
    caplog.set_level("WARNING", logger="jig.sequences")
    rt, tr = otio.opentime.RationalTime, otio.opentime.TimeRange
    timeline = otio.schema.Timeline(name="Bad", global_start_time=rt(0, 25))
    video = otio.schema.Track(kind=otio.schema.TrackKind.Video)
    for name, frames in (("fine", 50), ("backwards", -10), ("also fine", 25)):
        video.append(
            otio.schema.Clip(
                name=name,
                media_reference=otio.schema.ExternalReference(target_url="clip.mp4"),
                source_range=tr(rt(0, 25), rt(frames, 25)),
            )
        )
    timeline.tracks.append(video)
    otio.adapters.write_to_file(timeline, str(ops.paths.files / "bad.otio"))
    info = ops.sequence_info("bad.otio")
    assert [s["name"] for s in info["strips"]] == ["fine", "also fine"]
    assert any("backwards" in r.getMessage() for r in caplog.records)


SAVED = {"path": "string"}


def test_the_nodes_make_edit_and_render_a_sequence(ops, tmp_path):
    nodes = [
        node("new", "media.new_sequence", values={"file": "nodes"}),
        node("add", "media.add_strip", values={"path": "clip.mp4"}),
        node("cut", "media.split_strips", values={"frame": 25}),
        node("load", "media.load_sequence"),
        node("save", "media.save", values={"file": "nodes.mp4", "container": "file"}),
    ]
    links = [
        link("new", "sequence", "add", "sequence"),
        link("add", "sequence", "cut", "sequence"),
        link("cut", "sequence", "load", "sequence"),
        link("load", "media", "save", "media"),
        link("save", "path", "out", "path"),
    ]
    out, _ = run_root(nodes, links, [sock("path", "string")], tmp_path, ops=ops)
    assert abs(float(probe(out["path"])["format"]["duration"]) - 2.0) < 0.1
    info = ops.sequence_info("nodes.otio")
    assert len(info["strips"]) == 4


def test_change_transitions_the_node(ops, made, tmp_path):
    first = go(ops.add_strip(made, "colour", frame=0, length=20))["added"][0]
    second = go(ops.add_strip(made, "colour", frame=-1, length=20))["added"][0]
    tid = go(ops.add_transition(made, [first, second], 6))["transition"]
    nodes = [
        node(
            "change",
            "media.change_transitions",
            values={"sequence": made, "transitions": [tid], "changes": {"length": 12}},
        )
    ]
    out, _ = run_root(
        nodes,
        [link("change", "sequence", "out", "path")],
        [sock("path", "string")],
        tmp_path,
        ops=ops,
    )
    assert out["path"] == made
    assert ops.sequence_info(made)["transitions"][0]["length"] == 12
