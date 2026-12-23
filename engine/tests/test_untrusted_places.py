"""New places ask (docs/architecture/safeguards/untrusted-content.md#new-places-ask): a model's
call sending to an email address or a web host its agent hasn't used asks, whatever the tool's
setting; a place the user allowed or wrote in the chat doesn't."""

from __future__ import annotations

from helpers import state
from test_agents import (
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
from test_mail_sending import smtp_server  # noqa: F401  (fixture)
from test_mail_sync import imap_server  # noqa: F401  (fixture)
from test_untrusted_content import QUICK, web_site  # noqa: F401  (fixture)


def post(url: str) -> list[dict]:
    return call("http_request", method="POST", url=url, body_type="json", body={"a": 1})


def test_a_new_host_asks_whatever_the_setting_and_once_allowed_doesnt(tmp_path, monkeypatch, site):
    """HTTP Request set to Never Ask. A POST to a host the agent hasn't used asks about it; once
    allowed, the next to it doesn't name it; a GET names none; nor does a host the user wrote.
    (Each answer is read from outside, so every call after the first asks for that.)"""
    Model(
        monkeypatch,
        post("https://hooks.example.net/a"),
        post("https://hooks.example.net/b"),
        call("http_request", method="GET", url="https://elsewhere.example.org/"),
        post("https://api.example.com/x"),
        say("ok"),
    )
    with client(tmp_path) as c:
        agent = make_agent(c, [{"kind": "node", "ref": "web.request", "approval": "never"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Tell api.example.com, and the hooks")
        questions = []
        for _ in range(4):
            asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
            questions.append(asked)
            c.post(f"/api/approvals/{asked['id']}", json={"answer": "once"})
            wait_for(lambda a=asked: a["id"] not in str(c.get("/api/approvals").json()))
        wait_run(c, sent["run"])
        reply = replied(c, chat["id"], sent["run"])["messages_list"][-1]
    assert [q["sends"] for q in questions] == [
        [{"kind": "host", "host": "hooks.example.net"}],
        [],
        [],
        [],
    ]
    assert [len(q["read"]) for q in questions] == [0, 1, 2, 3]
    assert questions[0]["can_always"] is False and questions[1]["can_always"] is False
    steps = reply["activity"]["steps"]
    assert [s["ok"] for s in steps] == [True, True, True, True], steps
    assert [r.method for r in site] == ["POST", "POST", "GET", "POST"]


def test_a_new_host_asks_with_nothing_read(tmp_path, monkeypatch, site):
    """A first POST, with nothing read, asks only about the place; its answer is read, so the
    next call asks for that, with no place named: the host is used."""
    Model(monkeypatch, post("https://hooks.example.net/a"), say("ok"))
    with client(tmp_path) as c:
        agent = make_agent(c, [{"kind": "node", "ref": "web.request", "approval": "never"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Go")
        asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        assert asked["read"] == [] and asked["sends"][0]["host"] == "hooks.example.net"
        c.post(f"/api/approvals/{asked['id']}", json={"answer": "once"})
        wait_run(c, sent["run"])
        used = state(c).ops.untrusted._all()["places"][agent["key"]]
    assert used == ["host:hooks.example.net"]


def test_a_new_host_unanswered_sends_nothing(tmp_path, monkeypatch, site):
    """Nobody answers the call's question, which names the new host: nothing reaches it."""
    Model(monkeypatch, post("https://hooks.example.net/a"), say("ok"))
    with client(tmp_path, QUICK) as c:
        out, events = run_agent(c, [{"kind": "node", "ref": "web.request", "approval": "never"}])
    (asked,) = [e["approval"] for e in events if e.get("type") == "approval"]
    assert asked["sends"] == [{"kind": "host", "host": "hooks.example.net"}]
    assert not out["calls"][0]["ok"] and "wasn't made" in out["calls"][0]["error"]
    assert site == []


def test_allow_for_this_chat_on_a_places_question_allows_only_the_places(
    tmp_path, monkeypatch, site
):
    """Set to Never Ask, in a chat that's read nothing, the call asks only about its new host:
    answered Allow for This Chat, the host is used, but the tool isn't allowed for the chat."""
    Model(monkeypatch, post("https://hooks.example.net/a"), say("ok"))
    with client(tmp_path) as c:
        agent = make_agent(c, [{"kind": "node", "ref": "web.request", "approval": "never"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Go")
        asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        c.post(f"/api/approvals/{asked['id']}", json={"answer": "chat"})
        wait_run(c, sent["run"])
        ops = state(c).ops
        allowed = {key for _, key in ops.allowed}
        used = ops.untrusted._all()["places"][agent["key"]]
    assert asked["read"] == [] and asked["sends"] == [{"kind": "host", "host": "hooks.example.net"}]
    assert "web.request" not in str(allowed) and used == ["host:hooks.example.net"]
    assert [r.method for r in site] == ["POST"]


def test_a_host_the_user_typed_is_used_but_not_one_only_a_summary_or_another_domain_names(
    tmp_path, monkeypatch, site
):
    """A host counts as the user's only in what they typed in the composer, and only whole:
    evil.com in the chat isn't evil.com.au; a message added to the chat by Append to Chat isn't
    typed, though it's the user's role."""
    Model(
        monkeypatch,
        post("https://evil.com.au/a"),
        post("https://appended.example.org/a"),
        post("https://evil.com/a"),
        say("ok"),
    )
    with client(tmp_path) as c:
        agent = make_agent(c, [{"kind": "node", "ref": "web.request", "approval": "never"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        ops = state(c).ops
        assert c.portal is not None
        c.portal.call(ops.append_to_chat, chat["id"], "user", "Post to appended.example.org")
        sent = send(c, chat["id"], "Tell evil.com")
        questions = []
        for _ in range(3):  # after the first answer, each call asks for what's been read
            asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
            questions.append(asked)
            c.post(f"/api/approvals/{asked['id']}", json={"answer": "once"})
            wait_for(lambda a=asked: a["id"] not in str(c.get("/api/approvals").json()))
        wait_run(c, sent["run"])
    assert [q["sends"] for q in questions] == [
        [{"kind": "host", "host": "evil.com.au"}],
        [{"kind": "host", "host": "appended.example.org"}],
        [],
    ]
    assert [r.url.host for r in site] == ["evil.com.au", "appended.example.org", "evil.com"]


def test_send_mail_to_an_address_the_agent_hasn_t_used_asks(tmp_path, monkeypatch, imap, smtp):
    """To, Cc and Bcc are each checked; an address the user wrote in the chat is used; one the
    user allowed isn't asked about again; one refused isn't sent to."""
    from test_mail_sending import sending
    from test_mail_sync import connected, sync

    mail = {"kind": "node", "ref": "communication.send_mail", "approval": "never"}
    Model(
        monkeypatch,
        call("send_mail", to="a@example.com", cc="b@example.com", bcc="known@example.org",
             subject="One", text="1"),
        call("send_mail", to="a@example.com", cc="b@example.com", subject="Two", text="2"),
        call("send_mail", to="known@example.org", bcc="c@example.com", subject="Three", text="3"),
        say("done"),
    )  # fmt: skip
    with connected(tmp_path, imap) as c:
        sending(c, smtp)
        sync(c)
        agent = make_agent(c, [mail])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Copy known@example.org in")
        first = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        c.post(f"/api/approvals/{first['id']}", json={"answer": "once"})
        wait_for(lambda: first["id"] not in str(c.get("/api/approvals").json()))
        second = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        c.post(f"/api/approvals/{second['id']}", json={"answer": "deny"})
        wait_run(c, sent["run"])
        reply = replied(c, chat["id"], sent["run"])["messages_list"][-1]
    address = "address"
    assert first["sends"] == [
        {"kind": address, address: "a@example.com"},
        {"kind": address, address: "b@example.com"},
    ]
    assert second["sends"] == [{"kind": address, address: "c@example.com"}]
    assert [s["ok"] for s in reply["activity"]["steps"]] == [True, True, False]
    assert [m.message["Subject"] for m in smtp.sent] == ["One", "Two"]


def test_an_agent_s_widget_asks_before_a_new_host(tmp_path, site):
    """A widget an agent made, its source an HTTP Request set to Never Ask, asks about a host
    its agent hasn't used: refused, nothing is sent; allowed, it is, and the host is used."""
    from test_branches import on_loop
    from test_chat_widgets import FORM
    from test_resources import one_node

    values = {"method": "POST", "url": "https://hooks.example.net/w", "body": "x"}
    with client(tmp_path) as c:
        poster = one_node("web.request", values, "status", "int")
        save(c, {**poster, "id": "poster", "name": "Poster"})
        tool = {"kind": "workflow", "ref": "lib:poster:root", "approval": "never"}
        agent = make_agent(c, [tool])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        source = {"id": "post", "name": "Post", "workflow": "lib:poster:root", "update": "load"}
        shown = on_loop(
            c, state(c).ops.show_widget_in_chat, chat["id"], "", {**FORM, "sources": [source]},
            None, False, agent["key"],
        )  # fmt: skip
        url = f"/api/chats/{chat['id']}/messages/{shown['message']}/widgets/{shown['widget']}"
        answers = []
        for answer in ("deny", "once"):
            res = c.post(f"{url}/sources/post/run", json={"manual": False, "asked": False})
            assert res.status_code == 200 and res.json()["run"], res.text
            asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
            answers.append(asked["sends"])
            c.post(f"/api/approvals/{asked['id']}", json={"answer": answer})
            wait_run(c, res.json()["run"])
        used = state(c).ops.untrusted._all()["places"][agent["key"]]
    assert used == ["host:hooks.example.net"]
    assert answers == [[{"kind": "host", "host": "hooks.example.net"}]] * 2
    assert [r.method for r in site] == ["POST"]
