"""Playing Media in the browser (docs/nodes/media/recipes.md#playing-media): what the browser plays
as it is, and proxies made in the cache for the rest, with real FFmpeg on clips made for the
test."""

import asyncio
import io
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from test_media import fresh_encoders, make, media_ops  # noqa: F401  (fixtures)

from jig import media
from jig.app import create_app
from jig.media import proxies, thumbnails
from jig.operations import Invalid, Unavailable
from jig.paths import Paths

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg isn't installed"
)

H264 = ("-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac")


def summary(path, fmt, video="", audio="", pixels="yuv420p"):
    return path, {"format": fmt, "video_codec": video, "audio_codec": audio, "pixel_format": pixels}


@pytest.mark.parametrize(
    "path, info, plays",
    [
        (*summary("a.mp4", "mov,mp4,m4a,3gp,3g2,mj2", "h264", "aac"), True),
        (*summary("a.mov", "mov,mp4,m4a,3gp,3g2,mj2", "h264", "aac"), True),
        (*summary("a.webm", "matroska,webm", "vp9", "opus", "yuv420p10le"), True),
        (*summary("a.mp4", "mov,mp4,m4a,3gp,3g2,mj2", "av1", ""), True),
        # Matroska isn't played everywhere, nor H.265, nor H.264 in 10 bits or 4:2:2.
        (*summary("a.mkv", "matroska,webm", "h264", "aac"), False),
        (*summary("a.mp4", "mov,mp4,m4a,3gp,3g2,mj2", "hevc", "aac"), False),
        (*summary("a.mp4", "mov,mp4,m4a,3gp,3g2,mj2", "h264", "aac", "yuv420p10le"), False),
        (*summary("a.mov", "mov,mp4,m4a,3gp,3g2,mj2", "prores", "pcm_s16le", "yuv422p10le"), False),
        (*summary("a.mp4", "mov,mp4,m4a,3gp,3g2,mj2", "h264", "ac3"), False),
        (*summary("a.avi", "avi", "h264", "mp3"), False),
        # Sound alone.
        (*summary("a.mp3", "mp3", "", "mp3"), True),
        (*summary("a.wav", "wav", "", "pcm_s16le"), True),
        (*summary("a.m4a", "mov,mp4,m4a,3gp,3g2,mj2", "", "aac"), True),
        (*summary("a.flac", "flac", "", "flac"), True),
        (*summary("a.wma", "asf", "", "wmav2"), False),
    ],
)
def test_what_the_browser_plays(path, info, plays):
    assert proxies.playable(Path(path), info) is plays


def test_a_proxys_size_fits_unless_given():
    assert proxies.size_for(3840, 0) == 25
    assert proxies.size_for(1920, 0) == 50
    assert proxies.size_for(1280, 0) == 50
    assert proxies.size_for(1000, 0) == 75
    assert proxies.size_for(640, 0) == 100
    assert proxies.size_for(160, 0) == 100
    assert proxies.size_for(3840, 50) == 50


def made(ops, value, size=0):
    """`media_playback`, waiting for a proxy being made."""

    async def go():
        out = await ops.media_playback(value, size)
        job = ops.proxies.making.get(out.get("proxy"))
        if job is not None and job.task is not None:
            await job.task
        return out

    return asyncio.run(go())


def probe(path):
    found = subprocess.run(
        [
            *("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries"),
            *("frame=key_frame:stream=width,height,codec_name", "-of", "json", str(path)),
        ],
        capture_output=True,
        check=True,
    )
    return json.loads(found.stdout)


def test_a_file_the_browser_plays_is_sent_as_it_is(ops):
    out = asyncio.run(ops.media_playback("clip.mp4"))
    assert out["file"] == str(ops.paths.files / "clip.mp4")
    assert out["ready"] and out["video"] and out["audio"]
    assert (out["width"], out["height"], out["frame_rate"]) == (160, 120, 25)
    assert not ops.paths.proxies.exists()


def test_a_recipe_is_a_proxy_every_frame_a_keyframe(ops):
    recipe = {"source": "clip.mp4", "steps": [{"op": "trim", "start": 0.5, "end": 1.5}]}
    seen = []
    ops.listeners.add(seen.append)
    out = made(ops, recipe)
    assert out["ready"] is False and out["size"] == 100 and out["duration"] == 1
    assert seen[-1]["proxy"] == {"id": out["proxy"], "ready": True, "progress": 1.0}
    path = ops.media_proxy(out["proxy"])
    assert path.parent == ops.paths.proxies and path.suffix == ".mp4"
    found = probe(path)
    assert found["streams"][0]["codec_name"] == "h264"
    assert {f["key_frame"] for f in found["frames"]} == {1}
    assert len(found["frames"]) == 25
    # Asked again, it's there.
    again = asyncio.run(ops.media_playback(recipe))
    assert again["ready"] and again["proxy"] == out["proxy"]


def test_a_file_the_browser_cant_play_is_a_proxy_at_its_size(ops):
    make(ops.paths.files / "big.mkv", *H264, size="1280x720", seconds=1)
    out = made(ops, "big.mkv")
    assert out["size"] == 50 and (out["width"], out["height"]) == (1280, 720)
    found = probe(ops.media_proxy(out["proxy"]))
    assert (found["streams"][0]["width"], found["streams"][0]["height"]) == (640, 360)
    quarter = made(ops, "big.mkv", 25)
    assert quarter["proxy"] != out["proxy"]
    assert probe(ops.media_proxy(quarter["proxy"]))["streams"][0]["width"] == 320


def test_sound_alone_is_a_sound_proxy(ops):
    subprocess.run(
        [
            *("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=duration=1"),
            *("-c:a", "pcm_s24le", str(ops.paths.files / "tone.mka")),
        ],
        check=True,
    )
    out = made(ops, "tone.mka")
    assert not out["video"] and out["audio"]
    assert ops.media_proxy(out["proxy"]).suffix == ".m4a"


