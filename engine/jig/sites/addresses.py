"""A site's address (docs/library/sites/a-site.md#what-a-site-holds): checked as Update Site keeps
it, and the other sites at it or on its host whose address is inside it, or it inside theirs
(docs/library/sites/public-server.md#which-site). Without the operations, for
`operations/sites.py`."""

from __future__ import annotations

import ipaddress
import re
from typing import Any
from urllib.parse import unquote, urlsplit

from ..messages import Wrong
from .page_address import PART
from .public import served_at
from .store import Site


def site_address(text: Any) -> str:
    """A site's address as Update Site keeps it, without its last `/`; '' for none. Refused,
    saying why (`Wrong`), for one that isn't an http(s) address of a host, with a path the
    public server can serve under (docs/library/sites/a-site.md#what-a-site-holds)."""
    address = str(text or "").strip().rstrip("/")
    if not address:
        return ""
    if any(c.isspace() for c in address):
        raise Wrong("A site's address has no spaces: {address}", address=address)
    if any(ord(c) < 32 or ord(c) == 127 for c in address):
        raise Wrong("A site's address has no control characters")
    try:
        u = urlsplit(address)
        if u.port == 0:  # one that isn't a port's number is refused by reading it
            raise ValueError(address)
    except ValueError:
        raise Wrong("{address} isn't a web address", address=address) from None
    if u.scheme not in ("https", "http") or not u.netloc:
        raise Wrong("A site's address starts with https:// or http://")
    if "@" in u.netloc:
        raise Wrong("A site's address has no name or password before its host (user@)")
    if u.query or u.fragment or address.endswith(("?", "#")):
        raise Wrong("A site's address has no ? or #: a path after its host, at most")
    host = (u.hostname or "").rstrip(".")
    if not _host(host):
        raise Wrong("{host} isn't a host's name: letters, digits and -, in parts", host=host)
    parts = [unquote(p) for p in u.path.split("/") if p]
    if any(p in (".", "..") or "/" in p or "\\" in p for p in parts):
        raise Wrong("A site's address has no . or .. in its path")
    if any(not PART.fullmatch(p) for p in parts):
        raise Wrong(
            "A site's address's path is letters, digits and . _ ~ -, as a page's is: {path}",
            path=u.path,
        )
    return address


# A host's name, one label of it (RFC 1123), or an IP address.
_LABEL = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")


def _host(host: str) -> bool:
    if not host or len(host) > 253:
        return False
    try:
        ipaddress.ip_address(host.strip("[]"))
        return True
    except ValueError:
        pass
    return all(_LABEL.fullmatch(label) for label in host.lower().split("."))


def nested(s: Site, every: list[Site]) -> list[dict[str, Any]]:
    """The other sites on the same host whose address is inside `s`'s, or `s`'s inside
    theirs (`within`): the public server serves the inner one under its path, so what the
    outer one publishes there isn't read (docs/library/sites/public-server.md#which-site)."""
    host, base = served_at(s.address)
    if not host:
        return []
    out = []
    for o in every:
        oh, ob = served_at(o.address)
        if o.id == s.id or oh != host or ob == base:
            continue
        if base.startswith(f"{ob}/") or ob.startswith(f"{base}/"):
            within = base.startswith(f"{ob}/")
            out.append({"key": o.key, "name": o.name, "address": o.address, "within": within})
    return out


def sharing_address(every: list[Site]) -> dict[str, list[dict[str, str]]]:
    """Each site whose address another has too, by id: the others' keys and names. Only one
    of them is served there (docs/library/sites/public-server.md#which-site);
    a site's address is refused when it's taken, but two from before that are read as they
    are, and said."""
    by: dict[tuple[str, str], list[Site]] = {}
    for s in every:
        at = served_at(s.address)
        if at[0]:
            by.setdefault(at, []).append(s)
    out: dict[str, list[dict[str, str]]] = {}
    for same in by.values():
        for s in same if len(same) > 1 else ():
            out[s.id] = [{"key": o.key, "name": o.name} for o in same if o.id != s.id]
    return out
