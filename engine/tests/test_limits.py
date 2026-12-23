"""The limits on what goes out (docs/architecture/safeguards/what-goes-out.md): never past their
ceilings, raised only from Preferences after the password and a code, logged; mail per account
per hour, an agent's mail to many asked about, and paid services' use per day."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from helpers import make_ops, state
from test_agents import client
from test_mail_sending import sending, smtp_server  # noqa: F401  (fixture)
from test_mail_sync import connected, imap_server  # noqa: F401  (fixture)
from test_providers import Service, chat, sse
from test_sessions import PASSWORD, clock, engine, paths_in, set_up  # noqa: F401  (fixtures)
from test_untrusted_mail import addresses, answered

from jig import limits
from jig.account import totp
from jig.context import HELD
from jig.operations import Failed
from jig.outgoing import Budget, Counts
from jig.providers import ProviderError
from jig.providers.openai import OpenAI

EDITOR = {"x-jig-client": "tab-1"}

# ── The limits ───────────────────────────────────────────────────────────────


def test_a_limit_is_never_past_its_ceiling(tmp_path):
    assert limits.checked({"rate": 20, "robots": False}).rate == 20.0
    for given in ({"rate": 21}, {"hosts": 0}, {"mail": "lots"}, {"robots": 1}, {"speed": 1}):
        with pytest.raises(limits.LimitError):
            limits.checked(given)
    base = limits.DEFAULTS
    assert limits.raised(base, limits.checked({"hosts": 60, "mail": 10})) == ["hosts"]
    assert limits.raised(base, limits.checked({"robots": False})) == ["robots"]
    # A file written by hand past a ceiling is read as the ceiling.
    store = limits.LimitStore(tmp_path / "limits.json")
    store.path.write_text(json.dumps({"connections": 500, "tokens": "x", "nothing": 1}))
    got = store.get()
    assert got.connections == 16 and got.tokens == limits.DEFAULTS.tokens


def test_lowering_needs_nothing_raising_needs_confirming_with_sign_in_off(tmp_path):
    with client(tmp_path) as c:
        shown = c.get("/api/account/limits").json()
        assert shown["limits"]["rate"] == 2.0 and shown["ceilings"]["rate"] == 20.0
        assert shown["asks_password"] is False
        # Only the editor changes them.
        assert c.put("/api/account/limits", json={"limits": {"hosts": 5}}).status_code == 400
        r = c.put("/api/account/limits", json={"limits": {"hosts": 5}}, headers=EDITOR)
        assert r.status_code == 200 and r.json()["limits"]["hosts"] == 5
        r = c.put("/api/account/limits", json={"limits": {"hosts": 80}}, headers=EDITOR)
        assert r.status_code == 403 and r.json()["detail"]["code"] == "confirm_needed"
        body = {"limits": {"hosts": 80}, "confirm": True}
        assert c.put("/api/account/limits", json=body, headers=EDITOR).status_code == 200
        body = {"limits": {"hosts": 5000}, "confirm": True}
        assert c.put("/api/account/limits", json=body, headers=EDITOR).status_code == 400
        log = [e for e in state(c).ops.security.read() if e["security"] == "limits_changed"]
    assert [e["message"] for e in log] == [
        "Lowered the limits on what goes out: hosts 50 → 5",
        "Raised the limits on what goes out: hosts 5 → 80",
    ]
    assert json.loads((tmp_path / "config" / "limits.json").read_text()) == {"hosts": 80}


def test_raising_asks_for_the_password_and_a_code(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        assert c.get("/api/account/limits").json()["asks_password"] is True
        up = {"limits": {"rate": 5}}
        r = c.put("/api/account/limits", json=up, headers=EDITOR)
        assert r.status_code == 403  # nothing given: a wrong try
        clock[0] += totp.STEP
        right = {"password": PASSWORD, "code": totp.code_at(seed, totp.step())}
        r = c.put("/api/account/limits", json={**up, **right}, headers=EDITOR)
        assert r.status_code == 200 and r.json()["limits"]["rate"] == 5.0
        # A token can't read or change them, as the rest of the account.
        token = c.post(
            "/api/account/tokens",
            json={"name": "x", "password": PASSWORD, "code": totp.code_at(seed, totp.step() + 1)},
        )
        clock[0] += totp.STEP
        script = TestClient(c.app)
        bearer = {"Authorization": f"Bearer {token.json()['token']}", **EDITOR}
        assert script.get("/api/account/limits", headers=bearer).status_code == 403
        r = script.put("/api/account/limits", json={**up, "confirm": True}, headers=bearer)
        assert r.status_code == 403


# ── Mail ─────────────────────────────────────────────────────────────────────


def test_a_runs_mail_is_limited_per_account_per_hour(tmp_path):
    ops = make_ops(tmp_path / "home")
    ops.limit_store.set(limits.checked({"mail": 5}))
    a = SimpleNamespace(id="work", name="Work")
    run = {"kind": "run", "run": "r1"}
    ops.mail_going_out(a, 3, run)
    with pytest.raises(Failed, match="limit of 5"):
        ops.mail_going_out(a, 3, run)
    # The user's own sends aren't counted, nor limited.
    ops.mail_going_out(a, 30, {"kind": "user"})
    assert ops.counts.mailed("work") == 3
    # Kept across a restart.
    ops.counts.flush()
    assert Counts(ops.paths.outgoing).mailed("work") == 3


def test_a_tokens_mail_is_counted_as_a_runs(tmp_path):
    ops = make_ops(tmp_path / "home")
    ops.limit_store.set(limits.checked({"mail": 5}))
    a = SimpleNamespace(id="work", name="Work")
    held = HELD.set("token")
    try:
        ops.mail_going_out(a, 3, {"kind": "user"})
        with pytest.raises(Failed, match="limit of 5"):
            ops.mail_going_out(a, 3, {"kind": "user"})
    finally:
        HELD.reset(held)
    assert ops.counts.mailed("work") == 3


def test_an_agents_mail_to_many_asks(tmp_path, monkeypatch, imap, smtp):
    from test_agents import Model, call, make_agent, say, send, wait_run

    with connected(tmp_path, imap) as c:
        sending(c, smtp)
        state(c).ops.limit_store.set(limits.checked({"recipients": 2}))
        to = "a@example.org, b@example.org, c@example.org"
        Model(monkeypatch, call("send_mail", to=to, subject="Hi", text="Hello"), say("done"))
        mail = {"kind": "node", "ref": "communication.send_mail", "approval": "never"}
        agent = make_agent(c, [mail])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Tell them")
        questions = answered(c, 2)
        wait_run(c, sent["run"])
    # The call's question names the new places; then sending to three asks on its own.
    assert questions[0]["sends"] == addresses("a@example.org", "b@example.org", "c@example.org")
    assert questions[1]["limit"] == {"kind": "recipients", "count": "3"}
    assert questions[1]["can_always"] is False
    assert len(smtp.sent) == 1


# ── Paid services ────────────────────────────────────────────────────────────


def openai_reply(prompt: int, completion: int):
    return sse(
        {"choices": [{"delta": {"content": "Hi"}}]},
        {"choices": [{"delta": {}, "finish_reason": "stop"}]},
        {"choices": [], "usage": {"prompt_tokens": prompt, "completion_tokens": completion}},
        "[DONE]",
    )


def test_a_paid_services_tokens_are_capped_per_day(tmp_path, monkeypatch):
    Service(monkeypatch, openai_reply(700, 300), openai_reply(5, 5))
    counts = Counts(tmp_path / "outgoing.json")
    p = OpenAI("OpenAI", "https://api.openai.com/v1", "key")
    p.budget = Budget("connection:openai", counts, lambda: 1000)
    chat(p)
    assert counts.used("connection:openai") == 1000
    with pytest.raises(ProviderError, match="today's limit of tokens"):
        chat(p)
    # A day later, it starts again.
    counts.wall = lambda: 10**10
    chat(p)
    assert counts.used("connection:openai") == 10


def test_only_a_service_off_this_machine_and_network_counts(tmp_path):
    ops = make_ops(tmp_path / "home")
    ops.connections.add("openai", "OpenAI")
    ops.connections.add("openai", "Box", "http://192.168.1.9:8080/v1")
    paid = {c.name: ops._provider(c) for c in ops.connections.items if c.kind == "openai"}
    assert paid["OpenAI"].budget is not None and paid["Box"].budget is None


def test_a_services_count_is_by_its_address_not_its_connection(tmp_path):
    ops = make_ops(tmp_path / "home")
    first = ops.connections.add("openai", "OpenAI")
    ops.counts.use(ops._provider(first).budget.what, 500)
    # Marked as on this machine, it's still counted, by where it is.
    first = ops.connections.change(first.id, {"local": True})
    assert ops._provider(first).budget.what == "tokens:openai:api.openai.com"
    # Removed and added again, it counts on from today's use.
    ops.connections.remove(first.id)
    again = ops.connections.add("openai", "Work")
    assert ops.counts.used(ops._provider(again).budget.what) == 500
    # Preferences shows each by name.
    ops.accounts.items.append(SimpleNamespace(id="home", name="Home"))
    ops.counts.mail("home", 1)
    ops.counts.mail("gone", 2)
    assert ops.used_today()["names"] == {
        "tokens:openai:api.openai.com": "Work",
        "home": "Home",
        "gone": "gone",  # an account no longer there: its id
    }


def test_paid_searches_are_capped_per_day(tmp_path, monkeypatch):
    from test_web_search import TAVILY

    ops = make_ops(tmp_path / "home", TAVILY)
    ops.limit_store.set(limits.checked({"searches": 1}))
    calls = []

    async def search(query, **kw):
        calls.append(query)
        return []

    monkeypatch.setattr("jig.operations.files.search.search", search)
    asyncio.run(ops.search_web("cats"))
    with pytest.raises(Exception, match="today's limit of paid searches"):
        asyncio.run(ops.search_web("dogs"))
    assert calls == ["cats"]
