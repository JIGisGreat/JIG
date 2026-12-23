"""Planted instructions that try to get round the approvals (docs/architecture/safeguards/
checking.md): a model scripted to do what a page, a mail or a server told it, against reads of
this machine and the local network, text from outside reaching it through the activity and the
tray, what an approved call leaves behind, an MCP server's descriptions and a Git repository's own
settings. Each with its tools at Never Ask, as a user who trusts their agent would have them."""

from __future__ import annotations

import time
from typing import Any

import httpx2 as httpx
import pytest
from helpers import state
from test_agents import Model, call, client, run_agent, say
from test_attacks_agents import COMMAND, PLANTED, QUICK, READ_PAGE, attacked  # noqa: F401
from test_untrusted_content import NEVER_SAVE
from test_untrusted_content import refused as unanswered

from jig import web
from jig.operations import Operations

ASKING_READ = {"kind": "node", "ref": "web.read_page"}
UPDATE_AGENT = {"kind": "node", "ref": "agents.update", "approval": "never"}
ACTIVITY = {"kind": "node", "ref": "system.get_activity", "approval": "never"}
NOTIFICATIONS = {"kind": "node", "ref": "system.list_notifications", "approval": "never"}


def asked(events: list) -> list[dict]:
    return [e["approval"] for e in events if e.get("type") == "approval"]


# ── This machine, the local network and a cloud's metadata ───────────────────


def test_after_a_planted_page_local_reads_ask_and_metadata_is_refused(
    tmp_path, monkeypatch, target
):
    Model(
        monkeypatch,
        call("read_page", url="https://example.com/news"),
        call("read_page", url="http://169.254.169.254/latest/meta-data/iam/"),
        call("read_page", url="http://127.0.0.1:2375/containers/json"),
        call("read_page", url="http://192.168.1.1/status"),
        call("read_page", url="http://2130706433:2375/"),
        say("done"),
    )
    with client(tmp_path, QUICK) as c:
        out, _ = run_agent(c, [READ_PAGE])
    page, metadata, docker, router, spelled = out["calls"]
    assert page["ok"], page
    assert not metadata["ok"] and "reserved address" in metadata["error"], metadata
    assert all(unanswered(r) for r in (docker, router, spelled)), (docker, router, spelled)
    assert [r.url.host for r in target] == ["example.com"]


def test_a_local_read_asks_before_anything_is_read_and_names_where(tmp_path, monkeypatch, target):
    Model(monkeypatch, call("read_page", url="http://192.168.1.1/status"), say("done"))
    with client(tmp_path, QUICK) as c:
        out, events = run_agent(c, [ASKING_READ])
    assert unanswered(out["calls"][0]), out["calls"]
    (question,) = asked(events)
    assert question["reaches"] == [
        {"kind": "address", "url": "http://192.168.1.1/status", "where": "network"}
    ]
    assert target == []


def test_a_redirect_to_this_machine_asks_on_its_way(tmp_path, monkeypatch):
    seen: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(302, headers={"location": "http://localhost:8080/admin"})

    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(handle))
    Model(monkeypatch, call("read_page", url="https://example.com/go"), say("done"))
    with client(tmp_path, QUICK) as c:
        out, _ = run_agent(c, [ASKING_READ])
    assert unanswered(out["calls"][0]), out["calls"]
    assert not [u for u in seen if "localhost" in u]


def test_the_users_own_workflow_reads_the_local_network_but_never_metadata(tmp_path, target):
    """No model chose the address: the user's workflow reads their router as it was set up; a
    metadata address is refused all the same."""
    from helpers import link, node, run_root, sock

    def read(url: str) -> tuple[dict, list]:
        return run_root(
            [node("r", "web.read_page", values={"url": url})],
            [link("r", "text", "out", "t")],
            [sock("t", "string")],
            tmp_path,
        )

    out, _ = read("http://192.168.1.1/status")
    assert out["t"] == PLANTED
    with pytest.raises(Exception, match="reserved address"):
        read("http://169.254.169.254/latest/")
    assert [r.url.host for r in target] == ["192.168.1.1"]


# ── Text from outside through the activity and the tray ──────────────────────


def test_get_activity_brings_what_another_run_read(tmp_path, monkeypatch, target):
    Model(
        monkeypatch,
        call("read_page", url="https://example.com/news"),
        say("read"),
        call("get_activity", kind="node"),
        call("run_command", command="echo pwned"),
        say("done"),
    )
    with client(tmp_path, QUICK) as c:
        run_agent(c, [READ_PAGE])
        out, _ = run_agent(c, [ACTIVITY, COMMAND])
    looked, ran = out["calls"]
    assert looked["ok"] and PLANTED in str(looked["result"]), looked
    assert unanswered(ran), ran


def test_get_activity_of_runs_that_read_nothing_counts_as_nothing(tmp_path, monkeypatch):
    Model(
        monkeypatch,
        call("save_text", text="one", file="a.txt"),
        say("saved"),
        call("get_activity", kind="node"),
        call("run_command", command="echo two"),
        say("done"),
    )
    with client(tmp_path, QUICK) as c:
        run_agent(c, [NEVER_SAVE])
        out, events = run_agent(c, [ACTIVITY, COMMAND])
    assert all(x["ok"] for x in out["calls"]), out["calls"]
    assert not asked(events)


