"""Speech models (docs/ai/models/sound-and-3d.md#transcribing): Whisper's files in `speech_models/`,
as Hugging Face's repositories save them, told apart by their width and layers and listed; and Load
Speech Model and Transcribe Audio run on a stand-in for PyTorch's worker (`image_worker.py`), the
sound made a 16 kHz mono WAV by real FFmpeg first. The real worker is tried against by hand, as
Upscale Image is."""

from __future__ import annotations

import asyncio
import datetime
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from helpers import OUT, group, link, make_ops, node, sock, workflow
from image_worker import HEADERS, asked, parts
from test_demand import GB, gpu
from test_files import SETTINGS
from test_image_files import describe, make_safetensors, put

from jig import media
from jig.compiler import compile_workflow
from jig.context import HELD
from jig.executor import Executor, RunEnv
from jig.operations import Invalid
from jig.registry import default_registry

TINY = HEADERS["speech_models"]
# Large v3 Turbo's, without transformers' `model.` before its names: 32 layers heard, 4 written,
# and large-v3's vocabulary of 100 languages.
TURBO = {
    "encoder.conv1.weight": ("F16", [1280, 128, 3]),
    "encoder.layers.31.fc1.weight": ("F16", [5120, 1280]),
    "decoder.layers.3.fc1.weight": ("F16", [5120, 1280]),
    "decoder.embed_tokens.weight": ("F16", [51866, 1280]),
}
LARGE_V3 = TURBO | {"decoder.layers.31.fc1.weight": ("F16", [5120, 1280])}
# base.en's: an English-only vocabulary, which JIG doesn't have.
BASE_EN = {
    "model.encoder.conv1.weight": ("F32", [512, 80, 3]),
    "model.encoder.layers.5.fc1.weight": ("F32", [2048, 512]),
    "model.decoder.layers.5.fc1.weight": ("F32", [2048, 512]),
    "model.decoder.embed_tokens.weight": ("F32", [51864, 512]),
}
# A Whisper of a size none of OpenAI's are.
ODD = TINY | {"model.decoder.layers.6.fc1.weight": ("F32", [1536, 384])}

FFMPEG = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg isn't installed"
)


@pytest.mark.parametrize(
    ("tensors", "family"),
    [
        (TINY, "Whisper Tiny"),
        (TURBO, "Whisper Large v3 Turbo"),
        (LARGE_V3, "Whisper Large v3"),
        (BASE_EN, "Whisper Base (English only)"),
        (ODD, "Whisper"),
    ],
)
def test_a_speech_model_is_told_from_its_header(tensors, family):
    shape = describe(tensors)
    assert (shape["kind"], shape["family"]) == ("speech_models", family)


def test_speech_models_are_listed_and_imported(tmp_path):
    ops = make_ops(tmp_path)
    put(tmp_path, "speech_models/whisper-large-v3-turbo.safetensors", TURBO)
    listed = {m["name"]: m for m in asyncio.run(ops.local_models())["images"]}
    assert listed["speech_models/whisper-large-v3-turbo.safetensors"]["family"] == (
        "Whisper Large v3 Turbo"
    )
    files_folder = Path(ops.path("."))
    files_folder.mkdir(parents=True, exist_ok=True)
    (files_folder / "tiny.safetensors").write_bytes(make_safetensors(TINY, data=64))
    got = asyncio.run(ops.import_model("tiny.safetensors"))
    assert got["value"] == "jig:speech_models/tiny.safetensors"


# ── The nodes ───────────────────────────────────────────────────────────────


def _sound(path: Path, seconds: float, video: bool = False) -> Path:
    """A tone, stereo at 44.1 kHz, or a test pattern with no sound."""
    source = (
        f"testsrc=size=64x48:rate=25:duration={seconds}"
        if video
        else f"sine=frequency=440:duration={seconds}:sample_rate=44100"
    )
    args = ["-c:v", "libx264", "-pix_fmt", "yuv420p"] if video else ["-ac", "2"]
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", source, *args, str(path)],
        check=True,
    )
    return path


def _speech_ops(tmp_path, monkeypatch, files, card: str | None = "GPU"):
    ops = parts(tmp_path, monkeypatch, files, card)
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home")}
    monkeypatch.setattr(ops, "_program_env", lambda: env)
    return ops


