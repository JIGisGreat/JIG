"""Consent for a real person's likeness (docs/architecture/safeguards/generated-media.md#consent):
a picture used to keep who's in it asks first, once the node's own checks pass, once per picture,
one question for runs that ask about it at once, answered Go On or Stop alone."""

from __future__ import annotations

import asyncio

import pytest
from helpers import OUT, group, link, sock, workflow
from image_worker import parts
from PIL import Image
from test_files import SETTINGS
from test_video_generation import FILES as WAN_FILES
from test_video_generation import GRAPH as VIDEO
from test_video_generation import LINKS as VIDEO_LINKS
from test_wan_vace import FILES as VACE_FILES
from test_wan_vace import GRAPH as VACE
from test_wan_vace import LINKS as VACE_LINKS
from test_wan_vace import _pictures

from jig.compiler import compile_workflow
from jig.executor import Executor, NodeError, RunEnv
from jig.operations import Invalid
from jig.registry import default_registry


def _run(tmp_path, ops, nodes, links, outputs):
    plan = compile_workflow(
        workflow({"root": group([*nodes, OUT], links, outputs=outputs)}), default_registry()
    )
    assert plan.ok, plan.issues
    env = RunEnv(files=tmp_path / "files", settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops)
    return Executor(plan, lambda e: None, None, env).run()


def _video_from(tmp_path, ops, picture: str, vae: bool = True):
    """Empty Video Latent's Start Image run to its latent, with its VAE linked or not."""
    changed = {
        "dm": {"file": "wan22.safetensors"},
        "vae": {"file": "wan22_vae.safetensors"},
        "empty": {"start_image": picture},
    }
    nodes = [{**n, "values": {**n.get("values", {}), **changed.get(n["id"], {})}} for n in VIDEO]
    links = [*VIDEO_LINKS, *([link("vae", "vae", "empty", "vae")] if vae else [])]
    return _run(tmp_path, ops, nodes, links, [sock("latent", "latent")])


def _waiting(ops):
    return [a for a in ops.approvals.values() if a.answer and not a.answer.done()]


async def _asked(ops):
    for _ in range(500):
        if waiting := _waiting(ops):
            return waiting[0]
        await asyncio.sleep(0.01)
    raise AssertionError("nothing was asked")


def _video_ops(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, WAN_FILES, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    (tmp_path / "files").mkdir()
    Image.new("RGB", (100, 40), (200, 90, 30)).save(tmp_path / "files/start.png")
    Image.new("RGB", (100, 40), (0, 90, 30)).save(tmp_path / "files/other.png")
    return ops


def test_a_start_image_asks_whether_the_person_agreed_once_per_picture(tmp_path, monkeypatch):
    ops = _video_ops(tmp_path, monkeypatch)

    async def go():
        running = asyncio.create_task(_video_from(tmp_path, ops, "start.png"))
        a = await _asked(ops)
        info = a.info()
        assert info["tool"]["kind"] == "consent" and info["can_always"] is False
        assert info["consent"]["use"] == "start"
        # A file's picture is sent as the reference the card shows it by.
        assert info["consent"]["picture"].startswith("image:")
        assert ops.image_file(info["consent"]["picture"]).is_file()
        # Consent is given for the picture, or not: never for a chat, nor always.
        for answer in ("chat", "always"):
            with pytest.raises(Invalid, match="consent is given"):
                ops.answer_approval(a.id, answer)
        ops.answer_approval(a.id, "once")
        assert (await running)["latent"]["frames"] == 9
        # The same picture again isn't asked about.
        before = len(ops.approvals)
        await _video_from(tmp_path, ops, "start.png")
        assert len(ops.approvals) == before
        # Another is, and Stop fails the node, nothing made of it.
        running = asyncio.create_task(_video_from(tmp_path, ops, "other.png"))
        ops.answer_approval((await _asked(ops)).id, "deny")
        with pytest.raises(NodeError, match="agreed"):
            await running
        await ops.pytorch.stop()

    asyncio.run(go())


def test_runs_asking_about_one_picture_at_once_share_the_question(tmp_path, monkeypatch):
    ops = _video_ops(tmp_path, monkeypatch)

    async def go():
        runs = [asyncio.create_task(_video_from(tmp_path, ops, "start.png")) for _ in range(3)]
        a = await _asked(ops)
        await asyncio.sleep(0.2)  # the others reach the question too
        assert len(_waiting(ops)) == 1
        ops.answer_approval(a.id, "once")
        done = await asyncio.gather(*runs)
        assert all(d["latent"]["frames"] == 9 for d in done)
        assert len(ops.approvals) <= 1
        await ops.pytorch.stop()

    asyncio.run(go())


def test_the_nodes_own_checks_come_before_the_question(tmp_path, monkeypatch):
    ops = _video_ops(tmp_path, monkeypatch)

    async def go():
        # Start Image with no VAE fails as it would, nobody asked.
        with pytest.raises(NodeError, match="needs a VAE"):
            await _video_from(tmp_path, ops, "start.png", vae=False)
        assert not ops.approvals
        await ops.pytorch.stop()

    asyncio.run(go())


def _vace(tmp_path, ops, vae_file="wan_vae.safetensors"):
    nodes = [{**n, "values": {**n.get("values", {}), "file": vae_file}} if n["id"] == "vae" else n
             for n in VACE]  # fmt: skip
    outputs = [sock("frames", "image"), sock("latent", "latent"), sock("positive", "conditioning")]
    return _run(tmp_path, ops, nodes, VACE_LINKS, outputs)


def test_wan_vaces_reference_image_asks_after_its_checks(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {**VACE_FILES, "vae/wan22_vae.safetensors": 1000}, None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    _pictures(tmp_path)  # nobody has said its person agreed

    async def go():
        # Another model's VAE is refused before anything is asked.
        with pytest.raises(NodeError, match="needs Wan 2.1's VAE"):
            await _vace(tmp_path, ops, "wan22_vae.safetensors")
        assert not ops.approvals
        running = asyncio.create_task(_vace(tmp_path, ops))
        a = await _asked(ops)
        assert a.info()["consent"]["use"] == "reference"
        ops.answer_approval(a.id, "once")
        assert (await running)["frames"]
        await ops.pytorch.stop()

    asyncio.run(go())
