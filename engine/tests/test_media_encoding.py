"""Save Media's FFmpeg command (docs/nodes/media/README.md): the encoder chosen, the steps as
filters, and Media as a model fills it. GPU encoders are stood in for, since whether the machine has
one isn't the test's to know."""

import asyncio
import os
import shutil

import pytest
from test_media import fresh_encoders  # noqa: F401  (fixtures)

from jig import agents, default_registry, media, types
from jig.media import encoders, recipes

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg isn't installed"
)


def plan(tmp_path, info=None, steps=(), **kw):
    """Save Media's FFmpeg command for a 160×120 clip with sound, without running it."""
    found = {
        "duration": 10.0,
        "width": 160,
        "height": 120,
        "video_codec": "h264",
        "audio_codec": "aac",
        "pixel_format": "yuv420p",
        "frame_rate": 25.0,
        "sample_rate": 44100,
        **(info or {}),
    }
    recipe = {"source": str(tmp_path / "in.mp4"), "steps": [recipes._step(s) for s in steps]}
    env = {"PATH": os.environ["PATH"]}
    target = tmp_path / kw.pop("file", "out.mp4")
    infos = {recipe["source"]: found}
    return asyncio.run(media.plan(recipe, infos, target, target, env, **kw))


def graph(p):
    """A plan's filter graph."""
    return p.argv[p.argv.index("-filter_complex") + 1]


def gpus(monkeypatch, working):
    """FFmpeg built with every encoder, of which `working` work on this machine."""
    every = {e for hw in media.GPU_ENCODERS.values() for e in hw.values()}
    every |= {e for names in media.CPU_ENCODERS.values() for e in names} | {"aac", "libopus"}

    async def available(ffmpeg, env):
        return every

    async def works(ffmpeg, env, hardware, encoder):
        return encoder in working

    monkeypatch.setattr(encoders, "available", available)
    monkeypatch.setattr(encoders, "works", works)


def test_auto_uses_a_gpu_that_works_and_the_cpu_otherwise(tmp_path, monkeypatch):
    gpus(monkeypatch, {"hevc_vaapi", "h264_nvenc"})
    p = plan(tmp_path, quality=55)
    assert p.video == "h264_nvenc" and p.argv[p.argv.index("-cq") + 1] == "23"
    p = plan(tmp_path, video_codec="hevc")
    assert p.video == "hevc_vaapi"
    assert "-vaapi_device" in p.argv and graph(p) == "[0:V:0]format=nv12,hwupload[v1]"
    assert plan(tmp_path, video_codec="av1").video == "libsvtav1"
    p = plan(tmp_path, hardware="cpu", speed="slowest", quality=100)
    assert p.video == "libx264" and p.argv[p.argv.index("-crf") + 1] == "0"
    assert p.argv[p.argv.index("-preset") + 1] == "slower"
    with pytest.raises(media.MediaError, match="didn't work on this machine"):
        plan(tmp_path, hardware="nvenc", video_codec="hevc")
    with pytest.raises(media.Invalid, match="NVIDIA \\(NVENC\\) has no VP9 encoder"):
        plan(tmp_path, hardware="nvenc", video_codec="vp9")


def test_quality_out_of_its_range_is_refused(tmp_path, monkeypatch):
    # QA-128: Save Media's Quality of -50 was taken without a word.
    gpus(monkeypatch, set())
    for bad in (-50, 101):
        with pytest.raises(media.Invalid, match="Quality is from 0 to 100"):
            plan(tmp_path, quality=bad)


def test_steps_are_ffmpegs_filters_and_trims_its_seek(tmp_path, monkeypatch):
    gpus(monkeypatch, set())
    p = plan(
        tmp_path,
        steps=[
            {"op": "trim", "start": 2, "end": 8},
            {"op": "scale", "width": 0, "height": 61},
            {"op": "trim", "start": 1, "end": 3},
            {"op": "rotate", "angle": -90},
            {"op": "rotate", "angle": 45},
            {"op": "flip", "axis": "xy"},
        ],
        info={"pixel_format": "rgb24"},
    )
    argv = p.argv
    # 3 s to 5 s of the source, sought to rather than filtered.
    assert argv[argv.index("-ss") + 1] == "3.000000" and argv[argv.index("-t") + 1] == "2.000000"
    assert p.duration == 2.0
    assert graph(p) == (
        "[0:V:0]scale=-2:61,transpose=clock,rotate=-0.785398:fillcolor=black,hflip,vflip,"
        "format=yuv420p,crop=trunc(iw/2)*2:trunc(ih/2)*2[v1]"
    )
    assert argv[argv.index("-map") + 1] == "[v1]" and "0:a:0" in argv
    assert argv[-1].startswith("file:") and argv[argv.index("-i") + 1].startswith("file:")
    assert argv[-3:-1] == ["-f", "mp4"] and "+faststart" in argv
    # A GIF gets its own palette and no sound.
    p = plan(tmp_path, file="a.gif")
    assert "palettegen" in graph(p) and "-an" in p.argv
    assert plan(tmp_path, file="a.webm").audio == "libopus"


