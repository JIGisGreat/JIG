"""Speak Text (docs/ai/models/sound-and-3d.md#speaking): Phonon's file in `speech_models/` told from
its header, its numbers spelled out as they're said, and Load Speech Model and Speak Text on a
stand-in for PyTorch's worker (`image_worker.py`), each voice downloaded from a stand-in hub the
first time and checked against its pinned SHA-256, and the speech kept in the cache until nothing
names it. The real worker is tried against by hand, as Transcribe Audio is."""

from __future__ import annotations

import asyncio
import hashlib
import os
import time
from pathlib import Path

import pytest
from helpers import OUT, group, hub_files, link, node, sock, workflow
from image_worker import HEADERS, asked
from test_demand import GB, gpu
from test_files import SETTINGS
from test_image_files import describe
from test_speech_models import _speech_ops

from jig import media
from jig.calls import NodeError
from jig.compiler import compile_workflow
from jig.executor import Executor, RunEnv
from jig.operations import Invalid, Unavailable
from jig.registry import default_registry
from jig.runtimes.pytorch import voices
from jig.runtimes.pytorch.serving.spoken import cardinal, ordinal, spoken

PHONON = HEADERS["phonon"]
VOICE = b"a voice's embedding"
EASTON = voices.IDS["easton"]


@pytest.mark.parametrize(
    ("tensors", "family"),
    [
        (PHONON, "Phonon 31M"),
        (PHONON | {"flow_lm.transformer.layers.7.linear1.weight": ("BF16", [2048, 512])}, "Phonon"),
    ],
)
def test_phonon_is_told_from_its_header(tensors, family):
    shape = describe(tensors)
    assert (shape["kind"], shape["family"]) == ("speech_models", family)


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("I have 42 apples.", "I have forty-two apples."),
        ("It cost $3.50, or $1.", "It cost three dollars and fifty cents, or one dollar."),
        ("£2 and €12.01", "two pounds and twelve euros and one cent"),
        ("$5 million", "five million dollars"),
        ("12.5% more, 50% off", "twelve point five percent more, fifty percent off"),
        ("March 3rd, 2026 at 3:05", "March third, twenty twenty-six at three oh five"),
        ("In 1984, 1900, 2005", "In nineteen eighty-four, nineteen hundred, two thousand five"),
        ("At 10:00 it was -7", "At ten o'clock it was minus seven"),
        ("1,234,567", "one million two hundred thirty-four thousand five hundred sixty-seven"),
        ("an mp3 on A4 & more", "an mp three on A four and more"),
    ],
)  # fmt: skip
def test_numbers_are_spelled_out_as_theyre_said(text, said):
    assert spoken(text) == said


def test_cardinals_and_ordinals():
    assert cardinal(0) == "zero"
    assert cardinal(1_000_001) == "one million one"
    assert cardinal(10**16) == " ".join(["one", *["zero"] * 16])
    assert [ordinal(n) for n in (1, 2, 3, 5, 12, 20, 21, 100)] == [
        "first", "second", "third", "fifth", "twelfth", "twentieth", "twenty-first",
        "one hundredth",
    ]  # fmt: skip


# ── The node ────────────────────────────────────────────────────────────────


def _hub(monkeypatch, body: bytes = VOICE, fails: bool = False) -> list[str]:
    """A stand-in for the hub's voice files, giving `body`, pinned as Easton's; the addresses
    asked for."""
    monkeypatch.setitem(voices.SHA256, EASTON, hashlib.sha256(VOICE).hexdigest())
    return hub_files(monkeypatch, lambda url: body, fails)


def _run(tmp_path, ops, text, seed=0, loaded=True):
    """Speak Text run on `text`, its model from Load Speech Model, or unlinked (`loaded=False`)."""
    nodes = [node("say", "media.speak_text", values={"text": text, "seed": seed})]
    links = []
    if loaded:
        nodes.append(
            node("model", "media.load_speech_model", values={"file": "phonon.safetensors"})
        )
        links.append(link("model", "speech_model", "say", "speech_model"))
    outputs = {"media": "media", "seconds": "float"}
    links += [link("say", o, "out", o) for o in outputs]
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
        await ops.pytorch.stop()
        return out, said

    return asyncio.run(go())


def test_text_is_spoken_through_the_nodes(tmp_path, monkeypatch):
    ops = _speech_ops(tmp_path, monkeypatch, {"speech_models/phonon.safetensors": 1000})
    gpu(monkeypatch, 8 * GB)
    hub = _hub(monkeypatch)
    out, said = _run(tmp_path, ops, "Hello there. This is JIG speaking.")
    # A tenth of a second a word, kept in the cache as Media that Save Media can read.
    assert out["seconds"] == 0.6
    path = Path(out["media"])
    assert path.parent == ops.paths.cache / "spoken" and path.suffix == ".wav"
    assert media.recipe(out["media"], ops.paths.files)["source"] == str(path)
    body = next(b for p, b in said if p == "/speak")
    assert body["model"] == "speech_models/phonon.safetensors"
    assert body["text"] == "Hello there. This is JIG speaking."
    assert body["seed"] > 0
    assert Path(body["voice"]) == ops.paths.cache / "voices" / f"{EASTON}.safetensors"
    assert Path(body["voice"]).read_bytes() == VOICE
    assert hub == [
        f"https://huggingface.co/{voices.REPO}/resolve/{voices.REVISION}/voices/{EASTON}.safetensors"
    ]
    assert not list(ops.paths.tmp.glob("speak-*"))
    # Downloaded once.
    out, said = _run(tmp_path, ops, "Again.", seed=7)
    assert len(hub) == 1
    assert next(b for p, b in said if p == "/speak")["seed"] == 7


