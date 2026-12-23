"""JMAP as far as accounts need it
(docs/communication/mail/servers-and-syncing.md#accounts-and-servers): its address, the session
found there (RFC 8620's `/.well-known/jmap`), method calls sent to its API, blobs uploaded and
downloaded, and its event source read for push. Mail over it is `mail/jmap.py`'s.

An address is `https://host`, whose `/.well-known/jmap` is asked, or the session's own URL
(Fastmail's `https://api.fastmail.com/jmap/session`); `http://` only on the engine's own host, as
a mail server without TLS is. It signs in with the account's username and password (HTTP Basic),
an OAuth account's token, or a password the server refuses as Basic tried as a bearer token, as
Fastmail's API tokens are."""

from __future__ import annotations

import base64
import json
import time
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import quote, urljoin, urlsplit

import httpx2 as httpx

from ..messages import msg
from . import http
from .dav import Auth
from .mail import MailError, local

CORE = "urn:ietf:params:jmap:core"
MAIL = "urn:ietf:params:jmap:mail"
SUBMISSION = "urn:ietf:params:jmap:submission"
# How often, in seconds, the event source is asked to say it's still there.
PING = 60


class JmapError(MailError):
    pass


class MethodError(JmapError):
    """The server answered a call with an error (`type`, RFC 8620's): the connection is good.
    `what` is a message with the server's `{url}` and its error, `{said}`."""

    def __init__(self, what: str, kind: str, answer: dict[str, Any], **values: str):
        super().__init__(what, said=kind, **values)
        self.kind = kind
        self.answer = answer


def session_url(url: str) -> str:
    """Where the session is: the address, or its `/.well-known/jmap` when it names only a host.
    MailError for one that isn't a JMAP address."""
    example = "https://jmap.example.com"
    try:
        parts = urlsplit(url.strip())
        _ = parts.port
    except ValueError as e:
        raise MailError("the JMAP address is a URL, such as {example}", example=example) from e
    if parts.scheme not in ("https", "http") or not parts.hostname or " " in url.strip():
        raise MailError("the JMAP address is a URL, such as {example}", example=example)
    if parts.scheme == "http" and not local(parts.hostname):
        raise MailError("the JMAP address uses https://, so your password crosses only TLS")
    if parts.path in ("", "/"):
        return f"{parts.scheme}://{parts.netloc}/.well-known/jmap"
    return url.strip()