def test_a_changed_file_is_a_new_proxy(ops):
    recipe = {"source": "clip.mp4", "steps": [{"op": "mute"}]}
    first = made(ops, recipe)["proxy"]
    path = ops.paths.files / "clip.mp4"
    os.utime(path, (time.time() + 5, time.time() + 5))
    assert made(ops, recipe)["proxy"] != first


def test_a_proxy_that_fails_is_said_once_then_tried_again(ops, monkeypatch):
    recipe = {"source": "clip.mp4", "steps": [{"op": "mute"}]}
    real = media.encode

    async def broken(*args, **kwargs):
        raise media.MediaError("FFmpeg fell over")

    monkeypatch.setattr(media, "encode", broken)
    seen = []
    ops.listeners.add(seen.append)
    out = made(ops, recipe)
    assert seen[-1]["proxy"]["error"] == "FFmpeg fell over"
    with pytest.raises(Unavailable, match="FFmpeg fell over"):
        asyncio.run(ops.media_playback(recipe))
    assert not list(ops.paths.proxies.glob("*"))  # nothing half-written left
    monkeypatch.setattr(media, "encode", real)
    assert made(ops, recipe)["proxy"] == out["proxy"]
    assert ops.media_proxy(out["proxy"]).is_file()


def test_media_with_nothing_to_play_or_no_proxy_is_an_error(ops):
    with pytest.raises(Invalid, match="no file"):
        asyncio.run(ops.media_playback("gone.mp4"))
    with pytest.raises(Invalid, match="no proxy"):
        ops.media_proxy("0123456789abcdef")
    with pytest.raises(Invalid, match="no proxy"):
        ops.media_proxy("../../secret")


def test_a_videos_thumbnail_is_a_small_jpeg_of_a_frame_a_tenth_in(ops):
    assert thumbnails.moment(2) == 0.2 and thumbnails.moment(3600) == 60
    make(ops.paths.files / "wide.mkv", *H264, size="640x360", seconds=1)
    data = asyncio.run(ops.media_thumbnail("wide.mkv", 128))
    assert data[:3] == b"\xff\xd8\xff"
    with Image.open(io.BytesIO(data)) as picture:
        assert picture.size == (128, 72)
    # Never made larger than it is, and nothing left in the cache.
    with Image.open(io.BytesIO(asyncio.run(ops.media_thumbnail("clip.mp4", 512)))) as picture:
        assert picture.size == (160, 120)
    assert not list(ops.paths.cache.glob("*.jig-tmp"))
    subprocess.run(
        [
            *("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=duration=1"),
            str(ops.paths.files / "tone.wav"),
        ],
        check=True,
    )
    with pytest.raises(Invalid, match="no video"):
        asyncio.run(ops.media_thumbnail("tone.wav"))
    with pytest.raises(Invalid, match="no file"):
        asyncio.run(ops.media_thumbnail("gone.mp4"))


def test_proxies_nothing_shows_are_swept(ops, monkeypatch):
    async def nothing(prefix):
        return set()

    monkeypatch.setattr(ops.zone_state, "naming", nothing)  # no database here
    recipe = {"source": "clip.mp4", "steps": [{"op": "mute"}]}
    path = ops.media_proxy(made(ops, recipe)["proxy"])
    asyncio.run(ops.sweep_media())
    assert path.is_file()
    then = time.time() - 2 * 60 * 60
    os.utime(path, (then, then))
    assert asyncio.run(ops.sweep_media()) == 1
    assert not path.exists()


def test_a_proxy_is_sent_in_ranges(tmp_path):
    paths = Paths.under(tmp_path)
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home")}
    app = create_app(static_dir=tmp_path / "none", paths=paths, environ=env, log_stderr=False)
    with TestClient(app) as c:
        paths.files.mkdir(parents=True, exist_ok=True)
        make(paths.files / "clip.mkv", *H264, seconds=1)
        r = c.post("/api/media/playback", json={"media": "clip.mkv"})
        assert r.status_code == 200 and r.json()["ready"] is False
        found = r.json()["proxy"]
        for _ in range(200):
            if c.post("/api/media/playback", json={"media": "clip.mkv"}).json()["ready"]:
                break
            time.sleep(0.05)
        r = c.get(f"/api/media/proxies/{found}", headers={"range": "bytes=0-99"})
        assert r.status_code == 206 and len(r.content) == 100
        assert r.headers["content-type"] == "video/mp4"
        assert c.post("/api/media/playback", json={"media": "nothing.mp4"}).status_code == 400
        # What a file holds, for the Media Player's Footage tab: Media Info's.
        info = c.get("/api/media/info", params={"path": "clip.mkv"}).json()
        assert info["video_codec"] == "h264" and info["width"] > 0
        assert c.get("/api/media/info", params={"path": "nothing.mp4"}).status_code == 400
        # A thumbnail, kept by the browser for good.
        r = c.get("/api/media/thumbnail", params={"path": "clip.mkv", "size": 64})
        assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
        assert "immutable" in r.headers["cache-control"]


def test_proxies_are_encoded_a_few_at_once(ops, monkeypatch):
    from jig.operations import proxies as proxy_ops

    busy, most = 0, 0

    async def encode(*_):
        nonlocal busy, most
        busy += 1
        most = max(most, busy)
        await asyncio.sleep(0.01)
        busy -= 1

    monkeypatch.setattr(type(ops), "_make_proxy", lambda self, *a: encode(*a))

    async def go():
        await asyncio.gather(*(ops._queued_proxy(i) for i in range(6)))

    asyncio.run(go())
    assert most == proxy_ops.PROXIES_AT_ONCE