def _run(tmp_path, ops, sound, language="auto"):
    nodes = [
        node("model", "media.load_speech_model", values={"file": "w.safetensors"}),
        node("hear", "media.transcribe_audio", values={"media": sound, "language": language}),
    ]
    outputs = {"text": "string", "segments": "json", "language": "string"}
    links = [link("model", "speech_model", "hear", "speech_model")]
    links += [link("hear", o, "out", o) for o in outputs]
    plan = compile_workflow(
        workflow(
            {"root": group([*nodes, OUT], links, outputs=[sock(o, t) for o, t in outputs.items()])}
        ),
        default_registry(),
    )
    assert plan.ok, plan.issues

    async def go():
        env = RunEnv(files=ops.paths.files, settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops)
        out = await Executor(plan, lambda e: None, None, env).run()
        said = await asked(ops)
        loaded = dict(ops.pytorch.worker.parts)
        await ops.pytorch.stop()
        return out, said, loaded

    return asyncio.run(go())


@FFMPEG
def test_media_is_heard_through_the_nodes(tmp_path, monkeypatch):
    ops = _speech_ops(tmp_path, monkeypatch, {"speech_models/w.safetensors": 1000})
    gpu(monkeypatch, 8 * GB)
    ops.paths.files.mkdir(parents=True, exist_ok=True)
    _sound(ops.paths.files / "tone.wav", 3)
    out, said, loaded = _run(tmp_path, ops, "tone.wav")
    # Made 16 kHz mono, and its language told by the worker.
    assert out["text"] == "3.0 s at 16000 Hz, 1 channel"
    assert out["language"] == "fr"
    assert out["segments"][2] == {"start": 2.0, "end": 3.0, "text": "second 2"}
    body = next(b for p, b in said if p == "/transcribe")
    assert body["model"] == "speech_models/w.safetensors"
    assert body["language"] == ""
    assert loaded["speech_models/w.safetensors"]["device"] == "gpu"
    assert not list(ops.paths.tmp.glob("speech-*"))