def test_speak_text_refuses_what_isnt_its(tmp_path, monkeypatch):
    files = {"speech_models/phonon.safetensors": 1000, "speech_models/w.safetensors": 1000}
    ops = _speech_ops(tmp_path, monkeypatch, files, None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])

    async def go():
        phonon = await ops.speech_model("phonon.safetensors")
        assert phonon["family"] == "Phonon 31M"
        whisper = await ops.speech_model("w.safetensors")
        with pytest.raises(Invalid, match="w.safetensors is Whisper, which transcribes"):
            await ops.speak_text(whisper, "Hello")
        with pytest.raises(Invalid, match="phonon.safetensors is Phonon, which speaks"):
            await ops.transcribe_audio(phonon, "tone.wav")
        with pytest.raises(Invalid, match="There's no text to speak"):
            await ops.speak_text(phonon, "  ")
        with pytest.raises(Invalid, match="Voice is one of Phonon's"):
            await ops.speak_text(phonon, "Hello", "hal")
        with pytest.raises(Invalid, match="Seed is 0"):
            await ops.speak_text(phonon, "Hello", seed=-1)
        await ops.pytorch.stop()

    asyncio.run(go())


@pytest.mark.parametrize(
    ("body", "fails", "error"),
    [
        (b"something else", False, "downloaded isn't the one JIG pins"),
        (VOICE, True, "couldn't be downloaded: the hub can't be reached"),
    ],
)
def test_a_voice_that_cant_be_had_is_said(tmp_path, monkeypatch, body, fails, error):
    ops = _speech_ops(tmp_path, monkeypatch, {"speech_models/phonon.safetensors": 1000}, None)
    _hub(monkeypatch, body, fails)

    async def go():
        phonon = await ops.speech_model("phonon.safetensors")
        with pytest.raises(Unavailable, match=f"The voice Easton \\(US, male\\) {error}"):
            await ops.speak_text(phonon, "Hello")

    asyncio.run(go())
    assert not list((ops.paths.cache / "voices").glob("*"))


def test_reading_aloud_speaks_by_the_default_voice_model(tmp_path, monkeypatch):
    files = {"speech_models/phonon.safetensors": 1000, "speech_models/w.safetensors": 1000}
    ops = _speech_ops(tmp_path, monkeypatch, files, None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    _hub(monkeypatch)

    async def go():
        with pytest.raises(Invalid, match="no default voice model"):
            await ops.read_aloud("Hello")
        ops.set_default_model("voice", "w.safetensors")
        with pytest.raises(Invalid, match="w.safetensors is Whisper, which transcribes"):
            await ops.read_aloud("Hello")
        assert ops.set_default_model("voice", "phonon.safetensors")["voice"] == "phonon.safetensors"
        done = await ops.read_aloud("Hello there.")
        with pytest.raises(Invalid, match="Voice is one of Phonon's"):
            await ops.read_aloud("Hello", "hal")
        said = await asked(ops)
        await ops.pytorch.stop()
        return done, said

    done, said = asyncio.run(go())
    assert Path(done["media"]).parent == ops.paths.cache / "spoken"
    body = next(b for p, b in said if p == "/speak")
    assert body["text"] == "Hello there."
    assert Path(body["voice"]).name == f"{EASTON}.safetensors"


def test_speak_text_unlinked_speaks_by_the_default_voice_model(tmp_path, monkeypatch):
    ops = _speech_ops(tmp_path, monkeypatch, {"speech_models/phonon.safetensors": 1000}, None)
    gpu(monkeypatch, 8 * GB)
    _hub(monkeypatch)
    with pytest.raises(NodeError, match="no default voice model"):
        _run(tmp_path, ops, "Nothing linked.", loaded=False)
    ops.set_default_model("voice", "phonon.safetensors")
    out, said = _run(tmp_path, ops, "Nothing linked.", loaded=False)
    assert out["seconds"] == 0.2
    assert next(b for p, b in said if p == "/speak")["model"] == "speech_models/phonon.safetensors"


def test_speech_nothing_names_is_swept_after_an_hour(tmp_path, monkeypatch):
    ops = _speech_ops(tmp_path, monkeypatch, {})
    kept = ops.spoken.put(b"RIFF speech", "audio/wav")
    assert kept.parent.name == "spoken"
    old = time.time() - 2 * 60 * 60
    os.utime(kept, (old, old))
    assert asyncio.run(ops.sweep_spoken()) == 1
    assert not kept.exists()
