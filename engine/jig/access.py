"""Who the engine answers (docs/architecture/deployment/access.md#access), before sign-in is checked
(`account/gate.py`). Sign-in can be off, so these checks keep a browser on this machine from
being used by other sites, in two ways:

- **DNS rebinding:** a website whose own name resolves to 127.0.0.1 gets the browser to treat
  JIG as part of that site. The browser still sends the site's name as `Host`, so requests
  are answered only for names JIG knows: loopback names, the address it listens on, and
  `JIG_ALLOWED_HOSTS` (for a domain name in front of it, real or local).
- **Cross-site requests:** any page can send a form or open a WebSocket to 127.0.0.1. The browser
  says which page sent it in `Origin`, so changes and WebSockets are taken only from JIG's own
  pages: the origin the request was sent to (scheme, name and port, as `Host` gives them), the
  dev server's (`JIG_DEV_EDITOR`), and the names in `JIG_ALLOWED_HOSTS`, on the port given with
  one, or without one on JIG's own port, or 443 over HTTPS from a proxy. A name alone isn't
  enough: every other server on `localhost`, or on the name, shares it.

And JIG's own web nodes (`web.py`) mark every request they send, so the engine refuses those
whatever name they use: a workflow or an agent reaching the API would get round what its nodes
are held to, such as an agent answering its own approvals.

`JIG_ALLOWED_HOSTS` is read at startup from the system's environment alone: names separated by
commas or spaces, with or without a port (a page there on JIG's own port, or only on that one);
`*` turns the checks off (only behind something else that checks).

Behind a reverse proxy every request comes from the proxy's address, so the sign-in's waits and
blocks, the sessions' list and the log would all see the one address. `JIG_TRUSTED_PROXIES`
names the proxies (addresses or networks) whose `X-Forwarded-For` and `X-Forwarded-Proto` are
believed; unset, this machine's own (`proxied`). Never `*`: uvicorn's "any" takes the leftmost
address, the one the client wrote, so anyone could name any address. Nor a network as wide as
nearly everyone (`too_wide`), which would be the same."""

from __future__ import annotations

import ipaddress
import json
import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any, cast
from urllib.parse import urlsplit

from starlette.types import ASGIApp
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from .process import loopback

ALLOWED_HOSTS = "JIG_ALLOWED_HOSTS"
TRUSTED_PROXIES = "JIG_TRUSTED_PROXIES"
# Trusted when JIG_TRUSTED_PROXIES is unset or empty: a proxy on this machine, as uvicorn has it.
LOCAL_PROXIES = ["127.0.0.1", "::1"]
# Requests that only read: no Origin check, as browsers don't let other sites read the answers.
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
DEFAULT_PORTS = {"http": 80, "https": 443}
# A WebSocket's scheme, as the page that opened it has it.
PAGE_SCHEMES = {"ws": "http", "wss": "https"}
# The header every request from a web node carries (`web.headers`), set after the node's own.
FROM_NODE = "JIG-Node-Request"
# A proxy's headers, believed only from `JIG_TRUSTED_PROXIES`.
FORWARDED = (b"x-forwarded-for", b"x-forwarded-proto")
# On everything the engine sends (`framed`), as the public server's pages have them.
CSP = b"content-security-policy"
HEADERS = (
    (CSP, b"frame-ancestors 'self'"),
    (b"x-content-type-options", b"nosniff"),
    # An address may hold a page's key (`account/page_key.py`): it's never sent on as a referrer.
    (b"referrer-policy", b"no-referrer"),
)


def hostname(value: str) -> str:
    """The name in a `Host` value or an origin, without port or brackets, lower-case; none for one
    with a user's name (`evil.com@localhost`), which neither ever has."""
    if "://" not in value:
        value = f"//{value}"
    try:
        parts = urlsplit(value.strip())
    except ValueError:
        return ""
    return "" if "@" in parts.netloc else (parts.hostname or "").rstrip(".")


