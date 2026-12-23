"""A sequence as Media (docs/nodes/sequences.md#as-media): its strips checked, and rendered by
Save Media with real FFmpeg, higher channels over lower, cross-dissolves at cuts and every
sound strip mixed."""

import asyncio
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from test_media import make, media_ops  # noqa: F401  (the ops fixture)

from jig import media
from jig.operations.errors import Invalid

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg isn't installed"
)


def probe(path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(out.stdout)


def pixel(path, seconds: float, x: int, y: int) -> tuple[int, int, int]:
    """A frame's pixel, as RGB."""
    raw = subprocess.run(
        [
            *("ffmpeg", "-v", "error", "-ss", f"{seconds}", "-i", str(path)),
            *("-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"),
        ],
        check=True,
        capture_output=True,
    ).stdout
    w = int(probe(path)["streams"][0]["width"])
    i = (y * w + x) * 3
    return raw[i], raw[i + 1], raw[i + 2]


def seq(**given) -> dict:
    return {"sequence": {"frame_rate": 25, **given}, "steps": []}


def strip(kind, channel, start, length, **more) -> dict:
    return {"kind": kind, "channel": channel, "start": start, "length": length, **more}


def save(ops, recipe, name="out.mp4"):
    path, _ = asyncio.run(ops.save_media(recipe, "", name))
    return path


def test_strips_are_drawn_higher_channels_over_lower(ops):
    files = ops.paths.files
    recipe = seq(
        strips=[
            strip("movie", 1, 0, 25, source="clip.mp4"),
            strip("colour", 2, 12, 25, colour="#ff0000"),
            strip("sound", 3, 0, 50, source="clip.mp4", volume=0.5),
        ]
    )
    out = save(ops, recipe)
    found = probe(out)
    kinds = {s["codec_type"] for s in found["streams"]}
    assert kinds == {"video", "audio"}
    video = next(s for s in found["streams"] if s["codec_type"] == "video")
    # The size is the movie's, and the length the last strip's end, 50 frames at 25.
    assert (video["width"], video["height"]) == (160, 120)
    assert abs(float(found["format"]["duration"]) - 2.0) < 0.1
    # The movie alone, then the colour over it, then the colour alone over black.
    r, g, b = pixel(out, 0.2, 80, 60)
    assert not (r > 200 and g < 60 and b < 60)
    assert pixel(out, 0.7, 80, 60)[0] > 200
    r, g, b = pixel(out, 1.2, 80, 60)
    assert r > 200 and g < 60 and b < 60
    assert pixel(out, 1.8, 80, 60) == pytest.approx((0, 0, 0), abs=20)
    assert files.is_dir()


def test_a_cross_dissolve_blends_two_strips_at_their_cut(ops):
    recipe = seq(
        width=64,
        height=48,
        strips=[
            strip("colour", 1, 0, 25, colour="#ff0000"),
            strip("colour", 1, 25, 25, colour="#0000ff"),
        ],
        transitions=[{"channel": 1, "frame": 25, "before": 6, "after": 6}],
    )
    out = save(ops, recipe)
    assert abs(float(probe(out)["format"]["duration"]) - 2.0) < 0.1
    r, _, b = pixel(out, 1.0, 32, 24)
    assert 60 < r < 200 and 60 < b < 200
    assert pixel(out, 0.4, 32, 24)[0] > 200
    assert pixel(out, 1.6, 32, 24)[2] > 200


def test_a_range_cuts_what_is_rendered(ops):
    recipe = seq(
        width=64, height=48, start=10, end=35, strips=[strip("movie", 1, 0, 50, source="clip.mp4")]
    )
    out = save(ops, recipe)
    assert abs(float(probe(out)["format"]["duration"]) - 1.0) < 0.1


def test_sound_strips_are_mixed_with_no_picture(ops):
    recipe = seq(
        strips=[
            strip("sound", 1, 0, 25, source="clip.mp4"),
            strip("sound", 2, 10, 40, source="clip.mp4"),
        ]
    )
    out = save(ops, recipe, "out.m4a")
    found = probe(out)
    assert [s["codec_type"] for s in found["streams"]] == ["audio"]
    assert abs(float(found["format"]["duration"]) - 2.0) < 0.1


def test_what_a_sequence_holds_is_checked(ops):
    base = ops.paths.files
    with pytest.raises(media.Invalid, match="overlap in channel V1"):
        media.recipe(
            seq(
                strips=[
                    strip("colour", 1, 0, 25, colour="#fff000"),
                    strip("colour", 1, 20, 5, colour="#000000"),
                ]
            ),
            base,
        )
    with pytest.raises(media.Invalid, match="cut between two strips"):
        media.recipe(
            seq(
                strips=[strip("colour", 1, 0, 25, colour="#ffffff")],
                transitions=[{"channel": 1, "frame": 25, "before": 2, "after": 2}],
            ),
            base,
        )
    with pytest.raises(media.Invalid, match="no file"):
        media.recipe(seq(strips=[strip("movie", 1, 0, 25, source="gone.mp4")]), base)
    with pytest.raises(media.Invalid, match="doesn't take"):
        media.recipe(seq(strips=[strip("colour", 1, 0, 25, colour="#ffffff", speed=2)]), base)
    with pytest.raises(Invalid, match="nothing to show"):
        save(ops, seq(strips=[]))


def test_a_dissolve_holds_a_frame_where_a_file_has_no_more(ops):
    # Each movie runs out at its cut: the dissolve holds their first and last frames, and the
    # sounds cross-fade the same way.
    recipe = seq(
        strips=[
            strip("movie", 1, 0, 50, source="clip.mp4"),
            strip("movie", 1, 50, 50, source="clip.mp4"),
            strip("sound", 2, 0, 50, source="clip.mp4"),
            strip("sound", 2, 50, 50, source="clip.mp4"),
        ],
        transitions=[
            {"channel": 1, "frame": 50, "before": 10, "after": 10},
            {"audio": True, "channel": 2, "frame": 50, "before": 10, "after": 10},
        ],
    )
    found = probe(save(ops, recipe))
    assert {s["codec_type"] for s in found["streams"]} == {"video", "audio"}
    assert abs(float(found["format"]["duration"]) - 4.0) < 0.1


def test_the_default_render_sequence_renders_one_by_its_essentials_key(tmp_path, monkeypatch):
    """E117: Render Sequence, Essentials' copy run by its key with its inputs by name, as the
    Video Sequencer's Render Video runs it: the video beside the sequence, named after it,
    numbered rather than overwritten the second time, and said to be the sequence's."""
    from helpers import state
    from test_agents import client, wait_run

    import jig
    from jig import sharing

    shipped = tmp_path / "shipped"
    (shipped / "workflows").mkdir(parents=True)
    name = "default-render-sequence.json"
    shutil.copy(
        Path(jig.__file__).parent / "defaults" / "workflows" / name, shipped / "workflows" / name
    )
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", shipped)
    environ = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home")}
    with client(tmp_path / "jig", environ) as c:
        files = state(c).ops.paths.files
        (files / "cuts").mkdir(parents=True)
        make(files / "clip.mp4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac")
        path = c.post("/api/sequences", json={"folder": "cuts", "file": "holiday.otio"}).json()
        path = path["path"]
        added = {"path": path, "source": "clip.mp4", "length": 25}
        assert c.post("/api/sequences/strips", json=added).status_code == 200
        key = "lib@essentials:default-render-sequence:root"
        target = c.get(f"/api/targets/{key}").json()
        assert target["name"] == "Render Sequence"
        assert "mp4" in [o["value"] for o in target["hints"]["container"]["options"]]
        body = {"key": key, "inputs": {"Sequence": path, "Folder": "cuts", "File": "holiday"}}
        saved = []
        for _ in range(2):
            got = c.post("/api/run", json=body).json()
            assert got["ok"], got
            events = wait_run(c, got["run"], timeout=60)
            assert events[-1]["status"] == "succeeded", events
            result = next(e for e in events if e["type"] == "result")
            saved.append(result["outputs"]["path"])
        assert saved == [
            str(files / "cuts" / "holiday.mp4"),
            str(files / "cuts" / "holiday.001.mp4"),
        ]
        # Save Media's line names the sequence, not its first strip's file.
        said = [e["message"] for e in state(c).log.entries if e["message"].startswith("Saved ")]
        assert said and all(m.startswith("Saved holiday.otio as ") for m in said), said
        found = probe(saved[0])
        assert {s["codec_type"] for s in found["streams"]} == {"video", "audio"}
        assert abs(float(found["format"]["duration"]) - 1.0) < 0.1
        bad = c.post("/api/run", json={"key": key, "inputs": {"Nope": 1}})
        assert bad.status_code == 400 and "Sequence" in bad.text
        gone = c.post("/api/run", json={"key": "lib@essentials:gone:root"})
        assert gone.status_code == 404
