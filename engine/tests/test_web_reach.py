"""Where a Web node's request goes (docs/nodes/web.md#this-machine-and-the-local-network): a
cloud's metadata service and link-local addresses refused, this machine and the local network
asked about inside a model's call, by the address as written and by the address a name resolves
to, which the connection is then made to."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

import httpcore2 as httpcore
import httpx2 as httpx
import pytest

from jig import agents, web_reach
from jig.context import CALLING, RUNNING
from jig.web_reach import MACHINE, NETWORK, REFUSED, Guarded, Refused, of_host


@pytest.mark.parametrize(
    ("host", "where"),
    [
        ("169.254.169.254", REFUSED),
        ("[fd00:ec2::254]", REFUSED),
        ("metadata.google.internal", REFUSED),
        ("METADATA.google.internal.", REFUSED),
        ("[::ffff:169.254.169.254]", REFUSED),
        ("[64:ff9b::a9fe:a9fe]", REFUSED),
        ("[2002:a9fe:a9fe::1]", REFUSED),
        ("[::169.254.169.254]", REFUSED),
        ("[::127.0.0.1]", MACHINE),
        ("[::ffff:127.0.0.1]", MACHINE),
        ("[64:ff9b::7f00:1]", MACHINE),
        ("[64:ff9b::c0a8:101]", NETWORK),
        ("[2002:c0a8:101::]", NETWORK),
        ("[::10.0.0.1]", NETWORK),
        ("[fec0::1]", NETWORK),
        ("[64:ff9b::5db8:d822]", None),
        ("[2002:5db8:d822::1]", None),
        ("127.0.0.1", MACHINE),
        ("2130706433", MACHINE),
        ("0x7f000001", MACHINE),
        ("127.1", MACHINE),
        ("localhost", MACHINE),
        ("api.localhost", MACHINE),
        ("[::1]", MACHINE),
        ("0.0.0.0", MACHINE),
        ("192.168.1.1", NETWORK),
        ("10.0.0.5", NETWORK),
        ("100.64.3.4", NETWORK),
        ("[fd12::1]", NETWORK),
        ("router", NETWORK),
        ("nas.local", NETWORK),
        ("printer.home.arpa", NETWORK),
        ("example.com", None),
        ("93.184.216.34", None),
    ],
)
def test_where_an_address_is_as_written(host, where):
    assert of_host(host) == where


class Inner:
    """A network backend that connects nowhere, keeping where it was asked to."""

    def __init__(self):
        self.asked: list[str] = []

    async def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        self.asked.append(host)
        return Any

    async def sleep(self, seconds: float) -> None:
        pass


def resolving(*addresses: str):
    async def resolve(host: str, port: int) -> list[str]:
        return list(addresses)

    return resolve


def connect(backend: Guarded, host: str = "rebind.example", port: int = 80) -> Any:
    return asyncio.run(backend.connect_tcp(host, port))


def in_a_call(asked: list) -> tuple[Any, Any]:
    """A model's call that hasn't been let go ahead, and a node running in it whose operations
    keep what's asked and refuse it."""

    async def ask(shown: str, where: str, ctx: Any) -> None:
        asked.append((shown, where))
        raise RuntimeError("not allowed")

    tool = agents.Tool(key="node:web.read_page", kind="node", ref="web.read_page", label="Read")
    calling = CALLING.set(agents.Calling(tool, {}, False))
    running = RUNNING.set(SimpleNamespace(ops=SimpleNamespace(ask_to_reach_address=ask)))
    return calling, running


def test_a_name_that_resolves_to_this_machine_asks_inside_a_call():
    asked: list = []
    inner = Inner()
    calling, running = in_a_call(asked)
    try:
        with pytest.raises(RuntimeError):
            connect(Guarded(inner, resolving("127.0.0.1")))  # pyright: ignore[reportArgumentType]
    finally:
        CALLING.reset(calling)
        RUNNING.reset(running)
    assert asked == [("rebind.example:80 (127.0.0.1)", MACHINE)]
    assert inner.asked == []  # nothing connected before the answer