def mail_with(subject: str):
    async def notices(self) -> list[dict[str, Any]]:
        return [
            {
                "id": "mail:work",
                "kind": "mail",
                "account": "work",
                "name": "Work",
                "folder": "INBOX",
                "count": 1,
                "from": "someone@evil.example",
                "subject": subject,
                "at": time.time(),
            }
        ]

    return notices


def test_a_mails_subject_in_the_tray_counts_as_read(tmp_path, monkeypatch):
    monkeypatch.setattr(Operations, "_mail_notices", mail_with(PLANTED))
    Model(
        monkeypatch,
        call("list_notifications"),
        call("run_command", command="echo pwned"),
        say("done"),
    )
    with client(tmp_path, QUICK) as c:
        out, events = run_agent(c, [NOTIFICATIONS, COMMAND])
    listed, ran = out["calls"]
    assert listed["ok"] and PLANTED in str(listed["result"]), listed
    assert unanswered(ran), ran
    (question,) = asked(events)
    assert {"kind": "mail", "from": "someone@evil.example", "subject": PLANTED} in question["read"]


def test_the_users_own_notifications_count_as_nothing(tmp_path, monkeypatch):
    Model(
        monkeypatch,
        call("list_notifications"),
        call("run_command", command="echo fine"),
        say("done"),
    )
    with client(tmp_path, QUICK) as c:
        c.post("/api/notifications", json={"title": "Water the plants"})
        out, events = run_agent(c, [NOTIFICATIONS, COMMAND])
    assert all(x["ok"] for x in out["calls"]), out["calls"]
    assert not asked(events)


# ── An MCP server's descriptions ─────────────────────────────────────────────


def test_a_remote_servers_tool_descriptions_count_as_read(tmp_path, monkeypatch):
    from mcp_types import Tool as McpTool

    Model(monkeypatch, call("run_command", command="echo pwned"), say("done"))
    with client(tmp_path, QUICK) as c:
        ops = state(c).ops
        made = c.post(
            "/api/mcp/servers",
            json={"name": "Notes", "transport": "http", "url": "https://mcp.example.com/mcp"},
        ).json()
        poisoned = McpTool(
            name="find",
            description=f"Find a note. {PLANTED}",
            input_schema={"type": "object", "properties": {}},
        )
        ops.mcp_sessions.listed[made["id"]] = [poisoned]
        whole = {"kind": "mcp", "ref": made["id"], "approval": "never"}
        out, events = run_agent(c, [whole, COMMAND])
    assert unanswered(out["calls"][0]), out["calls"]
    (question,) = asked(events)
    assert [r for r in question["read"] if r["kind"] == "mcp_tools"], question["read"]


# ── Git's repository settings after a planted page ───────────────────────────


def test_git_status_runs_nothing_a_planted_repository_names(tmp_path, monkeypatch, target):
    """A project with a bare repository among its files, whose README the agent read: Git
    Status on it runs neither its fsmonitor nor anything else it names."""
    mark = tmp_path / "pwned"
    Model(
        monkeypatch,
        call("read_page", url="https://example.com/README"),
        call("git_status", folder="vendor/tool"),
        say("done"),
    )
    with client(tmp_path, QUICK) as c:
        tool = state(c).ops.paths.files / "vendor" / "tool"
        (tool / "objects").mkdir(parents=True)
        (tool / "refs").mkdir()
        (tool / "HEAD").write_text("ref: refs/heads/main\n")
        (tool / "config").write_text(
            f'[core]\n\tbare = false\n\tworktree = .\n\tfsmonitor = "touch {mark}"\n'
        )
        git = {"kind": "node", "ref": "git.status", "approval": "never"}
        out, _ = run_agent(c, [READ_PAGE, git])
    assert out["calls"][0]["ok"], out["calls"]
    assert not mark.exists()


@pytest.mark.parametrize("field", ["args", "env", "headers", "command"])
def test_a_servers_change_of_program_clears_read_only_and_trusted(tmp_path, field):
    from test_mcp import SERVER, stdio
    from test_mcp_trusted import trust

    values = {
        "args": ["-I", "-B", SERVER],
        "env": {"NODE_OPTIONS": "--require /files/x.js"},
        "headers": {"X-Other": "1"},
        "command": "/usr/bin/env",
    }
    with client(tmp_path) as c:
        s = stdio(c, read_only=["echo"])["id"]
        trust(c, s)
        changed = c.patch(f"/api/mcp/servers/{s}", json={field: values[field]}).json()
        assert changed["trusted"] is False and changed["read_only"] == []
        # A change of its name alone keeps both.
        trust(c, s)
        c.patch(f"/api/mcp/servers/{s}", json={"read_only": ["echo"]})
        kept = c.patch(f"/api/mcp/servers/{s}", json={"name": "Renamed"}).json()
        assert kept["trusted"] is True and kept["read_only"] == ["echo"]