def test_media_is_a_socket_a_path_links_into_and_a_model_fills(tmp_path):
    assert types.can_convert("string", "media") and types.can_convert("media", "json")
    assert not types.can_convert("media", "string")
    assert agents.fillable("media")
    # Each choice whole, the list with its items, as services that check strictly need.
    schema = agents.param_schema(agents.Param(name="m", socket="m", type="media"))
    assert [c["type"] for c in schema["anyOf"]] == ["object", "string", "array"]
    assert schema["anyOf"][2]["items"]
    reg = default_registry()
    nodes = {d["id"]: d for d in reg.descriptor()["nodes"]}
    assert nodes["media.save"]["side_effects"] and nodes["media.save"]["slow"]
    for t in ("media.info", "media.load", "media.trim", "media.transform"):
        assert not nodes[t].get("side_effects")
    assert not reg.nodes["media.info"].cache and not reg.nodes["media.load"].cache
    assert "ffprobe" in nodes["media.info"]["search"]
    # Save Media's description names every Container, and each is one it can write.
    for ext, label in media.FORMATS:
        assert label in nodes["media.save"]["description"]
        assert ext in media.CONTAINERS or ext in ("file", "source")


def test_media_from_a_model_is_checked(tmp_path):
    base = tmp_path / "files"
    base.mkdir()
    (base / "clip.mp4").write_bytes(b"")
    clip = str(base / "clip.mp4")
    assert media.recipe("clip.mp4", base) == {"source": clip, "steps": []}
    # A recipe written out as JSON text is a recipe, not a path.
    given = '{"source": "clip.mp4", "steps": [{"op": "trim", "start": 0, "end": 1}]}'
    trimmed = media.recipe(given, base)
    assert trimmed == {"source": clip, "steps": [{"op": "trim", "start": 0.0, "end": 1.0}]}
    # So is one wrapped as the tool result that gave it.
    wrapped = {"Media": {"source": "clip.mp4", "steps": [{"op": "trim", "end": 1}]}}
    assert media.recipe(wrapped, base) == trimmed
    assert media.recipe(f'{{"Media": {given}}}', base) == trimmed
    # A list of Media is them joined, as Concatenate, which a model can't call, joins them.
    joined = {"concat": [{"source": clip, "steps": []}, trimmed], "steps": []}
    assert media.recipe(["clip.mp4", wrapped], base) == joined
    assert media.recipe(f'["clip.mp4", {given}]', base) == joined
    with pytest.raises(media.Invalid, match="one at least"):
        media.recipe([], base)
    # A model that names the output rather than giving its value is told so.
    with pytest.raises(media.Invalid, match="'Media' is the output's name"):
        media.recipe("Media", base)
    # One that writes the Media to join as text is told to give a list.
    for text in ("clip.mp4,clip.mp4", f"[{clip}, clip.mp4]"):
        with pytest.raises(
            media.Invalid, match=r"give a list of them, \[\".*clip.mp4\", \"clip.mp4\"\]"
        ):
            media.recipe(text, base)
    # A source that isn't there is an error at once, so Trim doesn't pass it along; a relative
    # path starting with the files folder's name is told to leave it off.
    with pytest.raises(media.Invalid, match="no folder .*, so give 'clip.mp4'"):
        media.recipe("files/clip.mp4", base)
    with pytest.raises(media.Invalid, match="no file") as e:
        media.recipe({"source": "gone.mp4"}, base)
    assert "give" not in str(e.value)
    with pytest.raises(media.Invalid, match="is a folder"):
        media.recipe(str(tmp_path), base)
    # What a recipe or a step doesn't take is refused, saying what it does, rather than left
    # out: a fade a model retyped as {"fade": {…}} would otherwise fade nothing.
    retyped = {"source": "clip.mp4", "steps": [{"op": "fade", "fade": {"in": 1, "out": 0.5}}]}
    with pytest.raises(media.Invalid, match="fade step has 'fade', .* it takes in, out"):
        media.recipe(retyped, base)
    with pytest.raises(media.Invalid, match="mute step has 'out', .* it takes nothing else"):
        media.recipe({"source": "clip.mp4", "steps": [{"op": "mute", "out": 1}]}, base)
    with pytest.raises(media.Invalid, match="Media has 'stepspeed'"):
        media.recipe({"source": "clip.mp4", "steps": [], "stepspeed": {"factor": 2}}, base)