@FFMPEG
def test_media_after_its_steps_is_heard_in_the_language_given(tmp_path, monkeypatch):
    ops = _speech_ops(tmp_path, monkeypatch, {"speech_models/w.safetensors": 1000}, None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    ops.paths.files.mkdir(parents=True, exist_ok=True)
    _sound(ops.paths.files / "tone.wav", 4)
    trimmed = media.with_step(media.recipe("tone.wav", ops.paths.files), media.trim(1, 3))
    out, said, _ = _run(tmp_path, ops, trimmed, "de")
    assert out["text"] == "2.0 s at 16000 Hz, 1 channel"
    assert out["language"] == "de"
    assert next(b for p, b in said if p == "/transcribe")["language"] == "de"


@FFMPEG
def test_transcribe_audio_refuses_what_isnt_its(tmp_path, monkeypatch):
    files = {"speech_models/w.safetensors": 1000, "depth_models/d.safetensors": 1000}
    ops = _speech_ops(tmp_path, monkeypatch, files, None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    ops.paths.files.mkdir(parents=True, exist_ok=True)
    _sound(ops.paths.files / "tone.wav", 1)
    _sound(ops.paths.files / "silent.mp4", 1, video=True)

    async def go():
        model = await ops.speech_model("w.safetensors")
        assert model == {"file": "speech_models/w.safetensors",
                         "family": "Whisper Tiny", "weight": "stored"}  # fmt: skip
        depth = await ops.depth_model("d.safetensors")
        with pytest.raises(Invalid, match="d.safetensors isn't a speech model"):
            await ops.transcribe_audio(depth, "tone.wav")
        with pytest.raises(Invalid, match="link one from Load Speech Model"):
            await ops.transcribe_audio("nope", "tone.wav")
        with pytest.raises(Invalid, match="Language is auto or one of Whisper's codes"):
            await ops.transcribe_audio(model, "tone.wav", "klingon")
        with pytest.raises(Invalid, match="silent.mp4 has no sound to transcribe"):
            await ops.transcribe_audio(model, "silent.mp4")
        await ops.pytorch.stop()

    asyncio.run(go())
    assert not list(ops.paths.tmp.glob("speech-*"))


# ── Dictation (docs/editors/chat/composer.md#dictation) ───────────────────────────────


@FFMPEG
def test_dictation_is_heard_by_the_default_speech_model(tmp_path, monkeypatch):
    ops = _speech_ops(tmp_path, monkeypatch, {"speech_models/w.safetensors": 1000}, None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    recording = _sound(tmp_path / "said.wav", 2).read_bytes()

    # The clock held, so both notes are made in one minute however long the first takes.
    class Held(datetime.datetime):
        @classmethod
        def now(cls, tz: datetime.tzinfo | None = None) -> Held:
            return cls(2026, 11, 23, 14, 5)

    monkeypatch.setattr("jig.operations.speech.datetime", SimpleNamespace(datetime=Held))

    async def go():
        with pytest.raises(Invalid, match="no default speech model"):
            await ops.dictate(recording)
        assert ops.set_default_model("speech", "w.safetensors")["speech"] == "w.safetensors"
        with pytest.raises(Invalid, match="The recording is empty"):
            await ops.dictate(b"")
        heard = await ops.dictate(recording, "de")
        body = next(b for p, b in await asked(ops) if p == "/transcribe")
        await ops.pytorch.stop()
        return heard, body

    heard, body = asyncio.run(go())
    assert heard == {"text": "2.0 s at 16000 Hz, 1 channel", "language": "de"}
    assert body["model"] == "speech_models/w.safetensors"
    assert not list(ops.paths.tmp.glob("dictation-*"))
    assert not list(ops.paths.tmp.glob("speech-*"))


# ── Voice notes (docs/editors/file-browser/previews.md#voice-notes) ───────────────────


@FFMPEG
def test_a_voice_note_is_saved_with_its_transcript_beside_it(tmp_path, monkeypatch):
    ops = _speech_ops(tmp_path, monkeypatch, {"speech_models/w.safetensors": 1000}, None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    recording = _sound(tmp_path / "said.wav", 2).read_bytes()

    # The clock held, so both notes are made in one minute however long the first takes.
    class Held(datetime.datetime):
        @classmethod
        def now(cls, tz: datetime.tzinfo | None = None) -> Held:
            return cls(2026, 11, 23, 14, 5)

    monkeypatch.setattr("jig.operations.speech.datetime", SimpleNamespace(datetime=Held))

    async def go():
        with pytest.raises(Invalid, match="no default speech model"):
            await ops.save_voice_note(recording, "notes")
        ops.set_default_model("speech", "w.safetensors")
        with pytest.raises(Invalid, match="The recording is empty"):
            await ops.save_voice_note(b"", "notes")
        first = await ops.save_voice_note(recording, "notes")
        second = await ops.save_voice_note(recording, "notes")
        # With an API token too: its recording is JIG's own scratch file, read for it, though
        # the token reaches nothing else in the cache.
        held = HELD.set("token")
        try:
            third = await ops.save_voice_note(recording, "notes")
            stray = ops.paths.tmp / "stray.wav"
            stray.write_bytes(recording)
            with pytest.raises(Invalid, match="only the user"):
                await ops.save_media(str(stray), "notes", "stray.m4a", container="m4a")
        finally:
            HELD.reset(held)
        assert Path(third["sound"]).name == "Voice note 2026-11-23 14.05 3.m4a"
        await ops.pytorch.stop()
        return first, second

    first, second = asyncio.run(go())
    sound, words = Path(first["sound"]), Path(first["transcript"])
    assert sound.parent == ops.paths.files / "notes" and sound.suffix == ".m4a"
    assert sound.stem == "Voice note 2026-11-23 14.05" and words == sound.with_suffix(".txt")
    # The sound saved is what's heard: 16 kHz mono once FFmpeg has made it so.
    assert first["text"] == "2.0 s at 16000 Hz, 1 channel"
    assert words.read_text() == first["text"] + "\n"
    # A second in the same minute is numbered, both its files.
    assert Path(second["sound"]).name == f"{sound.stem} 2.m4a"
    assert Path(second["transcript"]).name == f"{sound.stem} 2.txt"
    assert not list(ops.paths.tmp.glob("note-*"))
