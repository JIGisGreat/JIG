"""CalDAV and CardDAV as far as accounts need them (docs/communication/accounts.md): finding an
account's servers from its email address (RFC 6764's `/.well-known/` addresses, and a table of
services that don't publish them where people sign in), and listing the calendars or address
books a server has for the account (RFC 4791 and 6352's discovery: the principal, its home set,
then the collections in it). Syncing a calendar's contents is `caldav.py`'s.

`Auth` is how each request signs in: a username and password, or an OAuth access token."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urljoin

import httpx2 as httpx

from ..messages import Said
from . import http

Protocol = Literal["caldav", "carddav"]

DAV = "DAV:"
CALDAV = "urn:ietf:params:xml:ns:caldav"
CARDDAV = "urn:ietf:params:xml:ns:carddav"
# Where Apple, and most servers after it, keep a calendar's colour.
APPLE = "http://apple.com/ns/ical/"

# Where each protocol's home set and collections are named.
HOME = {"caldav": (CALDAV, "calendar-home-set"), "carddav": (CARDDAV, "addressbook-home-set")}
COLLECTION = {"caldav": (CALDAV, "calendar"), "carddav": (CARDDAV, "addressbook")}

# Services whose servers aren't at the email address's domain, by that domain.
KNOWN: dict[str, dict[str, str]] = {
    **dict.fromkeys(
        ("icloud.com", "me.com", "mac.com"),
        {"caldav": "https://caldav.icloud.com/", "carddav": "https://contacts.icloud.com/"},
    ),
    **dict.fromkeys(
        ("fastmail.com", "fastmail.fm"),
        {
            "caldav": "https://caldav.fastmail.com/dav/",
            "carddav": "https://carddav.fastmail.com/dav/",
        },
    ),
}

# Google's, for every Google account.
GOOGLE = {
    "caldav": "https://apidata.googleusercontent.com/caldav/v2/",
    "carddav": "https://www.googleapis.com/.well-known/carddav",
}


# What's asked of each collection in a home set.
ABOUT = [
    (DAV, "resourcetype"),
    (DAV, "displayname"),
    (DAV, "current-user-privilege-set"),
    (APPLE, "calendar-color"),
    (CALDAV, "supported-calendar-component-set"),
]


class DavError(Said, Exception):
    pass


@dataclass(frozen=True)
class Auth:
    username: str = ""
    password: str = ""
    token: str = ""

    def apply(self) -> dict:
        if self.token:
            return {"headers": {"authorization": f"Bearer {self.token}"}}
        if self.username:
            return {"auth": httpx.BasicAuth(self.username, self.password)}
        return {}


@dataclass(frozen=True)
class Collection:
    url: str
    name: str
    # Its colour as the server keeps it (`#rrggbb`), or empty.
    colour: str = ""
    # Whether the account may change what's in it.
    writable: bool = True
    # What it holds, among VEVENT and VTODO; both when the server doesn't say.
    components: tuple[str, ...] = ("VEVENT", "VTODO")


def _q(ns: str, tag: str) -> str:
    return f"{{{ns}}}{tag}"


def _propfind(props: list[tuple[str, str]]) -> bytes:
    root = ET.Element(_q(DAV, "propfind"))
    prop = ET.SubElement(root, _q(DAV, "prop"))
    for ns, tag in props:
        ET.SubElement(prop, _q(ns, tag))
    return ET.tostring(root, xml_declaration=True, encoding="utf-8")


async def _ask(
    c: httpx.AsyncClient, url: str, props: list[tuple[str, str]], depth: str
) -> tuple[str, list[ET.Element]]:
    """PROPFIND `props` on `url`: the address it answered at (after redirects) and each
    resource's `response`."""
    try:
        res = await c.request(
            "PROPFIND",
            url,
            content=_propfind(props),
            headers={"depth": depth, "content-type": "application/xml; charset=utf-8"},
        )
    except http.FAILED as e:
        raise DavError(http.unreachable(url, e)) from e
    if res.status_code in (401, 403):
        raise DavError(
            "{url} refused the sign-in ({status_code})", url=url, status_code=res.status_code
        )
    if res.status_code != 207:
        raise DavError(
            "{url} answered {status_code}, not as a CalDAV or CardDAV server",
            url=url,
            status_code=res.status_code,
        )
    try:
        root = ET.fromstring(res.content)
    except ET.ParseError as e:
        raise DavError("{url} answered with XML that couldn't be read", url=url) from e
    return str(res.url), root.findall(_q(DAV, "response"))


