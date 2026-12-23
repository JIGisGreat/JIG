"""Outlook's contacts through Microsoft Graph (docs/communication/accounts.md#microsoft-graph): the
default contacts and each contact folder as address books (`address_books`), synced through
`GraphContacts`, the adapter the address books' loop asks as it asks CardDAV (`syncing.py`).

A contact is named by its Graph id and versioned by its changeKey. What changed is found by a
delta query (`graph_delta.py`), each address book keeping its delta link as a CardDAV one keeps
its sync token; the first, without one, gives every contact. The delta's contacts are kept for
the fetch that follows, so a contact is read once, and its photo is asked for apart, `/photo`
saying whether there's one.
A change is sent as a PATCH of the fields that differ from the server's copy, read first, with
its photo put or removed when that changed; one whose changeKey moved since JIG read it is a
`Conflict`, and the PATCH carries the server's etag in `If-Match` besides."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

import httpx2 as httpx

from ..contacts import CardError
from . import graph, graph_cards, graph_delta
from .caldav import Changes
from .dav import Auth, Collection

DEFAULT = f"{graph.BASE}/me/contacts"
FOLDERS = "/me/contactFolders?$select=id,displayName"
WHERE = "Outlook"


def folder_url(id: str) -> str:
    return f"{graph.BASE}/me/contactFolders/{quote(id, safe='')}"


def _contacts(url: str) -> str:
    """Where an address book's contacts are on Graph, from its address in JIG."""
    if url == DEFAULT:
        return "/me/contacts"
    if url.startswith(f"{graph.BASE}/me/contactFolders/"):
        return url.removeprefix(graph.BASE) + "/contacts"
    raise graph.GraphError("{url} isn't an Outlook address book's address", url=url)


def _contact(id: str) -> str:
    return f"/me/contacts/{quote(id, safe='')}"


async def address_books(auth: Auth) -> list[Collection]:
    """The default contacts, which the folders' list leaves out, as *Contacts*, then each folder."""
    async with graph.client(auth) as c:
        found = await graph.pages(c, FOLDERS)
    books = [Collection(url=DEFAULT, name="Contacts", components=())]
    for x in found:
        if x.get("id"):
            name = str(x.get("displayName") or "")
            books.append(Collection(url=folder_url(str(x["id"])), name=name, components=()))
    return books


@dataclass(frozen=True)
class GraphContacts:
    """An Outlook account's address books, answering the sync loop as CardDAV does. Made for one
    sync: the contacts its delta gave are kept in `seen` for the fetch."""

    auth: Auth
    seen: dict[str, dict[str, Any]] = field(default_factory=dict, compare=False)

    def new_href(self, url: str, uid: str) -> str:
        return ""  # Graph names a contact once it's made

    async def changes(self, url: str, token: str | None) -> Changes:
        start = f"{_contacts(url)}/delta?$select={graph_cards.SELECT}"
        return await graph_delta.changes(self.auth, start, token, self.seen, _change_key)

    async def fetch(self, url: str, hrefs: list[str]) -> dict[str, tuple[str | None, str]]:
        select = graph_cards.SELECT
        async with graph.client(self.auth) as c:
            asked = [h for h in hrefs if h not in self.seen]
            got = await graph.batch(c, {h: f"{_contact(h)}?$select={select}" for h in asked})
            found = {h: self.seen[h] for h in hrefs if h in self.seen}
            found |= {h: b for h, (s, b) in got.items() if s == 200 and isinstance(b, dict)}
            photos = await self._photos(c, list(found))
        out: dict[str, tuple[str | None, str]] = {}
        for h, x in found.items():
            try:
                text = graph_cards.to_vcard(x, photos.get(h, ""))
            except (CardError, ValueError, KeyError, TypeError):
                continue  # one JIG can't read stays out, as a CardDAV server's would be
            out[h] = (str(x.get("changeKey") or ""), text)
        return out

    async def _photos(self, c: httpx.AsyncClient, hrefs: list[str]) -> dict[str, str]:
        """The photos of those contacts that have one, as `data:` addresses."""
        if not hrefs:
            return {}
        have = await graph.batch(c, {h: f"{_contact(h)}/photo" for h in hrefs})
        out: dict[str, str] = {}
        for h in [h for h, (s, _) in have.items() if s == 200]:
            if photo := await self._photo(c, h):
                out[h] = photo
        return out

    async def _photo(self, c: httpx.AsyncClient, href: str) -> str:
        res = await graph.request(c, "GET", f"{_contact(href)}/photo/$value")
        if res.status_code == 404:
            return ""
        if not res.is_success:
            raise graph.failed(res, "read a photo")
        kind = res.headers.get("content-type", "image/jpeg")
        return graph_cards.photo_of(res.content, kind)

    async def put(self, url: str, href: str, text: str, etag: str | None) -> tuple[str, str | None]:
        try:
            out = graph_cards.from_vcard(text)
        except (CardError, ValueError) as e:
            raise graph.GraphError("This contact can't be sent to Outlook: {error}", error=e) from e
        async with graph.client(self.auth) as c:
            if not href:
                return await self._make(c, url, out)
            read = f"{_contact(href)}?$select={graph_cards.SELECT}"
            now = await graph.current(c, read, _change_key, etag, WHERE)
            photo = await self._photo(c, href)
            was = graph_cards.from_fields(graph_cards.to_fields(now, photo))
            diff = {k: v for k, v in out.fields.items() if was.fields.get(k) != v}
            if diff:
                # Graph makes its own name when others change, unless it's given.
                diff["displayName"] = out.fields["displayName"]
                match = str(now.get("@odata.etag") or "")
                await graph.write(c, "PATCH", _contact(href), diff, match, WHERE)
            return href, await self._finish(c, href, out, was)

    async def _make(
        self, c: httpx.AsyncClient, url: str, out: graph_cards.Outgoing
    ) -> tuple[str, str | None]:
        """A new contact posted, then its photo put."""
        made = await graph.write(c, "POST", _contacts(url), out.fields, "", WHERE)
        href = str(made.get("id") or "")
        if not href:
            raise graph.GraphError("Microsoft Graph made the contact without an id")
        with graph.finishing(href, _change_key(made) or None):
            return href, await self._finish(c, href, out, graph_cards.Outgoing({}))

    async def _finish(
        self, c: httpx.AsyncClient, href: str, out: graph_cards.Outgoing, was: graph_cards.Outgoing
    ) -> str | None:
        """The photo put or taken away when it changed; the contact's changeKey after."""
        if out.photo != was.photo:
            await self._set_photo(c, href, out.photo)
        after = await graph.get(c, f"{_contact(href)}?$select=changeKey")
        return _change_key(after) or None

    async def _set_photo(self, c: httpx.AsyncClient, href: str, photo: str) -> None:
        """A photo put, or taken away; one Outlook won't take away stays there."""
        path = f"{_contact(href)}/photo/$value"
        if not photo:
            await graph.request(c, "DELETE", path)
            return
        data, kind = graph_cards.photo_bytes(photo)
        res = await graph.upload(c, "PUT", path, data, kind)
        if not res.is_success:
            raise graph.failed(res, "put the photo")

    async def delete(self, url: str, href: str, etag: str | None) -> None:
        async with graph.client(self.auth) as c:
            await graph.delete(c, _contact(href), _change_key, etag, WHERE, "changeKey")


def _change_key(x: dict[str, Any]) -> str:
    return str(x.get("changeKey") or "")
