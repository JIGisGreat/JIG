"""Syncing a CalDAV calendar's contents (RFC 4791, docs/communication/calendar.md#syncing), or a
CardDAV address book's (RFC 6352, `protocol="carddav"`, the same requests but its multiget): what
changed since a sync token (RFC 6578's sync-collection), or every resource's ETag where the
server has no tokens or has forgotten one; the changed ones' iCalendar, many to a request
(calendar-multiget); an address book's answers read only so far (`MOST_ANSWER`); and PUT and DELETE,
each with the ETag it was read at, so a change made on the server meanwhile is a `Conflict`
rather than lost.

A resource is named by its `href`, its path on the server, unquoted, as `changes` gives it."""

from __future__ import annotations

import re
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from urllib.parse import quote, unquote, urljoin, urlsplit

import httpx2 as httpx

from . import http
from .dav import CALDAV, CARDDAV, DAV, Auth, DavError, Protocol, _q

# Resources fetched in one calendar-multiget.
BATCH = 100
# The most an address book's answer is read to, in bytes. A multiget's (`fetch`) past it stops
# being read, and the contacts asked for are asked again in halves; one alone past it is too
# big. Well over a contact's own limit (`contacts.vcard.MOST_CARD`), so one within it always
# fits. A list of what's in the address book (`changes`) past it fails the sync.
MOST_ANSWER = 64 * 1024 * 1024
# Each protocol's multiget, the property its resources' text is in, and the text's type.
MULTIGET = {
    "caldav": (CALDAV, "calendar-multiget", "calendar-data", "text/calendar; charset=utf-8"),
    "carddav": (CARDDAV, "addressbook-multiget", "address-data", "text/vcard; charset=utf-8"),
}
# What a path keeps unquoted when it's sent.
SAFE = "/:@!$&'()*+,;=-._~"
# A UID kept as the name of its file on the server; any other gets a name of its own.
PLAIN = re.compile(r"[A-Za-z0-9._@-]{1,200}")


class Conflict(DavError):
    """The resource changed on the server since it was read (412 Precondition Failed)."""


class Unfinished(DavError):
    """A new item made on the server, then what follows its making refused (Graph's, which
    makes one in several requests): where it is and its ETag then, so the sync loop keeps it
    there, still to send, and sends the rest as a change rather than making it twice."""

    def __init__(self, message: str, href: str, etag: str | None) -> None:
        super().__init__(message)
        self.href, self.etag = href, etag


@dataclass
class Changes:
    """What's on the server: changed or new resources' ETags by href, and those removed. With
    `full`, `etags` is every resource, and what isn't in it is gone."""

    etags: dict[str, str] = field(default_factory=dict)
    removed: list[str] = field(default_factory=list)
    token: str | None = None
    full: bool = True


def href_of(base: str, href: str) -> str:
    return unquote(urlsplit(urljoin(base, href.strip())).path)


def new_href(url: str, uid: str, ext: str = ".ics") -> str:
    """Where a new event or task goes in the calendar at `url` (or a contact in an address book,
    `.vcf`): `<uid>.ics`, or a name of its own for a UID that won't do as one."""
    name = uid if PLAIN.fullmatch(uid) else uuid.uuid4().hex
    return href_of(url, url).rstrip("/") + f"/{name}{ext}"


def url_of(base: str, href: str) -> str:
    return urljoin(base, quote(href, safe=SAFE))


def _xml(root: ET.Element) -> bytes:
    return ET.tostring(root, xml_declaration=True, encoding="utf-8")


async def _send(
    c: httpx.AsyncClient, method: str, url: str, body: bytes | None = None, **headers: str
) -> httpx.Response:
    named = {k.replace("_", "-"): v for k, v in headers.items()}
    try:
        res = await c.request(method, url, content=body, headers=named)
    except http.FAILED as e:
        raise DavError(http.unreachable(url, e)) from e
    _signed_in(res, method, url)
    return res


def _signed_in(res: httpx.Response, method: str, url: str) -> None:
    if res.status_code == 401 or (res.status_code == 403 and method == "PROPFIND"):
        raise DavError(
            "{url} refused the sign-in ({status_code})", url=url, status_code=res.status_code
        )


