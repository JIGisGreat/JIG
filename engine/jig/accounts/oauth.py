"""OAuth 2.0 for Google's and Microsoft's accounts (docs/communication/accounts.md#oauth): the
authorization code flow with PKCE (RFC 7636), through a client the user registered.

`begin` makes the consent page's address and what the callback needs to finish, kept in memory
by its `state` for ten minutes and used once; `exchange` turns the code into tokens; `refresh`
gets a new access token from the refresh token. A refresh token the service no longer honours
raises `Revoked`.

Google's one access token is good for every use. Microsoft's is for one resource, the host its
scopes name, so one refresh token is exchanged for one per resource (`resource_of`):
`outlook.office.com` for IMAP and SMTP, `graph.microsoft.com` for calendars, contacts and To Do."""

from __future__ import annotations

import base64
import hashlib
import secrets
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode, urlsplit

from ..messages import Said
from . import http

CALLBACK = "/api/accounts/oauth/callback"
GRAPH = "https://graph.microsoft.com"
# How long a sign-in waits for the user to agree.
PENDING_FOR = 600.0


@dataclass(frozen=True)
class Service:
    label: str
    authorize: str
    token: str
    # Asked for always, then for each use.
    scopes: tuple[str, ...]
    by_use: dict[str, tuple[str, ...]]
    params: dict[str, str] = field(default_factory=dict)
    # An access token for one resource at a time, asked for by its scopes when it's refreshed.
    per_resource: bool = False


SERVICES: dict[str, Service] = {
    "google": Service(
        "Google",
        "https://accounts.google.com/o/oauth2/v2/auth",
        "https://oauth2.googleapis.com/token",
        ("openid", "email"),
        {
            "calendars": ("https://www.googleapis.com/auth/calendar",),
            "contacts": ("https://www.googleapis.com/auth/carddav",),
            "mail": ("https://mail.google.com/",),
        },
        # A refresh token every time, not only the first.
        {"access_type": "offline", "prompt": "consent"},
    ),
    "microsoft": Service(
        "Microsoft",
        "https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
        "https://login.microsoftonline.com/common/oauth2/v2.0/token",
        ("openid", "email", "offline_access"),
        {
            # Tasks come with calendars, as CalDAV's do; `/me` is Test Account's.
            "calendars": (
                f"{GRAPH}/User.Read",
                f"{GRAPH}/Calendars.ReadWrite",
                f"{GRAPH}/Tasks.ReadWrite",
            ),
            "contacts": (f"{GRAPH}/User.Read", f"{GRAPH}/Contacts.ReadWrite"),
            "mail": (
                "https://outlook.office.com/IMAP.AccessAsUser.All",
                "https://outlook.office.com/SMTP.Send",
            ),
        },
        per_resource=True,
    ),
}


class OAuthError(Said, Exception):
    pass


class Revoked(OAuthError):
    """The service refused the refresh token: the user signs in again."""


@dataclass(frozen=True)
class Pending:
    account: str
    verifier: str
    redirect: str
    made: float
    # What the code is redeemed for: Microsoft's token endpoint needs scopes, of one resource.
    scope: tuple[str, ...] = ()


@dataclass(frozen=True)
class Tokens:
    access: str
    expires: float
    # A new refresh token, when the service gives one (Microsoft's change as they're used).
    refresh: str | None


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def scopes(kind: str, uses: tuple[str, ...]) -> list[str]:
    s = SERVICES[kind]
    out = list(s.scopes)
    for u in uses:
        out += [x for x in s.by_use.get(u, ()) if x not in out]
    return out


def resource_of(kind: str, use: str) -> str:
    """The resource whose access token `use` needs: the host its scopes name for a service with
    a token per resource, else empty, the one token every use shares."""
    s = SERVICES[kind]
    if not s.per_resource:
        return ""
    return next((urlsplit(x).hostname or "" for x in s.by_use.get(use, ())), "")


def resource_scopes(kind: str, uses: tuple[str, ...], resource: str) -> list[str] | None:
    """What a refresh asks for to get `resource`'s token: the scopes of `uses` on it and the
    refresh token's own; None for the one token, or when no use is on it, as the service gives
    then what was agreed."""
    if not resource:
        return None
    on = [x for x in scopes(kind, uses) if urlsplit(x).hostname == resource]
    return [*on, "offline_access"] if on else None


def redirect_for(address: str) -> str:
    return address.rstrip("/") + CALLBACK


class SignIns:
    """The sign-ins waiting for the user's consent, by `state`."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.pending: dict[str, Pending] = {}

    def begin(
        self, kind: str, account: str, client_id: str, uses: tuple[str, ...], address: str
    ) -> str:
        """The consent page's address, for the account's client, coming back to `address`."""
        self._expire()
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        redirect = redirect_for(address)
        s = SERVICES[kind]
        redeem: tuple[str, ...] = ()
        if s.per_resource:
            first = next((r for u in uses if (r := resource_of(kind, u))), "")
            redeem = tuple(resource_scopes(kind, uses, first) or s.scopes)
        self.pending[state] = Pending(account, verifier, redirect, self.clock(), redeem)
        query = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect,
            "scope": " ".join(scopes(kind, uses)),
            "state": state,
            "code_challenge": _b64(hashlib.sha256(verifier.encode()).digest()),
            "code_challenge_method": "S256",
            **s.params,
        }
        return f"{s.authorize}?{urlencode(query)}"

    def take(self, state: str) -> Pending | None:
        """The sign-in `state` names, once: None when it's unknown or too old."""
        self._expire()
        return self.pending.pop(state, None)

    def _expire(self) -> None:
        now = self.clock()
        for k, p in list(self.pending.items()):
            if now - p.made > PENDING_FOR:
                del self.pending[k]


async def _token(kind: str, form: dict[str, str]) -> Tokens:
    s = SERVICES[kind]
    form = {k: v for k, v in form.items() if v}
    try:
        async with http.client() as c:
            res = await c.post(s.token, data=form, headers={"accept": "application/json"})
    except http.FAILED as e:
        raise OAuthError(http.unreachable(s.label, e)) from e
    try:
        body: dict[str, Any] = res.json()
    except ValueError:
        body = {}
    if res.status_code >= 400 or "access_token" not in body:
        error = str(body.get("error") or res.status_code)
        said = str(body.get("error_description") or "").split("\n")[0].strip()
        message = f"{s.label} refused: {error}{f' ({said})' if said else ''}"
        if error == "invalid_grant" and form.get("grant_type") == "refresh_token":
            raise Revoked(message)
        raise OAuthError(message)
    return Tokens(
        str(body["access_token"]),
        time.time() + float(body.get("expires_in") or 3600),
        str(body["refresh_token"]) if body.get("refresh_token") else None,
    )


async def exchange(
    kind: str, client_id: str, client_secret: str, code: str, pending: Pending
) -> Tokens:
    got = await _token(
        kind,
        {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": pending.redirect,
            "client_id": client_id,
            "client_secret": client_secret,
            "code_verifier": pending.verifier,
            "scope": " ".join(pending.scope),
        },
    )
    if not got.refresh:
        label = SERVICES[kind].label
        raise OAuthError("{label} gave no refresh token, so JIG can't stay signed in", label=label)
    return got


async def refresh(
    kind: str, client_id: str, client_secret: str, token: str, scope: list[str] | None = None
) -> Tokens:
    """A new access token: for `scope`'s resource when it's given (`resource_scopes`)."""
    return await _token(
        kind,
        {
            "grant_type": "refresh_token",
            "refresh_token": token,
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": " ".join(scope or ()),
        },
    )
