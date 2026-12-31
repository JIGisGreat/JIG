"""The adapter an account's calendars, task lists and address books are synced through
(docs/communication/accounts.md#kinds): the four things the sync loop asks a server, what changed
since a token, these items, write this one and delete that one, each answered as CalDAV answers
them (`caldav.py`), so the loop is the same whatever the server is. The account's kind chooses
the adapter (`operations/accounts.py`'s `account_adapter`): CalDAV and CardDAV's `Dav`, and
Microsoft Graph's for a Microsoft account's (docs/communication/accounts.md#microsoft-graph).

An item is named by its `href`, a path on a CalDAV server and an id on Graph, and its version by
its ETag; a write or delete made with the ETag it was read at raises `Conflict` when the server's
copy changed meanwhile, and a new item made but not finished raises `Unfinished`, saying where it
is so it's kept there, still to send.

An item too big to take in (a contact past `vcard.MOST_CARD`, an event past
`calendar.limits.MOST_EVENT`) is left out of a sync and remembered by its ETag (`kept_too_big`,
`too_big_fetched`), and a change over one waits (`too_big_there`): contacts and calendars share
them."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from .. import sizes
from . import caldav
from .caldav import Changes, Conflict, Unfinished
from .dav import Auth
from .dav import Protocol as DavProtocol

__all__ = [
    "Adapter",
    "Changes",
    "Conflict",
    "Dav",
    "Unfinished",
    "kept_too_big",
    "too_big_fetched",
    "too_big_there",
]


class Adapter(Protocol):
    def new_href(self, url: str, uid: str) -> str:
        """Where a new item with this UID goes in the collection at `url`; empty when the server
        names it once it's written."""
        ...

    async def changes(self, url: str, token: str | None) -> Changes:
        """What changed since `token`, or everything (`full`) without one or when the server
        has forgotten it."""
        ...

    async def fetch(self, url: str, hrefs: list[str]) -> dict[str, tuple[str | None, str]]:
        """Each item's iCalendar or vCard, with its ETag, by href; one gone is left out."""
        ...

    async def put(self, url: str, href: str, text: str, etag: str | None) -> tuple[str, str | None]:
        """Write an item over the copy read at `etag`, or a new one when it's None. Returns where
        it is and its new ETag, when the server says it."""
        ...

    async def delete(self, url: str, href: str, etag: str | None) -> None:
        """Delete an item read at `etag`; one already gone is fine."""
        ...


@dataclass(frozen=True)
class Dav:
    """CalDAV's calendars and task lists, or CardDAV's address books (`protocol` "carddav").
    `too_big`: the items its fetches left out for being past what an answer is read to
    (`caldav.MOST_ANSWER`), for the sync to say."""

    auth: Auth
    protocol: DavProtocol = "caldav"
    too_big: set[str] = field(default_factory=set, compare=False)

    def new_href(self, url: str, uid: str) -> str:
        return caldav.new_href(url, uid, ".vcf" if self.protocol == "carddav" else ".ics")

    async def changes(self, url: str, token: str | None) -> Changes:
        return await caldav.changes(url, token, self.auth, self.protocol)

    async def fetch(self, url: str, hrefs: list[str]) -> dict[str, tuple[str | None, str]]:
        return await caldav.fetch(url, hrefs, self.auth, self.protocol, self.too_big)

    async def put(self, url: str, href: str, text: str, etag: str | None) -> tuple[str, str | None]:
        return href, await caldav.put(url, href, text, etag, self.auth, self.protocol)

    async def delete(self, url: str, href: str, etag: str | None) -> None:
        await caldav.delete(url, href, etag, self.auth)


def kept_too_big(known: dict[str, str], got: Changes) -> dict[str, str]:
    """Those left out for their size before (each href's ETag then), while they're on the server
    as they were: not fetched again until they change."""
    return {
        h: e
        for h, e in known.items()
        if h not in got.removed and got.etags.get(h, None if got.full else e) == e
    }


def too_big_fetched(
    server: Adapter, wanted: list[str], fetched: dict[str, tuple[str | None, str]], most: int
) -> dict[str, str | None]:
    """The items asked for that are past `most` bytes, each with its size in MB, or None when it
    was past what an answer is read to (`caldav.MOST_ANSWER`); taken out of `fetched`."""
    out: dict[str, str | None] = {}
    for href in sorted(server.too_big & set(wanted)) if isinstance(server, Dav) else []:
        out[href] = None
    for href, (_, text) in list(fetched.items()):
        if (n := sizes.size(text)) > most:
            out[href] = sizes.megabytes(n)
            del fetched[href]
    return out


async def too_big_there(server: Adapter, url: str, href: str, most: int) -> bool:
    """Whether the server's copy of an item is past `most` bytes, what JIG takes in, so it can't
    be kept in place of JIG's."""
    fetched = await server.fetch(url, [href])
    if isinstance(server, Dav) and href in server.too_big:
        return True
    return href in fetched and sizes.size(fetched[href][1]) > most
