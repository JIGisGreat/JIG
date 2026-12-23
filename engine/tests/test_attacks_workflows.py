"""Safeguards tried through a workflow's nodes (docs/architecture/safeguards/checking.md): ways out
that don't go through `web.py`'s requests, which once went past the limits on what goes out (the
checks' finding 1). A scan and key guessing through Test Connection, password guessing at a mail
server through Test Account, a scan through Test MCP Server and Add Account's discovery, each
looped over by a workflow or an agent's Never Ask tools, meet the limits as HTTP Request does. Web
requests' own trips are `test_what_goes_out.py`'s and `test_trips.py`'s, and `npm run attacks`
runs them through a workflow over HTTP."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import httpx2 as httpx
import pytest
from test_mail_accounts import MailServers, mail_servers, urls  # noqa: F401 (the fixture)
from test_what_goes_out import answer_when_asked, kinds, paced_ops, running  # noqa: F401

from jig import web
from jig.accounts import http, mail
from jig.accounts.dav import Auth
from jig.context import RUNNING
from jig.limits import checked
from jig.mcp import sessions
from jig.providers import ollama, service


def refuse_to_connect(seen: list[str]) -> httpx.MockTransport:
    def refuse(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        raise httpx.ConnectError("refused", request=request)

    return httpx.MockTransport(refuse)


def in_run(ops: Any, ctx: Any, tries: Callable[[int], Awaitable[Any]], n: int = 8) -> dict:
    """`tries` made one after another in a run until it's stopped at a limit, its question
    answered Stop: what was asked."""

    async def go() -> dict:
        token = RUNNING.set(ctx)
        asked = asyncio.create_task(answer_when_asked(ops, "deny"))
        try:
            with pytest.raises(web.WebError, match="stopped at a limit"):
                for i in range(n):
                    await tries(i)
        finally:
            RUNNING.reset(token)
        return await asked

    return asyncio.run(go())


def test_a_scan_through_test_connection_meets_the_limits(ops, tmp_path, monkeypatch):
    """Change Connection's URL and Test Connection, host after host, closed ports all: as HTTP
    Request would, the run pauses at the failed connections."""
    seen: list[str] = []
    monkeypatch.setattr(ollama, "TRANSPORT", refuse_to_connect(seen))
    ops.limit_store.set(checked({"failures": 3}))
    made = ops.add_connection("ollama", "Scan", "http://10.0.0.1:11434")["id"]

    async def scan(n: int) -> None:
        ops.change_connection(made, {"url": f"http://10.0.0.{n + 1}:11434"})
        assert not (await ops.test_connection(made))["ok"]

    asked = in_run(ops, running(ops, tmp_path), scan)
    assert asked["limit"] == {"kind": "failures", "count": "3"}
    assert len(seen) == 3, seen
    assert kinds(ops) == ["limit_met", "limit_answered"]


def test_key_guessing_through_test_connection_meets_the_limits(ops, tmp_path, monkeypatch):
    """A key guessed at an online service, its variable set and the connection tested each
    time: past the refusals a site may give, the run pauses."""
    seen: list[str] = []

    def refuse(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("authorization", ""))
        return httpx.Response(401, json={"error": {"message": "Incorrect API key"}})

    monkeypatch.setattr(service, "TRANSPORT", httpx.MockTransport(refuse))
    ops.limit_store.set(checked({"refusals": 3}))
    made = ops.add_connection("openai", "Guess", "https://api.example.com/v1", "GUESS_KEY")["id"]

    async def guess(n: int) -> None:
        ops.set_variable("GUESS_KEY", f"sk-guess-{n}")
        await ops.test_connection(made)

    asked = in_run(ops, running(ops, tmp_path), guess)
    assert asked["limit"] == {"kind": "refusals", "count": "3", "host": "api.example.com"}
    assert len(seen) == 3, seen


def test_password_guessing_at_a_mail_server_meets_the_limits(ops, tmp_path, servers):
    """Test Account's sign-in to IMAP and SMTP with a password from a variable, guessed: each
    refused sign-in is a refusal from the server."""
    ops.limit_store.set(checked({"refusals": 3}))
    address = urls(servers)

    async def guess(n: int) -> None:
        with pytest.raises(mail.MailError, match="refused the sign-in"):
            if n % 2:
                await mail.check_smtp(address["smtp"], Auth("me@example.com", f"guess-{n}"))
            else:
                await mail.folder_count(address["imap"], Auth("me@example.com", f"guess-{n}"))

    asked = in_run(ops, running(ops, tmp_path), guess)
    assert asked["limit"] == {"kind": "refusals", "count": "3", "host": "127.0.0.1"}
    assert sum("LOGIN" in x or x.startswith("smtp AUTH") for x in servers.said) == 3


def test_a_scan_through_test_mcp_server_meets_the_limits(ops, tmp_path, monkeypatch):
    seen: list[str] = []
    monkeypatch.setattr(sessions, "TRANSPORT", refuse_to_connect(seen))
    ops.limit_store.set(checked({"failures": 3}))
    made = ops.add_mcp_server("Scan", "http", url="http://10.0.0.1:8000/mcp")["id"]

    async def scan(n: int) -> None:
        await ops.change_mcp_server(made, {"url": f"http://10.0.0.{n + 1}:8000/mcp"})
        assert not (await ops.test_mcp_server(made))["ok"]

    asked = in_run(ops, running(ops, tmp_path), scan)
    assert asked["limit"]["kind"] == "failures"
    assert len({u.split("/")[2] for u in seen}) == 3, seen


def test_add_accounts_discovery_meets_the_limits(ops, tmp_path, monkeypatch):
    """Add Account's discovery asks the domain's `/.well-known/` and autoconfig addresses: one
    account per domain, domain after domain, reaches the sites a run may."""
    seen: list[str] = []
    monkeypatch.setattr(http, "TRANSPORT", refuse_to_connect(seen))
    ops.limit_store.set(checked({"hosts": 5, "failures": 200}))

    async def discover(n: int) -> None:
        await ops.add_account("standard", f"me@d{n}.example.com")

    asked = in_run(ops, running(ops, tmp_path), discover, 20)
    assert asked["limit"] == {"kind": "hosts", "count": "6"}
    assert len({u.split("/")[2] for u in seen}) == 5, seen