def origin_of(value: str, scheme: str = "http") -> tuple[str, str, int] | None:
    """An origin, or a `Host` value reached by `scheme`, as (scheme, name, port), the port
    filled in from the scheme; None for one that isn't (such as `null`)."""
    if "://" not in value:
        value = f"{scheme}://{value}"
    try:
        parts = urlsplit(value.strip())
        port = parts.port or DEFAULT_PORTS.get(parts.scheme.lower())
    except ValueError:
        return None
    if "@" in parts.netloc:
        return None
    name = (parts.hostname or "").rstrip(".")
    return (parts.scheme.lower(), name, port) if name and port else None


def port_of(value: str) -> int | None:
    try:
        return urlsplit(value if "://" in value else f"//{value}").port
    except ValueError:
        return None


def _listed_proxies(environ: Mapping[str, str]) -> list[str]:
    return [n for n in re.split(r"[\s,]+", environ.get(TRUSTED_PROXIES, "")) if n]


# The widest network `JIG_TRUSTED_PROXIES` takes, by IP version, and the widest of one that holds
# addresses beyond private networks: a proxy is one machine, or a few on a network of one's own.
WIDEST = {4: 8, 6: 32}
WIDEST_PUBLIC = {4: 24, 6: 48}
# IPv6 ranges that hold IPv4 addresses in their last 32 bits: IPv4-mapped and NAT64's.
MAPPED = (ipaddress.IPv6Network("::ffff:0:0/96"), ipaddress.IPv6Network("64:ff9b::/96"))


def too_wide(name: str) -> bool:
    """Whether a proxy named is `*`, or a network so wide it would believe nearly anyone: shorter
    than a /8 (IPv4) or a /32 (IPv6), or holding public addresses and shorter than a /24 or a
    /48."""
    if name == "*":
        return True
    try:
        net = ipaddress.ip_network(name, strict=False)
    except ValueError:
        return False
    if isinstance(net, ipaddress.IPv6Network):
        # An IPv4 range written in IPv6 is the range it covers: ::ffff:0:0/96 is 0.0.0.0/0.
        for tail in MAPPED:
            if tail.subnet_of(net):
                return True  # holds every IPv4 address
            if net.subnet_of(tail):
                return too_wide(
                    f"{ipaddress.IPv4Address(int(net.network_address) & 0xFFFFFFFF)}"
                    f"/{max(net.prefixlen - 96, 0)}"
                )
    if net.prefixlen < WIDEST[net.version]:
        return True
    own = net.is_private or net.is_loopback or net.is_link_local
    return not own and net.prefixlen < WIDEST_PUBLIC[net.version]


def trusted_proxies(environ: Mapping[str, str]) -> list[str]:
    """The proxies named, `*` and networks too wide left out."""
    return [n for n in _listed_proxies(environ) if not too_wide(n)] or LOCAL_PROXIES


def proxies_warning(environ: Mapping[str, str]) -> str | None:
    """What the log says at start about a `*`, or a network too wide, left out."""
    refused = [n for n in _listed_proxies(environ) if too_wide(n)]
    if not refused:
        return None
    return (
        f"{TRUSTED_PROXIES} can't be *, or a network as wide as {', '.join(refused)}, which "
        "would believe any address a browser makes up: it's left out. Name the proxy's own "
        'address, the one the log\'s "Signed in, from …" names'
    )


