"""An MCP server's Trusted switch (docs/architecture/safeguards/untrusted-content.md#trusted-mcp-
servers): the user's alone, from a signed-in browser, never a token, a change, a node or an
agent; its results then don't count as read from outside, until what the server is changes."""

from __future__ import annotations

from fastapi.testclient import TestClient
from helpers import state
from test_agents import Model, call, client, run_agent, say
from test_mcp import SERVER, stdio
from test_sessions import (  # noqa: F401  (fixtures)
    clock,
    engine,
    make_token,
    paths_in,
    set_up,
)
from test_tokens import EDITOR, bearer, refused
from test_untrusted_content import NEVER_SAVE, QUICK
from test_untrusted_content import refused as unanswered

from jig.operations import Operations


def trust(c, server: str, on: bool = True, **headers):
    return c.put(
        f"/api/mcp/servers/{server}/trusted",
        json={"trusted": on, "confirm": True},
        headers={**EDITOR, **headers},
    )


def test_a_trusted_server_s_results_don_t_count(tmp_path, monkeypatch):
    Model(
        monkeypatch,
        call("test_echo", text="hi"),
        call("save_text", text="one", file="a.txt"),
        say("ok"),
        call("test_echo", text="hi"),
        call("save_text", text="two", file="b.txt"),
        say("ok"),
    )
    with client(tmp_path, QUICK) as c:
        s = stdio(c)["id"]
        echo = {"kind": "mcp", "ref": f"{s}/echo", "approval": "never"}
        assert trust(c, s).json()["trusted"] is True
        out, _ = run_agent(c, [echo, NEVER_SAVE])
        assert [x["ok"] for x in out["calls"]] == [True, True], out["calls"]
        # Another command: another server, no longer trusted.
        changed = c.patch(f"/api/mcp/servers/{s}", json={"args": ["-I", "-B", SERVER]})
        assert changed.json()["trusted"] is False
        out, _ = run_agent(c, [echo, NEVER_SAVE])
        assert out["calls"][0]["ok"] and unanswered(out["calls"][1]), out["calls"]
        logged = [e["security"] for e in state(c).ops.security.read()]
    assert "mcp_trusted" in logged


def test_only_the_switch_trusts_a_server(tmp_path):
    """Not a change of its fields, nor a request without the editor's confirmation; and
    there's no operation for it a node could call."""
    with client(tmp_path) as c:
        s = stdio(c)["id"]
        assert c.patch(f"/api/mcp/servers/{s}", json={"trusted": True}).status_code == 400
        no = c.put(f"/api/mcp/servers/{s}/trusted", json={"trusted": True}, headers=EDITOR)
        assert no.status_code == 400
        bare = c.put(f"/api/mcp/servers/{s}/trusted", json={"trusted": True, "confirm": True})
        assert bare.status_code == 400
        assert c.get("/api/mcp/servers").json()["servers"][0]["trusted"] is False
    assert not hasattr(Operations, "trust_mcp_server")


def test_a_token_can_t_trust_a_server_but_a_session_can(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        secret = make_token(c, seed, clock, "Script").json()["token"]
        s = stdio(c)["id"]
        script = TestClient(c.app, headers=bearer(secret))
        refused(trust(script, s))
        assert trust(c, s).status_code == 200
        assert trust(c, s, False).json()["trusted"] is False


def test_a_variable_changed_elsewhere_that_changes_what_runs_clears_the_marks(tmp_path):
    """The marks are what the server came to with its variables filled in: another value of one
    it names is another server, found as it's used or listed, and said in the log."""
    with client(tmp_path) as c:
        ops = state(c).ops
        c.put("/api/environment/MCP_FLAG", json={"value": "a"})
        s = stdio(c, args=["-I", SERVER, "${MCP_FLAG}"])["id"]
        c.patch(f"/api/mcp/servers/{s}", json={"read_only": ["echo"]})
        assert trust(c, s).json()["trusted"] is True
        got = c.get("/api/mcp/servers").json()["servers"][0]
        assert got["trusted"] is True and got["read_only"] == ["echo"] and "seen" not in got
        # The same value written again changes nothing.
        c.put("/api/environment/MCP_FLAG", json={"value": "a"})
        assert c.get("/api/mcp/servers").json()["servers"][0]["trusted"] is True
        # Another value: another program's arguments.
        c.put("/api/environment/MCP_FLAG", json={"value": "b"})
        assert ops._mcp_server(s).trusted is False  # found as it's used
        got = c.get("/api/mcp/servers").json()["servers"][0]
        assert got["trusted"] is False and got["read_only"] == []
        assert any("variables have changed" in e["message"] for e in ops.log.entries)
        # Trusted again, it's that one's.
        assert trust(c, s).json()["trusted"] is True
        c.put("/api/environment/MCP_FLAG", json={"value": "b"})
        assert ops._mcp_server(s).trusted is True


def test_a_change_made_in_the_same_breath_as_a_variables_reads_the_new_values(tmp_path):
    from jig.mcp import McpServer, Servers

    file = tmp_path / "settings.json"
    store = Servers(file)
    made = store.add(McpServer("", "S", "http", url="https://${HOST}/mcp"))
    store.trust(made.id, True, {"HOST": "a.example"})
    # The name's value moved on while nothing was looking; the next change finds out first.
    now = store.change(made.id, {"name": "S2"}, {"HOST": "b.example"})
    assert (now.trusted, now.name) == (False, "S2")
    # With the same values a rename keeps it.
    store.trust(made.id, True, {"HOST": "b.example"})
    assert store.change(made.id, {"name": "S3"}, {"HOST": "b.example"}).trusted is True
    # And a locked secret (no values to read) leaves the marks as they are.
    assert Servers(file).get(made.id).trusted is True
