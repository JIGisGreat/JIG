"""Generate Music (docs/ai/models/sound-and-3d.md#making-music): ACE-Step 1.5's three files told
from their headers, and Load Music Model and Generate Music on a stand-in for PyTorch's worker
(`image_worker.py`), each part readied in turn and the music kept in the cache until nothing
names it. The real worker is tried by hand, against ACE-Step's own files."""

from __future__ import annotations

import asyncio
import hashlib
import json
import wave
from pathlib import Path

import pytest
from helpers import OUT, group, hub_files, link, node, sock, workflow
from image_worker import HEADERS, asked
from test_demand import GB, gpu
from test_files import SETTINGS
from test_image_files import describe
from test_speech_models import _speech_ops

from jig import media
from jig.compiler import compile_workflow
from jig.executor import Executor, RunEnv
from jig.operations import Invalid, Unavailable
from jig.operations.music import LANGUAGE_OPTIONS, SUNG
from jig.registry import default_registry
from jig.runtimes.pytorch import music_parts

FILES = {
    "music_models/acestep-v15-turbo/model.safetensors": 1000,
    "text_encoders/ace-qwen3-embedding.safetensors": 1000,
    "vae/ace-vae.safetensors": 1000,
}
SILENCE = b"silence's latent"
LOADED = {
    "model": "acestep-v15-turbo/model.safetensors",
    "text_encoder": "ace-qwen3-embedding.safetensors",
    "vae": "ace-vae.safetensors",
}


@pytest.mark.parametrize(
    ("tensors", "kind", "family"),
    [
        (HEADERS["music_models"], "music_models", "ACE-Step 1.5"),
        (HEADERS["ace_text_encoders"], "text_encoders", "Qwen3 0.6B"),
        (HEADERS["ace_vae"], "vae", "ACE-Step 1.5"),
        # Stable Audio's VAE is Oobleck too, upsampling by eight first.
        (
            HEADERS["ace_vae"] | {"decoder.block.0.conv_t1.weight_v": ("F32", [2048, 1024, 16])},
            "vae",
            "Oobleck",
        ),
    ],
)
def test_ace_steps_files_are_told_from_their_headers(tensors, kind, family):
    shape = describe(tensors)
    assert (shape["kind"], shape["family"]) == (kind, family)


def _hub(monkeypatch, body: bytes = SILENCE, fails: bool = False) -> list[str]:
    """A stand-in for the hub's silence latent, giving `body`, pinned as ACE-Step's; the
    addresses asked for."""
    monkeypatch.setattr(music_parts, "SILENCE_SHA256", hashlib.sha256(SILENCE).hexdigest())
    return hub_files(monkeypatch, lambda url: body, fails)


def _run(tmp_path, ops, values):
    nodes = [
        node("model", "media.load_music_model", values=LOADED),
        node("make", "media.generate_music", values=values),
    ]
    outputs = {"media": "media", "seconds": "float"}
    links = [link("model", "music_model", "make", "music_model")]
    links += [link("make", o, "out", o) for o in outputs]
    plan = compile_workflow(
        workflow(
            {"root": group([*nodes, OUT], links, outputs=[sock(o, t) for o, t in outputs.items()])}
        ),
        default_registry(),
    )
    assert plan.ok, plan.issues
    events = []

    async def go():
        env = RunEnv(files=ops.paths.files, settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops)
        out = await Executor(plan, events.append, None, env).run()
        said = await asked(ops)
        await ops.pytorch.stop()
        return out, said

    out, said = asyncio.run(go())
    return out, said, events