def proxied(
    inner, environ: Mapping[str, str], untrusted: Callable[[str], None] = lambda _: None
) -> ASGIApp:
    """ASGI middleware taking the client's address and scheme from a trusted proxy's
    `X-Forwarded-For` and `X-Forwarded-Proto`, the rightmost address it didn't add itself.
    `untrusted` is told, once, the address of a peer that sent them but isn't trusted: a proxy
    left out of `JIG_TRUSTED_PROXIES`, which makes every visitor one address to sign-in's
    waits."""
    # uvicorn's own types for the same ASGI shapes.
    headers = ProxyHeadersMiddleware(inner, trusted_hosts=trusted_proxies(environ))
    told = False

    async def asgi(scope, receive, send):
        nonlocal told
        if not told and scope["type"] in ("http", "websocket"):
            peer = (scope.get("client") or ("", 0))[0]
            sent = any(n in FORWARDED for n, _ in scope.get("headers") or [])
            if sent and peer and peer not in headers.trusted_hosts:
                told = True
                untrusted(peer)
        return await headers(scope, receive, send)

    return cast(ASGIApp, asgi)


def unencrypted(scope: Any) -> bool:
    """Whether a request crossed the network over plain HTTP (docs/architecture/safeguards/
    automated-attacks.md#https): its scheme, after a trusted proxy's `X-Forwarded-Proto`, is
    `http` or `ws`, the browser named a host that isn't this machine, and the client's address is
    another machine's. So a TLS proxy in front, a browser on `localhost` (an SSH tunnel's too) and
    a client that isn't an address (a test's) are never warned of."""
    if scope.get("scheme") not in ("http", "ws"):
        return False
    client = (scope.get("client") or ("", 0))[0] or ""
    try:
        if ipaddress.ip_address(client).is_loopback:
            return False
    except ValueError:
        return False
    host = dict(scope.get("headers") or []).get(b"host", b"").decode("latin-1")
    return not loopback(hostname(host) or "localhost")


def https_warning(host: str) -> str | None:
    """What the start-up warning adds when the engine listens beyond this machine: a browser
    reaching it over plain HTTP sends the password and everything else readable."""
    if loopback(host):
        return None
    return (
        "Over plain HTTP, a browser on another machine that reaches it sends the password, the "
        "codes and everything it shows across the network unencrypted: put a reverse proxy with "
        f"HTTPS in front, and have JIG listen on 127.0.0.1 (in a container, publish the port on "
        f"127.0.0.1 only, as compose.yaml does) rather than {host}."
    )


def untrusted_warning(peer: str) -> str:
    """What the log says, once, when a peer JIG doesn't believe sends a proxy's headers."""
    return (
        f"{peer} sent a proxy's X-Forwarded-For, which JIG doesn't believe from it, so every "
        f"visitor through it counts as {peer} and wrong sign-ins from any of them can block all: "
        f"if it's your proxy, add {peer} to {TRUSTED_PROXIES}"
    )


def framed(inner):
    """ASGI middleware sending `HEADERS` with every response: no other site's page frames JIG's
    (clickjacking an approval with sign-in off), and a browser takes what's sent as the type JIG
    names. A response's own policy is kept beside it: a browser holds to both."""

    async def asgi(scope, receive, send):
        if scope["type"] != "http":
            return await inner(scope, receive, send)

        async def sending(message):
            if message["type"] == "http.response.start":
                own = {n.lower() for n, _ in message.get("headers") or []}
                extra = [(n, v) for n, v in HEADERS if n not in own or n == CSP]
                message = {**message, "headers": [*(message.get("headers") or []), *extra]}
            await send(message)

        return await inner(scope, receive, sending)

    return asgi


def own_ports(sent_to: tuple[str, str, int] | None, scheme: str, port: int) -> set[int]:
    """The ports a page on a name listed without one may be on: the port the request was sent to,
    the one JIG listens on, and over HTTPS (only ever a proxy's) its default. Any other on that
    name is another program's, which must be listed with its port to count."""
    ports = {p for p in (port, sent_to[2] if sent_to else 0) if p}
    if PAGE_SCHEMES.get(scheme, scheme) == "https":
        ports.add(DEFAULT_PORTS["https"])
    return ports


