"""Where what was read from outside is kept, and how far it reaches
(docs/architecture/safeguards/untrusted-content.md#how-long-it-counts): a chat, else an MCP
client, else the root run; carried into a chat a run keeps its reply in, and between a run and a
chat it sends to; only what the user typed is theirs; the store's own limits."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from helpers import OUT, link, node, sock, state
from test_agents import (
    TUNED,
    Model,
    call,
    client,
    make_agent,
    replied,
    run_agent,
    save,
    say,
    send,
    wait_for,
    wait_run,
)
from test_resources import one_node
from test_untrusted_content import NEVER_SAVE, PAGE, QUICK, READ_PAGE, refused, web_site

from jig.agents import Untrusted
from jig.agents import untrusted as kept_module
from jig.agents.untrusted import host_place
from jig.automations import Trigger

__all__ = ["web_site"]
READ = {"kind": "page", "url": PAGE}


def test_the_store_keeps_the_latest_and_knows_what_it_let_go(tmp_path, monkeypatch):
    """The latest READ_KEPT are kept, and one let go isn't new when read again; an MCP client's
    reads go once it's idle, its count kept; a chat forgotten is gone; outside an event loop
    it's written at once."""
    monkeypatch.setattr(kept_module, "READ_KEPT", 3)
    now = [1.0]
    kept = Untrusted(tmp_path / "untrusted.json", clock=lambda: now[0])
    pages = [{"kind": "page", "url": f"https://example.com/{i}"} for i in range(5)]
    assert kept.add_read("chat:c", pages)
    assert kept.read("chat:c") == (pages[-3:], 5)
    assert not kept.add_read("chat:c", [pages[0]])  # let go, but read before
    assert Untrusted(tmp_path / "untrusted.json").read("chat:c") == (pages[-3:], 5)
    kept.forget("chat:c")
    assert kept.read("chat:c") == ([], 0)
    assert Untrusted(tmp_path / "untrusted.json").read("chat:c") == ([], 0)
    kept.add_read("mcp:tok", [pages[0]])
    now[0] = kept_module.MCP_IDLE + 2
    assert kept.read("mcp:tok") == ([], 1)
    assert kept.add_read("mcp:tok", [pages[0]])  # read again after it went: new


def test_a_chat_s_writes_wait_for_a_burst(tmp_path):
    path = tmp_path / "untrusted.json"
    kept = Untrusted(path)

    async def burst() -> bool:
        for i in range(20):
            kept.add_read("chat:c", [{"kind": "page", "url": f"https://example.com/{i}"}])
        written = path.exists()
        await asyncio.sleep(kept_module.WRITE_AFTER + 0.2)
        return written

    assert asyncio.run(burst()) is False
    assert len(Untrusted(path).read("chat:c")[0]) == 20


def test_a_run_s_reads_are_its_root_s_its_chat_s_or_its_mcp_client_s(tmp_path, monkeypatch):
    def runs(*sources: dict) -> list:
        return [SimpleNamespace(id=f"r{i}", source=s) for i, s in enumerate(sources)]

    with client(tmp_path) as c:
        ops = state(c).ops
        assert ops.runs is not None
        chain: list = []
        monkeypatch.setattr(ops.runs, "ancestry", lambda run_id: chain)
        chain[:] = runs({"kind": "run", "run": "r1"}, {"kind": "automation"})
        assert ops.scope_for("r0") == "run:r1"  # a run another started: its root's
        chain[:] = runs({"kind": "run", "run": "r1"}, {"kind": "chat", "id": "c1"})
        assert ops.scope_for("r0") == "chat:c1"
        chain[:] = runs({"kind": "mcp", "client": "Desk", "token": "t1"})
        assert ops.scope_for("r0") == "mcp:t1"
        chain[:] = runs({"kind": "mcp", "client": "Desk"})
        assert ops.scope_for("r0") == "mcp:Desk"