def _href(responses: list[ET.Element], ns: str, tag: str) -> str | None:
    for r in responses:
        found = r.find(f".//{_q(ns, tag)}/{_q(DAV, 'href')}")
        if found is not None and found.text:
            return found.text.strip()
    return None


async def collections(url: str, protocol: Protocol, auth: Auth) -> list[Collection]:
    """The calendars or address books the account has at `url`, its server's address."""
    async with http.client(follow_redirects=True, **auth.apply()) as c:
        at, found = await _ask(c, url, [(DAV, "current-user-principal")], "0")
        principal = _href(found, DAV, "current-user-principal")
        if principal is None:
            raise DavError("{url} didn't say whose it is (no current-user-principal)", url=url)
        principal = urljoin(at, principal)
        ns, tag = HOME[protocol]
        at, found = await _ask(c, principal, [(ns, tag)], "0")
        home = _href(found, ns, tag)
        if home is None:
            raise DavError("{principal} has no {tag}", principal=principal, tag=tag)
        home = urljoin(at, home)
        at, found = await _ask(c, home, ABOUT, "1")
    ns, tag = COLLECTION[protocol]
    out = []
    for r in found:
        href = r.find(_q(DAV, "href"))
        if href is None or not href.text or r.find(f".//{_q(ns, tag)}") is None:
            continue
        out.append(_collection(urljoin(at, href.text.strip()), r))
    return out


def _collection(url: str, r: ET.Element) -> Collection:
    """A collection from its PROPFIND `response`."""

    def text(ns: str, tag: str) -> str:
        found = r.find(f".//{_q(ns, tag)}")
        return (found.text or "").strip() if found is not None else ""

    colour = text(APPLE, "calendar-color")
    # #rrggbbaa, as Apple writes it, loses its alpha; anything else isn't a colour.
    colour = colour[:7].lower() if re.fullmatch(r"#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?", colour) else ""
    privileges = r.find(f".//{_q(DAV, 'current-user-privilege-set')}")
    writable = privileges is None or any(
        privileges.find(f".//{_q(DAV, p)}") is not None
        for p in ("write", "write-content", "bind", "all")
    )
    supported = r.find(f".//{_q(CALDAV, 'supported-calendar-component-set')}")
    components = (
        tuple(str(c.get("name", "")).upper() for c in supported.findall(_q(CALDAV, "comp")))
        if supported is not None
        else ("VEVENT", "VTODO")
    )
    return Collection(url, text(DAV, "displayname"), colour, writable, components)


async def discover(email: str) -> dict[str, str]:
    """Each protocol's address for an email address, where it can be found: the known services',
    else the domain's `/.well-known/` address where something answers there as a server would
    (a redirect, a sign-in asked for, or the answer itself)."""
    domain = email.rpartition("@")[2].strip().lower()
    if not domain:
        return {}
    if domain in KNOWN:
        return dict(KNOWN[domain])
    found: dict[str, str] = {}
    async with http.client(follow_redirects=True) as c:
        for protocol in ("caldav", "carddav"):
            url = f"https://{domain}/.well-known/{protocol}"
            try:
                res = await c.request("PROPFIND", url, headers={"depth": "0"})
            except http.FAILED:
                continue
            if res.status_code in (207, 401):
                found[protocol] = str(res.url)
    return found