class Access:
    """`environ` is the system's: the names it answers to are never Preferences' (`environment.
    SYSTEM_ONLY`)."""

    def __init__(self, environ: Mapping[str, str], extra: Iterable[str] = ()):
        listed = [n for n in re.split(r"[\s,]+", environ.get(ALLOWED_HOSTS, "")) if n]
        self.any = "*" in listed
        self.names = {hostname(n) for n in listed if n != "*"} | {hostname(n) for n in extra}
        # name -> the ports its pages may be on, or None for JIG's own (`own_ports`).
        self.pages: dict[str, set[int] | None] = {}
        for n in [n for n in listed if n != "*"] + list(extra):
            port, ports = port_of(n), self.pages.get(hostname(n), set())
            self.pages[hostname(n)] = None if port is None or ports is None else ports | {port}
        # The dev server's pages, while developing.
        dev = origin_of(environ.get("JIG_DEV_EDITOR", ""))
        self.origins = {dev} if dev else set()
        # A specific address it listens on (a LAN address, say) is how it's reached.
        listen = hostname(environ.get("JIG_HOST", "127.0.0.1"))
        if listen not in ("0.0.0.0", "::", ""):
            self.names.add(listen)
        self.names.discard("")

    def host_allowed(self, host: str) -> bool:
        name = hostname(host)
        return self.any or loopback(name) or name in self.names

    def origin_allowed(
        self, origin: str | None, host: str, scheme: str = "http", port: int = 0
    ) -> bool:
        """Whether a page on `origin` is one of JIG's own, for a request to `host` by `scheme`, on
        JIG's `port`. A request with no Origin didn't come from a web page (a script, curl):
        allowed."""
        if origin is None or self.any:
            return True
        page = origin_of(origin)
        if page is None:
            return False
        sent_to = origin_of(host, PAGE_SCHEMES.get(scheme, scheme))
        if page == sent_to or page in self.origins:
            return True
        if page[1] not in self.pages:
            return False
        ports = self.pages[page[1]]
        return page[2] in (ports if ports is not None else own_ports(sent_to, scheme, port))

    def refusal(
        self,
        host: str,
        origin: str | None,
        method: str,
        from_node: bool = False,
        scheme: str = "http",
        port: int = 0,
    ) -> str | None:
        """Why a request is refused, or None."""
        if from_node:
            return (
                "JIG's web nodes don't send requests to JIG itself: use its own nodes, which "
                "keep to approvals and the log."
            )
        if not self.host_allowed(host):
            return (
                f"JIG doesn't answer to the name “{hostname(host) or host}”. Use localhost, "
                f"or add the name to {ALLOWED_HOSTS} when starting the engine."
            )
        if method not in SAFE_METHODS and not self.origin_allowed(origin, host, scheme, port):
            return f"Refused a request from a page on {origin}, which isn't JIG's editor."
        return None

    def middleware(self, inner):
        """ASGI middleware applying `refusal` to every request and WebSocket."""

        async def asgi(scope, receive, send):
            if scope["type"] not in ("http", "websocket"):
                return await inner(scope, receive, send)
            headers = dict(scope.get("headers") or [])
            host = headers.get(b"host", b"").decode("latin-1")
            origin = headers.get(b"origin")
            method = scope.get("method", "GET") if scope["type"] == "http" else "WEBSOCKET"
            why = self.refusal(
                host,
                origin.decode("latin-1") if origin else None,
                method,
                FROM_NODE.lower().encode() in headers,
                scope.get("scheme", "http"),
                (scope.get("server") or ("", 0))[1] or 0,
            )
            if why is None:
                return await inner(scope, receive, send)
            if scope["type"] == "websocket":
                await receive()  # websocket.connect
                await send({"type": "websocket.close", "code": 4403, "reason": why[:120]})
                return
            body = json.dumps({"detail": why}, ensure_ascii=False).encode()
            await send(
                {
                    "type": "http.response.start",
                    "status": 403,
                    "headers": [
                        (b"content-type", b"application/json; charset=utf-8"),
                        (b"content-length", str(len(body)).encode()),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})

        return asgi
