"""What a model store request to a pasted address is checked as (docs/nodes/web.md#this-machine-and-
the-local-network): a cloud's metadata address refused, this machine and the local network asked
about inside a model's call, the Hub's and Civitai's own hosts left as they are."""

from __future__ import annotations

import asyncio
import contextlib

import pytest
from helpers import make_ops
from model_hub import a_hub

from jig import web
from jig.operations import Unavailable


def test_a_link_to_metadata_is_refused_and_the_local_network_asked_inside_a_models_call(
    tmp_path, monkeypatch
):
    """What a user pastes, or a model gives Model Files or Pull Model, is checked as a Web
    node's request is; the Hub's and Civitai's own hosts aren't."""
    from test_web_reach import in_a_call

    from jig import web_reach
    from jig.context import CALLING, RUNNING
    from jig.runtimes import hub

    hosted = a_hub(monkeypatch)
    ops = make_ops(tmp_path)

    @contextlib.asynccontextmanager
    async def unpaced(url, robots=False, paced=True):
        yield web.UNPACED  # the stand-in run has no pacer

    monkeypatch.setattr(web, "going_out", unpaced)
    for url in ("http://169.254.169.254/latest/m.gguf", "https://metadata.google.internal/m.gguf"):
        with pytest.raises(Unavailable, match="reserved address"):
            asyncio.run(ops.browse_models(url))
        with pytest.raises(Unavailable, match="reserved address"):
            asyncio.run(ops.pull_model(url))
    asked: list = []
    calling, running = in_a_call(asked)
    try:
        with pytest.raises(RuntimeError, match="not allowed"):
            asyncio.run(ops.browse_models("http://192.168.1.1/m.gguf"))
    finally:
        CALLING.reset(calling)
        RUNNING.reset(running)
    assert [w for _, w in asked][0] == web_reach.NETWORK
    assert not [r for r in hosted.seen if r.url.host in ("169.254.169.254", "192.168.1.1")]
    assert not hub.guarded("https://huggingface.co/o/r/resolve/main/f.gguf")
    assert not hub.guarded("https://civitai.com/api/v1/models/1")
    assert hub.guarded("https://hub.example/o/r") and hub.guarded("http://192.168.1.1/m.gguf")