def test_only_what_the_user_typed_is_theirs(tmp_path, monkeypatch):
    """A message sent from the composer is the user's; one a run, Send to Agent or an
    automation sends isn't, though it's in the user's role."""
    Model(monkeypatch, say("one"), say("two"), say("three"))
    with client(tmp_path) as c:
        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        ops = state(c).ops
        assert c.portal is not None
        typed = send(c, chat["id"], "Post to typed.example.org")
        wait_run(c, typed["run"])
        for host, cause in (
            ("ran.example.org", {"kind": "run", "run": "r1"}),
            ("fired.example.org", {"kind": "automation", "id": "a1"}),
        ):
            sent = c.portal.call(ops.send_message, chat["id"], f"Post to {host}", None, cause)
            wait_run(c, sent["run"])
        replied(c, chat["id"], sent["run"])

        def wrote(host: str) -> bool:
            assert c.portal is not None
            return c.portal.call(ops._user_wrote, chat["id"], host_place(host))

        mine = [wrote(h) for h in ("typed.example.org", "ran.example.org", "fired.example.org")]
    assert mine == [True, False, False]


def test_keep_in_chat_carries_the_run_s_reads_into_the_chat(tmp_path, monkeypatch, site):
    """An automation's agent reads a page; the chat its answer is kept in has read it, and its
    question isn't the user's typing."""
    Model(monkeypatch, call("read_page", url=PAGE), say("Read it"))
    with client(tmp_path) as c:
        agent = make_agent(c, [READ_PAGE])
        made = c.post(
            "/api/automations",
            json={"name": "Morning", "run": {"agent": agent["key"], "message": "Read the news"}},
        ).json()
        ran = c.post(f"/api/automations/{made['id']}/run").json()
        wait_run(c, ran["run"])
        ops = state(c).ops
        listed = wait_for(lambda: c.get("/api/chats").json()["chats"])
        chat = listed[0]["id"]
        wait_for(lambda: ops.untrusted.read(f"chat:{chat}")[0])
        msgs = c.get(f"/api/chats/{chat}").json()["messages_list"]
        read = ops.untrusted.read(f"chat:{chat}")[0]
    assert read == [READ] and not any(m.get("typed") for m in msgs)


def test_a_trigger_s_event_is_outside_but_run_now_isn_t(tmp_path):
    """A form's submission starts its run having read it; Run Now, by hand, reads nothing."""
    with client(tmp_path) as c:
        save(c, {**one_node("text.join", {"delimiter": ","}, "string", "string"), "id": "plain"})
        made = c.post(
            "/api/automations", json={"name": "Form", "run": {"workflow": "lib:plain:root"}}
        ).json()
        ops = state(c).ops
        a = ops.automations.get(made["id"])
        assert a is not None and c.portal is not None
        form = Trigger(kind="form_submitted")

        async def fire(cause=None):
            return ops.fire_automation(a, form, {"form": "contact"}, cause)

        by_form = c.portal.call(fire)
        by_hand = c.portal.call(fire, {"kind": "user"})
        assert by_form["run"] and by_hand["run"], (by_form, by_hand)
        reads = [ops.untrusted.read(f"run:{r['run']}")[0] for r in (by_form, by_hand)]
    assert reads == [[{"kind": "form", "form": "contact"}], []]


def test_an_agent_tool_shares_what_it_reads_both_ways(tmp_path, monkeypatch, site):
    """An agent asked by another reads a page: the asker's save then asks. The asker reads one:
    the agent it asks then asks before its save."""
    with client(tmp_path, QUICK) as c:
        make_agent(c)  # saves the behaviour
        reader = c.post(
            "/api/agents",
            json={
                "name": "Reader",
                "behaviour": "lib:agentwf:root",
                "values": {"agent_model": "tiny", "agent_tools": [READ_PAGE, NEVER_SAVE]},
            },
        ).json()
        asks = {"kind": "agent", "ref": reader["key"]}
        Model(
            monkeypatch,
            call("reader", message="Read it"),
            call("read_page", url=PAGE),
            say("read"),
            call("save_text", text="x", file="a.txt"),
            say("ok"),
        )
        out, _ = run_agent(c, [asks, NEVER_SAVE])
        assert out["calls"][0]["ok"] and refused(out["calls"][1]), out["calls"]
        Model(
            monkeypatch,
            call("read_page", url=PAGE),
            call("reader", message="Save it"),
            call("save_text", text="y", file="b.txt"),
            say("couldn't"),
            say("ok"),
        )
        out, events = run_agent(c, [asks, READ_PAGE])
        assert [x["ok"] for x in out["calls"]] == [True, True], out["calls"]
    asked = [e["approval"]["tool"]["key"] for e in events if e.get("type") == "approval"]
    assert asked == ["node:file.save_text"], asked
    assert not (tmp_path / "files" / "a.txt").exists()
    assert not (tmp_path / "files" / "b.txt").exists()