def test_music_is_made_through_the_nodes(tmp_path, monkeypatch):
    ops = _speech_ops(tmp_path, monkeypatch, FILES)
    gpu(monkeypatch, 8 * GB)
    hub = _hub(monkeypatch)
    values = {"caption": "  A warm folk song  ", "duration": 12.5, "bpm": 96, "key": "F# minor"}
    out, said, events = _run(tmp_path, ops, values)
    # Its sound kept in the cache as Media that Save Media reads.
    assert out["seconds"] == 12.5
    path = Path(out["media"])
    assert path.parent == ops.paths.cache / "music" and path.suffix == ".wav"
    with wave.open(str(path)) as w:
        assert (w.getnchannels(), w.getframerate()) == (2, 48000)
    assert media.recipe(out["media"], ops.paths.files)["source"] == str(path)
    # Each step on its own part, readied on the GPU in turn.
    steps = [(p, b) for p, b in said if p.startswith("/music")]
    assert [p for p, _ in steps] == ["/music_prompt", "/music", "/music_decode"]
    prompt, made, heard = (b for _, b in steps)
    assert prompt["encoder"] == "text_encoders/ace-qwen3-embedding.safetensors"
    assert {k: prompt[k] for k in ("caption", "lyrics", "language", "bpm", "key")} == {
        "caption": "A warm folk song",
        "lyrics": "[Instrumental]",  # none is an instrumental, as ACE-Step has it
        "language": "unknown",
        "bpm": 96,
        "key": "F# minor",
    }
    assert made["model"] == "music_models/acestep-v15-turbo/model.safetensors"
    assert made["seed"] > 0 and made["steps"] == 8 and made["seconds"] == 12.5
    assert Path(made["prompt"]).parent == ops.paths.cache / "tensors"
    assert heard["vae"] == "vae/ace-vae.safetensors" and heard["seconds"] == 12.5
    assert json.loads(Path(heard["latent"]).read_bytes())[0] == made["seed"]
    # Its silence latent downloaded from the hub, pinned, and read by the worker.
    assert Path(made["silence"]) == ops.paths.cache / "ace-step" / "silence_latent.pt"
    assert json.loads(Path(heard["latent"]).read_bytes())[3] == SILENCE.decode()
    assert hub == [
        f"https://huggingface.co/{music_parts.REPO}/resolve/{music_parts.REVISION}/"
        "acestep-v15-turbo/silence_latent.pt"
    ]
    assert not list(ops.paths.tmp.glob("music-*"))
    # Its progress: eight steps making it, then decoding it.
    shown = [e for e in events if e.get("type") == "node_progress"]
    assert shown[-1]["message"] == "Decoding 2 of 2" and shown[-1]["fraction"] == 1.0
    # The same seed asks for the same music, and lyrics are sung in their language.
    values |= {"seed": 7, "lyrics": "[Verse]\nHello", "language": "en"}
    _, said, _ = _run(tmp_path, ops, values)
    asked_for = {p: b for p, b in said if p.startswith("/music")}
    assert asked_for["/music"]["seed"] == 7
    assert asked_for["/music_prompt"]["lyrics"] == "[Verse]\nHello"
    assert asked_for["/music_prompt"]["language"] == "en"
    assert len(hub) == 1  # downloaded once


@pytest.mark.parametrize(
    ("body", "fails", "error"),
    [
        (b"something else", False, "downloaded isn't the one JIG pins"),
        (SILENCE, True, "couldn't be downloaded: the hub can't be reached"),
    ],
)
def test_a_silence_latent_that_cant_be_had_is_said(tmp_path, monkeypatch, body, fails, error):
    ops = _speech_ops(tmp_path, monkeypatch, FILES, None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    _hub(monkeypatch, body, fails)

    async def go():
        model = await ops.music_model(**LOADED)
        with pytest.raises(Unavailable, match=f"ACE-Step's silence latent {error}"):
            await ops.generate_music(model, "A song")
        await ops.pytorch.stop()

    asyncio.run(go())
    assert not list((ops.paths.cache / "ace-step").glob("*"))


def test_load_music_model_takes_ace_steps_own_files(tmp_path, monkeypatch):
    files = FILES | {"text_encoders/q.safetensors": 1000, "vae/ae.safetensors": 1000}
    ops = _speech_ops(tmp_path, monkeypatch, files, None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])

    async def go():
        model = await ops.music_model(**LOADED)
        assert [model[k]["family"] for k in ("model", "text_encoder", "vae")] == [
            "ACE-Step 1.5", "Qwen3 0.6B", "ACE-Step 1.5",
        ]  # fmt: skip
        with pytest.raises(Invalid, match="q.safetensors is Qwen3 4B: ACE-Step 1.5 takes Qwen3"):
            await ops.music_model(LOADED["model"], "q.safetensors", LOADED["vae"])
        with pytest.raises(Invalid, match="ae.safetensors is Flux.1: ACE-Step 1.5 takes ACE"):
            await ops.music_model(LOADED["model"], LOADED["text_encoder"], "ae.safetensors")
        with pytest.raises(Invalid, match="link one from Load Music Model"):
            await ops.generate_music({"model": {}}, "A song")
        for kwargs, error in (
            ({"caption": " "}, "Describe the music in Caption"),
            ({"seconds": 5}, "Duration is 10 to 600 seconds"),
            ({"bpm": 20}, "BPM is 0 \\(any\\) or 30 to 300"),
            ({"key": "H major"}, "Key is a note and major or minor"),
            ({"language": "klingon"}, "Language is unknown or one of ACE-Step's codes"),
            ({"seed": -1}, "Seed is 0"),
            ({"seed": 2**64}, "Seed is 0 \\(random\\) to 18,446,744,073,709,551,615"),
            ({"lyrics": "la " * 2000}, "Lyrics are at most 4,096 characters"),
        ):
            with pytest.raises(Invalid, match=error):
                await ops.generate_music(model, **({"caption": "A song"} | kwargs))
        await ops.pytorch.stop()

    asyncio.run(go())


def test_every_language_ace_step_sings_is_offered():
    offered = [o[0] for o in LANGUAGE_OPTIONS]
    assert sorted(offered[1:]) == sorted(SUNG) and offered[0] == "unknown"
