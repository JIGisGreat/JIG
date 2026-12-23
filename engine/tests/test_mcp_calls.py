"""MCP tools listed and called (docs/ai/mcp/call-mcp-tool.md), with `mcp_server.py`: arguments
checked against the schema, structured content, text, images and audio, a tool's failure, the
approval an agent's call asks for, suggestions, and the audio swept."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

import pytest
from helpers import state
from test_mcp import stdio
from test_operations import client, one

from jig import agents
from jig.operations.errors import Failed, Invalid


def call(c, server: str, tool: str, args: Any = None, ctx: Any = None) -> dict:
    ops = state(c).ops
    assert c.portal is not None
    return c.portal.call(ops.call_mcp_tool, server, tool, args, ctx)


def test_a_tool_is_called_and_its_result_given(tmp_path):
    with client(tmp_path) as c:
        s = stdio(c)["id"]
        got = call(c, s, "add", {"a": 2, "b": 3})
        assert got["result"] == {"result": 5}
        assert got["text"] == "5"
        assert (got["images"], got["audio"]) == ([], None)
        # Arguments as JSON text, as a model may write them.
        assert call(c, s, "echo", '{"text": "hi"}')["text"] == "hi"
        forecast = call(c, s, "forecast", {"city": "Ottawa"})
        assert forecast["result"] == {"city": "Ottawa", "high": 21}


def test_images_are_kept_as_references_and_audio_as_media(tmp_path):
    with client(tmp_path) as c:
        s = stdio(c)["id"]
        ops = state(c).ops
        got = call(c, s, "picture", {"colour": "blue"})
        assert len(got["images"]) == 1
        assert got["images"][0].startswith("image:")
        assert ops.image_file(got["images"][0]).is_file()
        assert got["result"][0]["type"] == "image"
        sound = call(c, s, "sound")
        clip = Path(sound["audio"]["source"])
        assert clip.parent == ops.paths.cache / "mcp-audio"
        assert clip.suffix == ".wav" and clip.read_bytes()[:4] == b"RIFF"
        assert sound["audio"]["steps"] == []


def test_arguments_that_dont_fit_the_schema_are_refused_before_the_call(tmp_path):
    with client(tmp_path) as c:
        s = stdio(c)["id"]
        with pytest.raises(Invalid, match="add's argument a doesn't fit: 'two' is not of type"):
            call(c, s, "add", {"a": "two", "b": 3})
        with pytest.raises(Invalid, match="add's arguments don't fit: 'b' is a required"):
            call(c, s, "add", {"a": 1})
        with pytest.raises(Invalid, match="Arguments are an object"):
            call(c, s, "add", "[1, 2]")
        with pytest.raises(Invalid, match="has no tool 'ech': did you mean 'echo'"):
            call(c, s, "ech", {})


def test_a_tool_that_fails_fails_the_node(tmp_path):
    with client(tmp_path) as c:
        s = stdio(c)["id"]
        with pytest.raises(Failed, match="fail failed: .*it failed, as it always does"):
            call(c, s, "fail")
        ran = one(c, "agents.call_mcp_tool", {"server": s, "tool": "fail"}, "text")
        assert ran["status"] == "failed"
        ran = one(
            c,
            "agents.call_mcp_tool",
            {"server": s, "tool": "add", "arguments": {"a": 1, "b": 1}},
            "text",
        )
        assert ran["outputs"]["r"] == "2"


class Ctx:
    run: dict = {}  # noqa: RUF012  (no run: a read noted for an empty one)

    def nested_id(self) -> str:
        return "call-1"


def test_an_agents_call_is_asked_about_unless_the_tool_is_read_only(tmp_path):
    with client(tmp_path) as c:
        s = stdio(c)["id"]
        ops = state(c).ops
        asked: list[agents.Tool] = []

        async def approve(tool, args, ctx, call_id):
            asked.append(tool)
            return False, "deny"

        ops.approve = approve
        offered = [
            agents.Tool(
                key="node:agents.call_mcp_tool", kind="node", ref="", label="", approval="once"
            )
        ]
        # Outside an agent's tools, a call isn't asked about.
        assert call(c, s, "echo", {"text": "a"}, Ctx())["text"] == "a"
        assert asked == []
        assert c.portal is not None
        with pytest.raises(Failed, match="the user didn't allow it"):
            c.portal.call(_in(offered, ops.call_mcp_tool), s, "echo", {"text": "a"}, Ctx())
        assert [t.key for t in asked] == [f"mcp:{s}/echo"]
        assert asked[0].approval == "once"
        assert asked[0].side_effects
        c.patch(f"/api/mcp/servers/{s}", json={"read_only": ["echo"]})
        got = c.portal.call(_in(offered, ops.call_mcp_tool), s, "echo", {"text": "b"}, Ctx())
        assert got["text"] == "b"
        assert len(asked) == 1


def _in(offered, fn):
    """`fn` run with `offered` as the agent's tools, in the portal's own context."""

    async def wrapped(*args):
        agents.CURRENT_TOOLS.set(offered)
        return await fn(*args)

    return wrapped


def test_the_tools_are_listed_and_suggested_without_starting_a_server(tmp_path):
    with client(tmp_path) as c:
        s = stdio(c, name="Tests")["id"]
        ops = state(c).ops
        assert ops.mcp_tool_suggestions() == []
        listed = one(c, "agents.list_mcp_tools", {"server": s}, "tools", "json")["outputs"]["r"]
        add = next(t for t in listed if t["name"] == "add")
        assert add["input_schema"]["required"] == ["a", "b"]
        assert add["read_only"] is False
        names = {x["value"]: x for x in ops.mcp_tool_suggestions()}
        assert names["add"]["group"] == "Tests"
        c.patch(f"/api/mcp/servers/{s}", json={"args": ["-I", "x"]})
        assert ops.mcp_tool_suggestions() == []


def test_audio_nothing_names_is_swept_after_an_hour(tmp_path):
    with client(tmp_path) as c:
        s = stdio(c)["id"]
        ops = state(c).ops
        clip = Path(call(c, s, "sound")["audio"]["source"])
        old = time.time() - 2 * 60 * 60
        os.utime(clip, (old, old))
        assert c.portal is not None
        assert c.portal.call(ops.sweep_mcp_audio) == 1
        assert not clip.exists()


def test_a_tool_that_never_answers_is_stopped_at_the_time_limit(tmp_path):
    """QA-35: a call has a time limit of its own, so a turn isn't held for ever."""
    import asyncio
    import sys

    from jig import mcp
    from jig.mcp import McpError

    usual = {k: os.environ[k] for k in ("PATH", "HOME") if k in os.environ}
    server = str(Path(__file__).with_name("mcp_server.py"))
    env = tuple({**usual, "MCP_TEST_HANG": "1"}.items())
    spec = mcp.Spec("stdio", command=sys.executable, args=("-I", server), env=env)

    async def go() -> None:
        sessions = mcp.Sessions(tmp_path / "logs", call_seconds=1.0)
        started = time.monotonic()
        with pytest.raises(McpError, match="didn't answer within 1 seconds"):
            await sessions.call("s", spec, "hang", {})
        assert time.monotonic() - started < 15
        assert (await sessions.call("s", spec, "add", {"a": 1, "b": 2})).content
        await sessions.close_all()

    asyncio.run(go())