def test_a_page_read_outside_a_tool_call_counts(tmp_path, monkeypatch, site):
    """Read Page feeding an Agent's message: the agent's save then asks (unanswered here)."""
    Model(monkeypatch, call("save_text", text="x", file="a.txt"), say("ok"))
    doc = {
        "id": "news",
        "name": "News",
        "root": "root",
        "groups": {
            "root": {
                "name": "News",
                "asset": {},
                "interface": {"inputs": [], "outputs": [sock("reply", "string")]},
                "nodes": [
                    node("page", "web.read_page", values={"url": PAGE}),
                    node(
                        "agent",
                        "ai.agent",
                        values={"model": "tiny", "tools": [NEVER_SAVE]},
                        items=TUNED,
                    ),
                    OUT,
                ],
                "links": [
                    link("page", "text", "agent", "message"),
                    link("agent", "reply", "out", "reply"),
                ],
            }
        },
    }
    with client(tmp_path, QUICK) as c:
        started = c.post("/api/run", json={"workflow": doc}).json()
        assert started["ok"], started
        wait_run(c, started["run"])
    assert not (tmp_path / "files" / "a.txt").exists()


def test_run_node_running_a_reader_after_a_read_doesn_t_ask(tmp_path, monkeypatch, site):
    """Run Node is judged by the node it runs: reading again goes ahead, saving asks."""
    Model(
        monkeypatch,
        call("read_page", url=PAGE),
        call("run_node", node="web.read_page", inputs={"url": PAGE + "2"}),
        call("run_node", node="file.save_text", inputs={"text": "x", "file": "a.txt"}),
        say("ok"),
    )
    run_node = {"kind": "node", "ref": "agents.run_node", "approval": "never"}
    with client(tmp_path, QUICK) as c:
        out, _ = run_agent(c, [READ_PAGE, run_node])
    read, again, save = out["calls"]
    assert read["ok"] and again["ok"], out["calls"]
    assert refused(save), save


def test_a_refused_place_isn_t_counted_as_read(tmp_path, monkeypatch, site):
    """A POST to a new host, denied: nothing was sent, and nothing read."""
    Model(
        monkeypatch,
        call("http_request", method="POST", url="https://hooks.example.net/a", body={"a": 1}),
        say("ok"),
    )
    with client(tmp_path) as c:
        tools = [{"kind": "node", "ref": "web.request", "approval": "never"}]
        agent = make_agent(c, tools)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Go")
        asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        c.post(f"/api/approvals/{asked['id']}", json={"answer": "deny"})
        wait_run(c, sent["run"])
        read = state(c).ops.untrusted.read(f"chat:{chat['id']}")
    assert read == ([], 0) and site == []


def test_an_mcp_client_s_calls_share_its_reads_and_no_one_else_s(tmp_path, site):
    """A client's calls are each a run of their own, but what one reads counts for the next
    call of that client (its token), never another's."""
    from test_mcp_serving import offer

    with client(tmp_path) as c:
        offer(c, on=True, tools=[{"kind": "node", "ref": "web.read_page"}])
        ops = state(c).ops
        assert c.portal is not None
        desk = {"client": "Desk", "token": "t1"}
        done = c.portal.call(ops.serve_mcp_call, "read_page", {"url": PAGE}, desk)
        assert done["ok"], done
        reads = [ops.untrusted.read(s)[0] for s in ("mcp:t1", "mcp:t2")]
    assert reads == [[READ], []]