class Client:
    """A JMAP session: the account's mail account on it, and calls to its API."""

    def __init__(self, c: httpx.AsyncClient, url: str, session: dict[str, Any], headers: dict):
        self.c = c
        self.url = url
        self.session = session
        self.headers = headers
        accounts = session.get("primaryAccounts") or {}
        self.account = str(accounts.get(MAIL) or next(iter(session.get("accounts") or {}), ""))
        if not self.account:
            raise JmapError("{url} has no mail account for you", url=url)
        self.capabilities = sorted(session.get("capabilities") or {})

    @classmethod
    async def open(cls, url: str, auth: Auth) -> Client:
        where = session_url(url)
        c = http.client(follow_redirects=True)
        try:
            tries = [_signed(auth)]
            if auth.password and not auth.token:
                tries.append({"authorization": f"Bearer {auth.password}"})
            res, headers = None, tries[0]
            for headers in tries:
                res = await c.get(where, headers=headers)
                if res.status_code != 401:
                    break
            assert res is not None
            if res.status_code in (401, 403):
                raise JmapError("{host} refused the sign-in", host=_host(where))
            if res.status_code != 200:
                raise JmapError(
                    "{where} gave no JMAP session ({status_code})",
                    where=where,
                    status_code=res.status_code,
                )
            session = res.json()
            if not isinstance(session, dict) or MAIL not in (session.get("capabilities") or {}):
                raise JmapError("{where} has no JMAP mail", where=where)
            return cls(c, str(res.url), session, headers)
        except http.FAILED as e:
            await c.aclose()
            raise JmapError(http.unreachable(_host(where), e)) from e
        except (ValueError, JmapError):
            await c.aclose()
            raise

    async def close(self) -> None:
        await self.c.aclose()

    def _at(self, key: str) -> str:
        return urljoin(self.url, str(self.session.get(key) or ""))

    async def calls(
        self, *calls: tuple[str, dict[str, Any]], what: str = "", **values: str
    ) -> list[Any]:
        """Method calls in one request, each `(name, arguments)` with the account given; each
        one's answer, in order. A call the server refuses is a MethodError: `what`, a message
        with `{url}` and `{said}`, the server's error, and `values`."""
        using = [CORE, MAIL] + ([SUBMISSION] if any("Submission" in n for n, _ in calls) else [])
        body = {
            "using": using,
            "methodCalls": [
                [name, {"accountId": self.account, **args}, str(i)]
                for i, (name, args) in enumerate(calls)
            ],
        }
        try:
            res = await self.c.post(self._at("apiUrl"), json=body, headers=self.headers)
        except http.FAILED as e:
            raise JmapError(
                "{host} stopped answering ({type})", host=_host(self.url), type=type(e).__name__
            ) from e
        if res.status_code != 200:
            raise JmapError(
                "{host} refused the request ({status_code})",
                host=_host(self.url),
                status_code=res.status_code,
            )
        out: list[Any] = []
        for name, args, _ in res.json().get("methodResponses") or []:
            if name == "error":
                kind = str(args.get("type", "error"))
                what = what or msg("{url} wouldn't do it: {said}")
                raise MethodError(what, kind, args, url=self.url, **values)
            out.append(args)
        return out

    async def call(
        self, name: str, args: dict[str, Any], what: str = "", **values: str
    ) -> dict[str, Any]:
        return (await self.calls((name, args), what=what, **values))[-1]

    async def upload(self, data: bytes, kind: str = "message/rfc822") -> str:
        url = self._at("uploadUrl").replace("{accountId}", quote(self.account))
        try:
            res = await self.c.post(
                url, content=data, headers={**self.headers, "content-type": kind}
            )
        except http.FAILED as e:
            raise JmapError(
                "{host} stopped answering ({type})", host=_host(self.url), type=type(e).__name__
            ) from e
        if res.status_code not in (200, 201):
            raise JmapError(
                "{host} wouldn't take the message ({status_code})",
                host=_host(self.url),
                status_code=res.status_code,
            )
        return str(res.json()["blobId"])

    async def download(self, blob: str) -> bytes | None:
        """A blob's bytes; None when it's gone."""
        url = self._at("downloadUrl")
        for key, value in (
            ("accountId", self.account),
            ("blobId", blob),
            ("type", "message/rfc822"),
            ("name", "message.eml"),
        ):
            url = url.replace("{" + key + "}", quote(value, safe=""))
        try:
            res = await self.c.get(url, headers=self.headers)
        except http.FAILED as e:
            raise JmapError(
                "{host} stopped answering ({type})", host=_host(self.url), type=type(e).__name__
            ) from e
        if res.status_code == 404:
            return None
        if res.status_code != 200:
            raise JmapError(
                "{host} wouldn't send the message ({status_code})",
                host=_host(self.url),
                status_code=res.status_code,
            )
        return res.content

    @property
    def pushes(self) -> bool:
        return bool(self.session.get("eventSourceUrl"))

    async def changes(self, lasting: float) -> AsyncIterator[set[str]]:
        """What changes, as the event source says it (`Email`, `Mailbox`…), for this account,
        until `lasting` seconds have passed or the server ends it."""
        url = self._at("eventSourceUrl")
        for key, value in (("types", "Email,Mailbox"), ("closeafter", "no"), ("ping", str(PING))):
            url = url.replace("{" + key + "}", value)
        timeout = httpx.Timeout(30.0, read=PING * 3)
        headers = {**self.headers, "accept": "text/event-stream"}
        until = time.monotonic() + lasting
        try:
            async with self.c.stream("GET", url, headers=headers, timeout=timeout) as res:
                if res.status_code != 200:
                    raise JmapError(
                        "{host} wouldn't push ({status_code})",
                        host=_host(self.url),
                        status_code=res.status_code,
                    )
                event, data = "", []
                async for line in res.aiter_lines():
                    if time.monotonic() > until:  # a ping at least each minute wakes it
                        return
                    if line:
                        field, _, value = line.partition(":")
                        if field == "event":
                            event = value.strip()
                        elif field == "data":
                            data.append(value.removeprefix(" "))
                        continue
                    if event in ("", "state") and data:
                        changed = _changed("\n".join(data), self.account)
                        if changed:
                            yield changed
                    event, data = "", []
        except http.FAILED as e:
            if isinstance(e, httpx.TimeoutException):
                return
            raise JmapError(
                "{host} stopped answering ({type})", host=_host(self.url), type=type(e).__name__
            ) from e


def _changed(data: str, account: str) -> set[str]:
    try:
        said = json.loads(data)
    except ValueError:
        return set()
    if not isinstance(said, dict):
        return set()
    return set((said.get("changed") or {}).get(account) or {})


def _signed(auth: Auth) -> dict[str, str]:
    if auth.token:
        return {"authorization": f"Bearer {auth.token}"}
    if auth.username:
        pair = f"{auth.username}:{auth.password}".encode()
        return {"authorization": f"Basic {base64.b64encode(pair).decode()}"}
    return {}


def _host(url: str) -> str:
    return urlsplit(url).netloc or url


async def test(url: str, auth: Auth) -> int:
    """Test Account's for JMAP: signs in, and says how many folders."""
    c = await Client.open(url, auth)
    try:
        got = await c.call(
            "Mailbox/get",
            {"ids": None, "properties": ["id"]},
            msg("{url} wouldn't list the folders: {said}"),
        )
        return len(got.get("list") or [])
    finally:
        await c.close()