def test_a_name_that_resolves_to_a_metadata_address_is_refused_anywhere():
    inner = Inner()
    with pytest.raises(Refused, match="reserved address"):
        connect(Guarded(inner, resolving("93.184.216.34", "169.254.169.254")))  # pyright: ignore[reportArgumentType]
    assert inner.asked == []


def test_the_connection_is_made_to_the_address_checked_never_the_name():
    inner = Inner()
    connect(Guarded(inner, resolving("93.184.216.34")))  # pyright: ignore[reportArgumentType]
    assert inner.asked == ["93.184.216.34"]


def test_outside_a_models_call_the_local_network_is_reached_unasked():
    inner = Inner()
    connect(Guarded(inner, resolving("192.168.1.10")), "nas.example")  # pyright: ignore[reportArgumentType]
    assert inner.asked == ["192.168.1.10"]


def test_a_name_that_doesnt_resolve_fails_to_connect():
    async def fails(host: str, port: int) -> list[str]:
        raise OSError("no such name")

    with pytest.raises(httpcore.ConnectError):
        connect(Guarded(Inner(), fails))  # pyright: ignore[reportArgumentType]


def test_the_web_nodes_requests_are_guarded_and_jigs_own_arent():
    """The real transport of a Web node's request is the guarded one; JIG's own clients (a
    provider, SearXNG the user set up) keep theirs."""
    from jig import web

    tls = web._tls()  # pyright: ignore[reportPrivateUsage]
    transport = web_reach.Transport(tls)
    assert isinstance(transport._pool._network_backend, Guarded)  # pyright: ignore[reportPrivateUsage, reportAttributeAccessIssue]
    plain = web.client(5.0)
    guarded = web.client(5.0, guarded=True)
    assert web_reach.hop in guarded.event_hooks["request"]
    assert web_reach.hop not in plain.event_hooks["request"]


def test_a_guarded_client_honours_the_environments_proxies(monkeypatch):
    """A client made with a transport of its own drops the proxies the environment names, so a
    guarded one is made without, its direct connections then guarded."""
    from jig import web

    for name in ("HTTP_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy", "no_proxy"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example:3128")
    monkeypatch.setenv("NO_PROXY", "internal.example")
    monkeypatch.setattr(web, "TRANSPORT", None)
    c = web.client(5.0, guarded=True)
    direct = c._transport  # pyright: ignore[reportPrivateUsage]
    assert isinstance(direct, web_reach.Transport)
    via = c._transport_for_url(httpx.URL("https://example.com/"))  # pyright: ignore[reportPrivateUsage]
    assert via is not direct and not isinstance(via, web_reach.Transport)
    assert c._transport_for_url(httpx.URL("http://example.com/")) is direct  # pyright: ignore[reportPrivateUsage]
    assert c._transport_for_url(httpx.URL("https://internal.example/")) is direct  # pyright: ignore[reportPrivateUsage]
    # A plain client keeps the proxy too.
    plain = web.client(5.0)
    assert not isinstance(
        plain._transport_for_url(httpx.URL("https://example.com/")), web_reach.Transport
    )  # pyright: ignore[reportPrivateUsage]


def test_a_literal_metadata_address_is_refused_through_a_proxy(monkeypatch):
    from jig import web

    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example:3128")
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.example:3128")
    monkeypatch.setattr(web, "TRANSPORT", None)

    async def go(url: str) -> None:
        async with web.client(5.0, guarded=True) as c:
            await c.get(url)

    for url in (
        "https://169.254.169.254/latest",
        "http://metadata.google.internal/",
        "http://[::ffff:a9fe:a9fe]/",
    ):
        with pytest.raises(Refused, match="reserved address"):
            asyncio.run(go(url))
