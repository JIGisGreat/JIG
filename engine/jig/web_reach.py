"""Where a Web node's request goes (docs/nodes/web.md#this-machine-and-the-local-network): a
cloud's metadata service and link-local addresses are refused to every Web node, and this machine
and the local network are asked about first inside a model's tool call, as a read outside the
files folder is (docs/ai/tools/asking-before-reading.md).

Checked twice, so neither a name nor a redirect gets round it:

- **Each address asked for** (`hop`, on every hop of a redirect): an address however it's
  written, `localhost`, the metadata services' names, and the local network's (`pacing.local`).
- **The address a connection is made to** (`Guarded`, the real transport's network backend): the
  name resolved once, each address it gives checked, and the connection made to the one checked,
  so a name that points at this machine, or answers otherwise a moment later, is caught too.

Tests swap `web.TRANSPORT` for a mock, which makes no connection, and try `Guarded` with a resolver
and a backend of their own."""

from __future__ import annotations

import asyncio
import ipaddress
import socket
import ssl
from collections.abc import Awaitable, Callable, Iterable
from typing import Any, cast

import httpcore2 as httpcore
import httpx2 as httpx

from .context import CALLING, RUNNING
from .messages import Said
from .pacing import local, site_of

# A cloud's metadata services, which give a server's credentials to whoever asks from it, and
# link-local addresses, where they live: refused to every Web node.
REFUSED_NETS = tuple(
    ipaddress.ip_network(n)
    for n in ("169.254.0.0/16", "fe80::/10", "fd00:ec2::254/128", "100.100.100.200/32")
)
REFUSED_NAMES = (
    "metadata",
    "metadata.google.internal",
    "metadata.goog",
    "instance-data",
    "instance-data.ec2.internal",
)
# The shared address space carriers give homes (RFC 6598), which `is_private` leaves out.
CARRIER = ipaddress.ip_network("100.64.0.0/10")

MACHINE = "machine"
NETWORK = "network"
REFUSED = "refused"


class Refused(Said, Exception):
    """A request to an address no Web node reaches, or one the user didn't allow."""


# The IPv6 addresses that carry an IPv4 one, which a gateway or a stack connects to: NAT64's
# (RFC 6052), 6to4's (the 32 bits after 2002::/16), and the old IPv4-compatible and the mapped.
NAT64 = ipaddress.ip_network("64:ff9b::/96")
SIX_TO_FOUR = ipaddress.ip_network("2002::/16")
SITE_LOCAL = ipaddress.ip_network("fec0::/10")


def _inner(ip: ipaddress.IPv6Address) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    """The IPv4 address an IPv6 one wraps, or the address itself."""
    if ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    raw = ip.packed
    if ip in NAT64 or (int(ip) >> 32 == 0 and int(ip) > 1):  # `::a.b.c.d`, not `::` or `::1`
        return ipaddress.IPv4Address(raw[12:])
    if ip in SIX_TO_FOUR:
        return ipaddress.IPv4Address(raw[2:6])
    return ip


def of_address(address: str) -> str | None:
    """Where an IP address is: `REFUSED` (metadata, link-local), `MACHINE` (loopback, or
    unspecified, which reaches this machine), `NETWORK` (private), or None for elsewhere."""
    try:
        ip = ipaddress.ip_address(address.split("%")[0])
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address):
        ip = _inner(ip)
    if any(ip in n for n in REFUSED_NETS):
        return REFUSED
    if ip.is_loopback or ip.is_unspecified:
        return MACHINE
    if ip.is_private or ip in CARRIER or ip in SITE_LOCAL or ip.is_reserved or ip.is_multicast:
        return NETWORK
    return None


def of_host(host: str) -> str | None:
    """Where a host is as it's written, without resolving it: an address however it's spelled
    (`2130706433` is `127.0.0.1`), `localhost`, a metadata service's name, or a local network's
    name (`pacing.local`: without a dot, or ending `.local`, `.lan`…)."""
    site = site_of(host)
    if not site:
        return None
    if site in REFUSED_NAMES:
        return REFUSED
    if site == "localhost" or site.endswith(".localhost"):
        return MACHINE
    found = of_address(site)
    if found is not None:
        return found
    try:
        ipaddress.ip_address(site)
        return None  # an address elsewhere
    except ValueError:
        return NETWORK if local(site) else None


