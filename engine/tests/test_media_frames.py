"""A strip's frames, for its thumbnails (docs/editors/sequencer.md#thumbnails): drawn by real
FFmpeg from files made for the test at the times asked for, kept in the cache, and sent."""

import asyncio
import io
import os
import shutil
import subprocess
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from test_media import fresh_encoders, make, media_ops  # noqa: F401  (fixtures)

from jig.app import create_app
from jig.media import thumbnails
from jig.operations import Invalid
from jig.paths import Paths

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg isn't installed"
)


def picture(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGB")


def rgb(image: Image.Image, x: int, y: int) -> tuple[int, int, int]:
    found = image.getpixel((x, y))
    assert isinstance(found, tuple)
    return found[0], found[1], found[2]


def test_a_frame_is_drawn_at_its_time_and_kept_until_the_file_changes(ops):
    # Red for a second, then blue: a frame at 0.2 s is red and one at 1.5 s blue.
    subprocess.run(
        [
            *("ffmpeg", "-v", "error", "-y", "-f", "lavfi"),
            *("-i", "color=c=red:size=160x90:rate=25:duration=1"),
            *("-f", "lavfi", "-i", "color=c=blue:size=160x90:rate=25:duration=1"),
            *("-filter_complex", "[0:v][1:v]concat=n=2:v=1", "-pix_fmt", "yuv420p"),
            str(ops.paths.files / "two.mp4"),
        ],
        check=True,
    )
    red = picture(asyncio.run(ops.media_frame("two.mp4", 0.2, 64)))
    blue = picture(asyncio.run(ops.media_frame("two.mp4", 1.5, 64)))
    assert red.size == (64, 36)
    r, _, b = rgb(red, 32, 18)
    assert r > 200 and b < 60
    r, _, b = rgb(blue, 32, 18)
    assert b > 200 and r < 60
    assert len(list(ops.paths.frames.glob("*.jpg"))) == 2

    # Asked again, it's the one kept, two strips asking at once draw it once.
    calls = []
    real = thumbnails.argv

    def counted(*args):
        calls.append(args)
        return real(*args)

    async def twice():
        return await asyncio.gather(
            ops.media_frame("two.mp4", 0.6, 64), ops.media_frame("two.mp4", 0.6, 64)
        )

    thumbnails.argv = counted
    try:
        a, b2 = asyncio.run(twice())
        assert a == b2 and len(calls) == 1
        asyncio.run(ops.media_frame("two.mp4", 0.2, 64))
        assert len(calls) == 1
        # The file changed: drawn again.
        later = time.time() + 5
        os.utime(ops.paths.files / "two.mp4", (later, later))
        asyncio.run(ops.media_frame("two.mp4", 0.2, 64))
        assert len(calls) == 2
    finally:
        thumbnails.argv = real


def test_a_time_past_the_end_is_its_last_frame_and_a_picture_is_itself(ops):
    assert picture(asyncio.run(ops.media_frame("clip.mp4", 99, 80))).size == (80, 60)
    Image.new("RGB", (40, 80), (0, 255, 0)).save(ops.paths.files / "green.png")
    got = picture(asyncio.run(ops.media_frame("green.png", 3, 64)))
    assert got.size == (32, 64) and rgb(got, 16, 32)[1] > 200


def test_what_has_no_picture_has_no_frames(ops):
    subprocess.run(
        [
            *("ffmpeg", "-v", "error", "-y", "-f", "lavfi"),
            *("-i", "sine=duration=1", str(ops.paths.files / "tone.wav")),
        ],
        check=True,
    )
    with pytest.raises(Invalid, match="no video"):
        asyncio.run(ops.media_frame("tone.wav", 0, 64))
    with pytest.raises(Invalid, match="no file"):
        asyncio.run(ops.media_frame("gone.mp4", 0, 64))


def test_frames_nothing_asks_for_are_swept(ops, monkeypatch):
    async def nothing(prefix):
        return set()

    monkeypatch.setattr(ops.zone_state, "naming", nothing)  # no database here
    asyncio.run(ops.media_frame("clip.mp4", 0.5, 64))
    (path,) = ops.paths.frames.glob("*.jpg")
    then = time.time() - 2 * 60 * 60
    os.utime(path, (then, then))
    assert asyncio.run(ops.sweep_media()) == 1
    assert not path.exists()


def test_a_frame_is_sent_as_a_jpeg(tmp_path):
    paths = Paths.under(tmp_path)
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home")}
    app = create_app(static_dir=tmp_path / "none", paths=paths, environ=env, log_stderr=False)
    with TestClient(app) as c:
        paths.files.mkdir(parents=True, exist_ok=True)
        make(paths.files / "clip.mp4", "-c:v", "libx264", "-pix_fmt", "yuv420p")
        r = c.get("/api/media/frame", params={"path": "clip.mp4", "at": 1, "size": 96})
        assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
        assert picture(r.content).size == (96, 72)
        assert c.get("/api/media/frame", params={"path": "gone.mp4"}).status_code == 400
