"""Play Media (docs/architecture/operations/window.md#play-media): Media's sound played in the
window the request or run came from, or the one used most recently from none, as a Preview plays
it, with real
FFmpeg on clips made for the test."""

from __future__ import annotations

import json
import shutil
import subprocess
import time

import pytest
from helpers import link, node, run_root, sock, state
from test_agents import client
from test_media import make
from test_notify import _one, heard, ok
from test_show import TAB

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg isn't installed"
)

H264 = ("-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac")


def _files(c):
    folder = state(c).ops.paths.files
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def test_play_media_goes_to_the_window_that_asked(tmp_path):
    with client(tmp_path) as c:
        clip = make(_files(c) / "clip.mp4", *H264)
        with c.websocket_connect("/api/events?client=tab-1") as ws:
            got = ok(c.post("/api/media/play", json={"media": "clip.mp4"}, headers=TAB))
            assert got["heard"] is True and got["media"]["source"] == str(clip)
            m = heard(ws, "media")
            assert m["window"] == "tab-1" and m["name"] == "clip.mp4"
            # Played as it is, as a Preview plays it: the window plays its sound alone.
            assert m["playback"]["file"] == str(clip) and m["playback"]["ready"]
            # From a tab closed since, the one used most recently plays it, and only it.
            gone = {"x-jig-client": "tab-2"}
            ok(c.post("/api/media/play", json={"media": "clip.mp4"}, headers=gone))
            assert heard(ws, "media")["window"] == "tab-1"
        # With no window open, nobody heard it.
        assert ok(c.post("/api/media/play", json={"media": "clip.mp4"}))["heard"] is False
        lines = [e["message"] for e in state(c).ops.log.entries if "“" in e["message"]]
        assert lines[-1] == "Played “clip.mp4”"


def test_an_automations_media_plays_in_the_window_used_last(tmp_path):
    """Q-6: from no window, in one: the tab opened or focused most recently that's still open."""
    with client(tmp_path) as c:
        make(_files(c) / "clip.mp4", *H264)

        def played() -> str | None:
            ok(c.post("/api/media/play", json={"media": "clip.mp4"}))
            window = heard(one, "media")["window"]
            assert heard(two, "media")["window"] == window  # one event, for one tab
            return window

        def use(ws, tab: str) -> None:
            ws.send_text('{"type": "used"}')
            for _ in range(200):  # the socket's message is handled beside the requests
                if state(c).ops._last_used() == tab:
                    return
                time.sleep(0.01)
            raise AssertionError(f"{tab} wasn't used")

        with (
            c.websocket_connect("/api/events?client=tab-1") as one,
            c.websocket_connect("/api/events?client=tab-2") as two,
        ):
            assert played() == "tab-2"  # opened last
            use(one, "tab-1")
            assert played() == "tab-1"
            use(two, "tab-2")
            assert played() == "tab-2"
        # With none open, none plays it.
        assert state(c).ops._last_used() is None


def test_while_muted_the_window_is_told_and_it_isnt_heard(tmp_path):
    """QA-8: Mute, as the layout keeps it, holds it back, so Heard is false and the log says so;
    the window still gets the event, to say it wasn't played."""
    with client(tmp_path) as c:
        make(_files(c) / "clip.mp4", *H264)
        layout = state(c).ops.paths.layout
        layout.parent.mkdir(parents=True, exist_ok=True)
        layout.write_text(json.dumps({"interface": {"sounds": {"mute": True}}}))
        with c.websocket_connect("/api/events?client=tab-1") as ws:
            got = ok(c.post("/api/media/play", json={"media": "clip.mp4"}, headers=TAB))
            assert got["heard"] is False and heard(ws, "media")["window"] == "tab-1"
            lines = [e["message"] for e in state(c).ops.log.entries if "“" in e["message"]]
            assert lines[-1] == "Didn't play “clip.mp4”: sound is muted"
            layout.write_text(json.dumps({"interface": {"sounds": {"mute": False}}}))
            assert ok(c.post("/api/media/play", json={"media": "clip.mp4"}, headers=TAB))["heard"]


def test_media_without_sound_or_a_file_is_refused(tmp_path):
    with client(tmp_path) as c:
        folder = _files(c)
        subprocess.run(
            [
                *("ffmpeg", "-v", "error", "-y", "-f", "lavfi"),
                *("-i", "testsrc=size=64x48:rate=25:duration=1", *H264[:4]),
                str(folder / "silent.mp4"),
            ],
            check=True,
        )
        for media in ("silent.mp4", "nothing.mp4"):
            r = c.post("/api/media/play", json={"media": media})
            assert r.status_code == 400, media
        assert (
            "has no sound to play" in c.post("/api/media/play", json={"media": "silent.mp4"}).text
        )


def test_a_recipe_with_steps_plays_a_proxy_of_its_sound_alone(tmp_path):
    with client(tmp_path) as c:
        make(_files(c) / "clip.mp4", *H264)
        ops = state(c).ops
        recipe = {"source": "clip.mp4", "steps": [{"op": "trim", "start": 0.5, "end": 1.5}]}

        async def play():
            got = await ops.play_media(recipe)
            return got, await ops.media_playback(recipe, sound=True)

        assert c.portal is not None
        _, playback = c.portal.call(play)
        assert not playback["video"] and playback["size"] == 0
        job = ops.proxies.making.get(playback["proxy"])

        async def made():
            if job is not None and job.task is not None:
                await job.task

        c.portal.call(made)
        # Its sound alone, an M4A, apart from a video's proxy of the same recipe.
        assert ops.media_proxy(playback["proxy"]).suffix == ".m4a"
        video = c.portal.call(lambda: ops.media_playback(recipe))
        assert video["proxy"] != playback["proxy"] and video["video"]


def test_the_node_plays_in_its_runs_window(tmp_path):
    with client(tmp_path) as c:
        clip = make(_files(c) / "clip.mp4", *H264)
        wf = _one("system.play_media", {"media": "clip.mp4"}, "media", "media")
        with c.websocket_connect("/api/events?client=tab-1") as ws:
            assert ok(c.post("/api/run", json={"workflow": wf.dump()}, headers=TAB))["ok"]
            m = heard(ws, "media")
            assert m["window"] == "tab-1" and m["playback"]["file"] == str(clip)


def test_the_node_passes_the_media_on_and_says_whether_it_was_heard(tmp_path):
    (tmp_path / "files").mkdir()
    make(tmp_path / "files" / "clip.mp4", *H264)
    out, _ = run_root(
        [node("p", "system.play_media", values={"media": "clip.mp4"})],
        [link("p", "media", "out", "media"), link("p", "heard", "out", "heard")],
        [sock("media", "media"), sock("heard", "bool")],
        tmp_path,
    )
    assert out["media"]["source"] == str(tmp_path / "files" / "clip.mp4")
    assert out["heard"] is False