async def reach(shown: str, where: str | None) -> None:
    """A request to an address (`shown`, as the user reads it), found to be `where`: refused
    for metadata and link-local; for this machine or the local network, asked about first inside
    a model's tool call that hasn't been let go ahead already, under the tool's setting
    (`Operations.ask_to_reach_address`). A workflow the user runs reaches them as they set it
    up."""
    if where == REFUSED:
        raise Refused("{shown} is a reserved address that Web nodes don't reach", shown=shown)
    if where not in (MACHINE, NETWORK):
        return
    calling = CALLING.get()
    ctx = RUNNING.get()
    if calling is None or calling.cleared or ctx is None:
        return
    await ctx.ops.ask_to_reach_address(shown, where, ctx)


async def hop(request: httpx.Request) -> None:
    """A request on its way, each hop of a redirect too (a client's request hook): refused or
    asked about by its host as written."""
    from .web import shown

    await reach(shown(str(request.url)), of_host(request.url.host))


Resolve = Callable[[str, int], Awaitable[list[str]]]


async def resolve(host: str, port: int) -> list[str]:
    """The addresses a name resolves to, as the system's resolver gives them, in its order."""
    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return list(dict.fromkeys(str(info[4][0]) for info in infos))


class Guarded(httpcore.AsyncNetworkBackend):
    """A network backend that resolves each name itself, refuses or asks about where it
    leads (`reach`), and connects to the address it checked, never resolving it again."""

    def __init__(
        self, inner: httpcore.AsyncNetworkBackend | None = None, resolver: Resolve = resolve
    ):
        self.inner: httpcore.AsyncNetworkBackend = inner or cast(
            "httpcore.AsyncNetworkBackend", httpcore.AnyIOBackend()
        )
        self.resolver = resolver

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable[Any] | None = None,
    ) -> httpcore.AsyncNetworkStream:
        try:
            addresses = await self.resolver(host, port)
        except OSError as e:
            raise httpcore.ConnectError(str(e)) from e
        if not addresses:
            raise httpcore.ConnectError(f"{host} resolves to no address")
        places = dict(zip(addresses, map(of_address, addresses), strict=True))
        # Refused before anything, then this machine before the local network.
        for where in (REFUSED, MACHINE, NETWORK):
            found = next((a for a, w in places.items() if w == where), None)
            if found is not None:
                await reach(f"{host}:{port}" + ("" if found == host else f" ({found})"), where)
                break
        error: Exception | None = None
        for address in addresses:
            try:
                return await self.inner.connect_tcp(
                    address, port, timeout, local_address, socket_options
                )
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as e:
                error = e
        assert error is not None
        raise error

    async def connect_unix_socket(
        self, path: str, timeout: float | None = None, socket_options: Iterable[Any] | None = None
    ) -> httpcore.AsyncNetworkStream:
        raise httpcore.ConnectError("Web nodes don't connect to sockets")

    async def sleep(self, seconds: float) -> None:
        await self.inner.sleep(seconds)


class Transport(httpx.AsyncHTTPTransport):
    """The real transport for a Web node's requests, its connections made through `Guarded`."""

    def __init__(self, tls: ssl.SSLContext):
        super().__init__(verify=tls)
        self._pool = httpcore.AsyncConnectionPool(ssl_context=tls, network_backend=Guarded())


def guard(client: httpx.AsyncClient, tls: ssl.SSLContext) -> None:
    """Make a client's direct connections go through `Transport`, given a client made without a
    transport of its own. Such a client mounts the proxies the environment names (`HTTPS_PROXY`,
    `HTTP_PROXY`, `ALL_PROXY` and `NO_PROXY`) as httpx reads them, and a transport passed to
    it would have dropped them. A request through a proxy is checked by its address as written
    (`hop`: a literal address, `localhost` and a metadata service's name are refused or asked
    about, however it's proxied), and the proxy resolves the rest; every other request, a host
    `NO_PROXY` names too, is checked as it connects."""
    client._transport = Transport(tls)  # pyright: ignore[reportPrivateUsage]
