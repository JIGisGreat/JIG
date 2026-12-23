"""A sound's peaks, for its waveform (docs/editors/sequencer.md#waveforms): read once by real
FFmpeg from files made for the test, kept in the cache, and sent to the editor."""

import asyncio
import os
import shutil
import subprocess
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient
from test_media import fresh_encoders, make, media_ops  # noqa: F401  (fixtures)

from jig.app import create_app
from jig.media import peaks
from jig.operations import Invalid
from jig.paths import Paths

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg isn't installed"
)


def sound(path, expr="0.5*sin(2*PI*1000*t)", seconds=1.0, rate=44100):
    """A stereo sound of `expr`, as `path`'s kind of file."""
    subprocess.run(
        [
            *("ffmpeg", "-v", "error", "-y", "-f", "lavfi"),
            *("-i", f"aevalsrc={expr}|{expr}:s={rate}:d={seconds}", str(path)),
        ],
        check=True,
    )
    return path


def read(data: bytes) -> np.ndarray:
    return np.frombuffer(data, dtype=np.int8).reshape(-1, 3)


def test_a_sound_is_its_lowest_highest_and_rms_each_hundredth(ops):
    # Half full scale for half a second, then silence: 100 bins, the first 50 loud.
    sound(ops.paths.files / "half.wav", "if(lt(t\\,0.5)\\,0.5*sin(2*PI*1000*t)\\,0)")
    got = read(asyncio.run(ops.media_peaks("half.wav")))
    assert len(got) == 100
    loud, quiet = got[2:48], got[52:]
    assert np.all(np.abs(loud[:, 0] + 63) <= 2) and np.all(np.abs(loud[:, 1] - 63) <= 2)
    assert np.all(np.abs(loud[:, 2] - 45) <= 2)  # 0.5 / sqrt(2) of 127
    assert not quiet.any()


def test_peaks_are_read_as_they_stream_whatever_the_pieces():
    samples = (np.sin(np.arange(1234) / 7) * 20000).astype("<i2").tobytes()
    whole = peaks.Reading()
    whole.feed(samples)
    pieces = peaks.Reading()
    for at in range(0, len(samples), 333):
        pieces.feed(samples[at : at + 333])
    assert pieces.peaks() == whole.peaks()
    # Two whole bins and what's left as a third.
    assert len(whole.peaks()) == 3 * 3


def test_peaks_are_kept_until_the_file_changes(ops):
    sound(ops.paths.files / "tone.mp3")
    first = asyncio.run(ops.media_peaks("tone.mp3"))
    kept = list(ops.paths.peaks.glob("*.peaks"))
    assert len(kept) == 1 and kept[0].read_bytes() == first
    assert asyncio.run(ops.media_peaks("tone.mp3")) == first
    later = time.time() + 5
    os.utime(ops.paths.files / "tone.mp3", (later, later))
    asyncio.run(ops.media_peaks("tone.mp3"))
    assert len(list(ops.paths.peaks.glob("*.peaks"))) == 2
    # A movie's sound too, asked for by two strips at once and read once.
    calls = []

    async def both():
        real = peaks.argv

        def counted(*args):
            calls.append(args)
            return real(*args)

        peaks.argv = counted
        try:
            return await asyncio.gather(ops.media_peaks("clip.mp4"), ops.media_peaks("clip.mp4"))
        finally:
            peaks.argv = real

    a, b = asyncio.run(both())
    assert a == b and abs(len(read(a)) - 200) <= 3 and len(calls) == 1


def test_what_has_no_sound_has_no_peaks(ops):
    make(ops.paths.files / "silent.mp4", "-an", "-c:v", "libx264", seconds=1)
    with pytest.raises(Invalid, match="no sound"):
        asyncio.run(ops.media_peaks("silent.mp4"))
    with pytest.raises(Invalid, match="no file"):
        asyncio.run(ops.media_peaks("gone.wav"))


def test_peaks_nothing_asks_for_are_swept(ops, monkeypatch):
    async def nothing(prefix):
        return set()

    monkeypatch.setattr(ops.zone_state, "naming", nothing)  # no database here
    sound(ops.paths.files / "tone.wav")
    asyncio.run(ops.media_peaks("tone.wav"))
    (path,) = ops.paths.peaks.glob("*.peaks")
    then = time.time() - 2 * 60 * 60
    os.utime(path, (then, then))
    assert asyncio.run(ops.sweep_media()) == 1
    assert not path.exists()


def test_peaks_are_sent_with_how_many_a_second(tmp_path):
    paths = Paths.under(tmp_path)
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home")}
    app = create_app(static_dir=tmp_path / "none", paths=paths, environ=env, log_stderr=False)
    with TestClient(app) as c:
        paths.files.mkdir(parents=True, exist_ok=True)
        sound(paths.files / "tone.ogg", seconds=0.5)
        r = c.get("/api/media/peaks", params={"path": "tone.ogg"})
        assert r.status_code == 200 and r.headers["x-per-second"] == "100"
        assert r.headers["content-type"] == "application/octet-stream"
        assert len(r.content) == 50 * 3
        assert c.get("/api/media/peaks", params={"path": "gone.ogg"}).status_code == 400