async def _read_within(
    c: httpx.AsyncClient, method: str, url: str, body: bytes, most: int
) -> tuple[int, bytes] | None:
    """A request's answer (its status and body) read as it comes, as `web.request` reads one:
    None once it's past `most` bytes, said or read, the rest left unread."""
    headers = {"depth": "1", "content-type": "application/xml"}
    try:
        async with c.stream(method, url, content=body, headers=headers) as res:
            _signed_in(res, method, url)
            declared = res.headers.get("content-length", "")
            if declared.isdigit() and int(declared) > most:
                return None
            data = bytearray()
            async for chunk in res.aiter_bytes():
                data += chunk
                if len(data) > most:
                    return None
    except http.FAILED as e:
        raise DavError(http.unreachable(url, e)) from e
    return res.status_code, bytes(data)


async def _listing(
    c: httpx.AsyncClient, method: str, url: str, body: bytes, protocol: Protocol
) -> tuple[int, bytes]:
    """The answer listing what's in a collection, its status and body. An address book's is
    read up to `MOST_ANSWER`, and one past it is an error: part of a list can't be synced."""
    if protocol != "carddav":
        res = await _send(c, method, url, body, depth="1", content_type="application/xml")
        return res.status_code, res.content
    got = await _read_within(c, method, url, body, MOST_ANSWER)
    if got is None:
        most = MOST_ANSWER // (1024 * 1024)
        raise DavError(
            "{url}'s list of contacts is over {most} MB, more than JIG reads", url=url, most=most
        )
    return got


def _responses(res: httpx.Response, url: str) -> ET.Element:
    return _tree(res.status_code, res.content, url)


def _tree(status_code: int, content: bytes, url: str) -> ET.Element:
    if status_code != 207:
        raise DavError(
            "{url} answered {status_code}, not as a CalDAV or CardDAV server",
            url=url,
            status_code=status_code,
        )
    try:
        return ET.fromstring(content)
    except ET.ParseError as e:
        raise DavError("{url} answered with XML that couldn't be read", url=url) from e


def _etag(r: ET.Element) -> str | None:
    found = r.find(f".//{_q(DAV, 'getetag')}")
    return (found.text or "").strip() if found is not None and found.text else None


def _gone(r: ET.Element) -> bool:
    status = r.find(_q(DAV, "status"))
    return status is not None and " 404" in (status.text or "")


def _client(auth: Auth) -> httpx.AsyncClient:
    return http.client(follow_redirects=True, **auth.apply())


async def changes(
    url: str, token: str | None, auth: Auth, protocol: Protocol = "caldav"
) -> Changes:
    """What changed in the calendar at `url` since `token`: only that while the server takes
    the token, else every resource (`full`), from sync-collection or, on a server without it,
    a PROPFIND of their ETags. An address book's answer is read only so far (`_listing`)."""
    collection = href_of(url, url)
    async with _client(auth) as c:
        for given in ([token] if token else []) + [""]:
            root = ET.Element(_q(DAV, "sync-collection"))
            ET.SubElement(root, _q(DAV, "sync-token")).text = given
            ET.SubElement(root, _q(DAV, "sync-level")).text = "1"
            ET.SubElement(ET.SubElement(root, _q(DAV, "prop")), _q(DAV, "getetag"))
            status, content = await _listing(c, "REPORT", url, _xml(root), protocol)
            if status == 207:
                tree = _tree(status, content, url)
                out = Changes(full=not given)
                for r in tree.findall(_q(DAV, "response")):
                    href = r.find(_q(DAV, "href"))
                    if href is None or not href.text:
                        continue
                    path = href_of(url, href.text)
                    if path.rstrip("/") == collection.rstrip("/"):
                        continue
                    if _gone(r):
                        out.removed.append(path)
                    elif (etag := _etag(r)) is not None:
                        out.etags[path] = etag
                said = tree.find(_q(DAV, "sync-token"))
                out.token = (said.text or "").strip() or None if said is not None else None
                return out
            # A token the server no longer takes (403 or 409) is asked again without one; a
            # server without sync-collection (400, 405, 501) is asked for every ETag.
            if given and status in (403, 409):
                continue
            break
        return await _every_etag(c, url, collection, protocol)


async def _every_etag(
    c: httpx.AsyncClient, url: str, collection: str, protocol: Protocol
) -> Changes:
    root = ET.Element(_q(DAV, "propfind"))
    prop = ET.SubElement(root, _q(DAV, "prop"))
    ET.SubElement(prop, _q(DAV, "getetag"))
    ET.SubElement(prop, _q(DAV, "resourcetype"))
    status, content = await _listing(c, "PROPFIND", url, _xml(root), protocol)
    out = Changes()
    for r in _tree(status, content, url).findall(_q(DAV, "response")):
        href = r.find(_q(DAV, "href"))
        if href is None or not href.text or r.find(f".//{_q(DAV, 'collection')}") is not None:
            continue
        path = href_of(url, href.text)
        if path.rstrip("/") != collection.rstrip("/") and (etag := _etag(r)) is not None:
            out.etags[path] = etag
    return out


async def fetch(
    url: str,
    hrefs: list[str],
    auth: Auth,
    protocol: Protocol = "caldav",
    too_big: set[str] | None = None,
) -> dict[str, tuple[str | None, str]]:
    """The iCalendar (or vCard) of each resource named, with its ETag, by href; one the server
    no longer has is left out. An address book's answers are read up to `MOST_ANSWER`, a batch
    past it asked again in halves; a contact alone past it is left out and added to `too_big`."""
    ns, report, data_tag, _ = MULTIGET[protocol]
    out: dict[str, tuple[str | None, str]] = {}
    # An explicit stack of batches, the first on top.
    asked = [hrefs[i : i + BATCH] for i in range(0, len(hrefs), BATCH)][::-1]
    async with _client(auth) as c:
        while asked:
            batch = asked.pop()
            root = ET.Element(_q(ns, report))
            prop = ET.SubElement(root, _q(DAV, "prop"))
            ET.SubElement(prop, _q(DAV, "getetag"))
            ET.SubElement(prop, _q(ns, data_tag))
            for h in batch:
                ET.SubElement(root, _q(DAV, "href")).text = quote(h, safe=SAFE)
            if protocol == "carddav":
                got = await _read_within(c, "REPORT", url, _xml(root), MOST_ANSWER)
                if got is None:
                    half = len(batch) // 2
                    if half:
                        asked += [batch[half:], batch[:half]]
                    elif too_big is not None:
                        too_big.add(batch[0])
                    continue
                tree = _tree(*got, url)
            else:
                res = await _send(
                    c, "REPORT", url, _xml(root), depth="1", content_type="application/xml"
                )
                tree = _responses(res, url)
            for r in tree.findall(_q(DAV, "response")):
                href = r.find(_q(DAV, "href"))
                data = r.find(f".//{_q(ns, data_tag)}")
                if href is None or not href.text or data is None or not data.text:
                    continue
                out[href_of(url, href.text)] = (_etag(r), data.text)
    return out


async def put(
    url: str, href: str, text: str, etag: str | None, auth: Auth, protocol: Protocol = "caldav"
) -> str | None:
    """Write a resource: over the copy read at `etag`, or a new one when it's None. Returns its
    new ETag, when the server says it; `Conflict` when the server's copy changed meanwhile."""
    target = url_of(url, href)
    match = {"if_match": etag} if etag else {"if_none_match": "*"}
    async with _client(auth) as c:
        res = await _send(
            c,
            "PUT",
            target,
            text.encode(),
            content_type=MULTIGET[protocol][3],
            **match,
        )
    if res.status_code == 412:
        raise Conflict("{target} changed on the server", target=target)
    if res.status_code == 403:
        raise DavError(
            "{target} can't be changed: the server allows only reading it", target=target
        )
    if not res.is_success:
        raise DavError(
            "{target} answered {status_code} to the change",
            target=target,
            status_code=res.status_code,
        )
    return res.headers.get("etag")


async def delete(url: str, href: str, etag: str | None, auth: Auth) -> None:
    """Delete a resource read at `etag`; one already gone is fine. `Conflict` when the server's
    copy changed meanwhile."""
    target = url_of(url, href)
    async with _client(auth) as c:
        res = await _send(c, "DELETE", target, None, **({"if_match": etag} if etag else {}))
    if res.status_code == 412:
        raise Conflict("{target} changed on the server", target=target)
    if not res.is_success and res.status_code not in (404, 410):
        raise DavError(
            "{target} answered {status_code} to deleting it",
            target=target,
            status_code=res.status_code,
        )
