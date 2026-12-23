"""Accounts on other services (docs/communication/accounts.md): added, changed, removed, tested and
signed in to with OAuth. A password's or client secret's value is never logged or returned: only
its variable's name and whether it's set. Refresh tokens never leave the engine."""

from __future__ import annotations

import asyncio
import functools
import time
from dataclasses import asdict
from typing import Any
from urllib.parse import urlsplit

from .. import accounts
from ..accounts import Account
from ..messages import Listed, Message, Value, counted, msg, plural, reason, said_of
from .base import Cause, Invalid, NotFound, OperationsBase

# An access token is renewed this long before it expires.
EARLY = 60.0
# How many of what a test found, as plural forms: mail folders and each use's collections.
COUNTED = {
    "folders": plural("{n} folder", "{n} folders"),
    "calendars": plural("{n} calendar", "{n} calendars"),
    "contacts": plural("{n} address book", "{n} address books"),
    "task_lists": plural("{n} task list", "{n} task lists"),
}
PROTOCOL: dict[str, accounts.dav.Protocol] = {"calendars": "caldav", "contacts": "carddav"}
# Why a use can't be tested without its address.
NO_ADDRESS = {
    "calendars": msg("It has no CalDAV address for its calendars."),
    "contacts": msg("It has no CardDAV address for its address books."),
}


def _counted(what: str, n: int) -> Message:
    return counted(*COUNTED[what], n=n)


def _tested(out: dict[str, Any], why: Value) -> dict[str, Any]:
    """A test's result with what it says: its English, and its message beside it."""
    return {**out, "message": str(why), "said": said_of(why)}


class AccountOps(OperationsBase):
    # ── Accounts (docs/communication/accounts.md) ────────────────────────────

    @functools.cached_property
    def sign_ins(self) -> accounts.SignIns:
        """The sign-ins waiting for the user's consent."""
        return accounts.SignIns()

    @functools.cached_property
    def _access(self) -> dict[tuple[str, str], accounts.Tokens]:
        """Each account's access tokens while they last, by account and resource
        (`oauth.resource_of`), in memory only."""
        return {}

    def _forget_access(self, id: str) -> None:
        for key in [k for k in self._access if k[0] == id]:
            del self._access[key]

    def _account(self, id: str) -> Account:
        try:
            return self.accounts.get(id)
        except LookupError as e:
            raise NotFound(str(e)) from e

    def _variable_set(self, name: str) -> bool:
        return bool(name and self.environ().get(name))

    def _account_described(self, a: Account) -> dict[str, Any]:
        """As Preferences and List Accounts show it: what's saved, and whether its password or
        client secret is set and it's signed in (never their values). `status` is what it
        still needs: `needs_sign_in`, `no_password`, or None."""
        kind = accounts.KINDS[a.kind]
        out: dict[str, Any] = {
            **asdict(a),
            "uses": list(a.uses),
            "label": kind.label,
            "oauth": kind.oauth,
            "login": a.login(),
            "password_set": self._variable_set(a.password),
            "client_secret_set": self._variable_set(a.client_secret),
            "signed_in": kind.oauth and self.accounts.has_token(a.id),
        }
        if kind.oauth:
            out["status"] = None if out["signed_in"] else "needs_sign_in"
        else:
            out["status"] = None if out["password_set"] else "no_password"
        return out

    def list_accounts(self) -> list[dict[str, Any]]:
        return [self._account_described(a) for a in self.accounts.items]

    def account_kinds(self) -> list[dict[str, Any]]:
        """The kinds an account can be, for Preferences: each one's label, whether it signs in
        with OAuth, what it can be used for and what to say of it."""
        return [
            {
                "kind": k,
                "label": v.label,
                "oauth": v.oauth,
                "uses": list(v.uses),
                "hint": v.hint,
                "graph": v.graph,
            }
            for k, v in accounts.KINDS.items()
        ]

    async def add_account(
        self, kind: str, email: str = "", name: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """A new account, its servers found from its email address where they can be: Google's
        and Microsoft's always, a Standard one's from the known services, the domain's
        `/.well-known/` addresses and, for mail, its autoconfig or Thunderbird's ISPDB. Its
        password's or client secret's variable is named for it
        (`WORK_PASSWORD`), to set in Preferences."""
        found = accounts.KINDS.get(kind)
        if found is None:
            raise Invalid(
                "unknown kind of account {kind}: they're {list}",
                kind=repr(kind),
                list=", ".join(accounts.KINDS),
            )
        email, name = email.strip(), name.strip() or email.strip() or found.label
        id = self.accounts.free_id(name)
        servers = await self._servers(kind, email)
        made = Account(
            id,
            name,
            kind,
            email,
            found.uses,
            caldav=servers.get("caldav", ""),
            carddav=servers.get("carddav", ""),
            imap=servers.get("imap", ""),
            smtp=servers.get("smtp", ""),
            jmap=servers.get("jmap", ""),
            password="" if found.oauth else accounts.variable_for(id, "PASSWORD"),
            client_secret=accounts.variable_for(id, "CLIENT_SECRET") if kind == "google" else "",
        )
        try:
            made = self.accounts.add(made)
        except accounts.InvalidAccount as e:
            raise Invalid(str(e)) from e
        self._done(f"Added the account “{made.name}”", cause, account=made.id)
        self._changed("accounts", id=made.id)
        return self._account_described(made)

    @staticmethod
    async def _servers(kind: str, email: str) -> dict[str, str]:
        """Each protocol's address for a new account of `kind`, where it can be found."""
        if kind == "google":
            return {**accounts.dav.GOOGLE, **accounts.autoconfig.GOOGLE}
        if kind == "microsoft":
            return dict(accounts.autoconfig.MICROSOFT)
        if kind != "standard" or not email:
            return {}
        dav, mail = await asyncio.gather(
            accounts.discover(email), accounts.autoconfig.discover(email)
        )
        return {**dav, **mail}

    def change_account(
        self, id: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Set its fields (`accounts.FIELDS`). A new client, a use added to an OAuth account, or a
        new server address, needs the user's consent again, so it's signed out: its
        token goes only where they agreed it would."""
        was = self._account(id)
        try:
            now = self.accounts.change(id, changes)
        except accounts.InvalidAccount as e:
            raise Invalid(str(e)) from e
        moved = (now.caldav, now.carddav, now.imap, now.smtp, now.jmap) != (
            was.caldav,
            was.carddav,
            was.imap,
            was.smtp,
            was.jmap,
        )
        consented = now.client_id == was.client_id and set(now.uses) <= set(was.uses)
        if now.oauth and (moved or not consented):
            self._signed_out(id)
        self._forget_access(id)
        self._done(f"Changed the account “{now.name}”", cause, account=id)
        self._changed("accounts", id=id)
        return self._account_described(now)

    def remove_account(self, id: str, cause: Cause | None = None) -> dict[str, Any]:
        """Remove it, signed out, its calendars' copies in JIG with it (by the sync loop, woken
        by the change). Its password's and client secret's variables stay."""
        gone = self._account(id)
        described = self._account_described(gone)
        self._signed_out(id)
        self.accounts.remove(id)
        self._done(f"Removed the account “{gone.name}”", cause, account=id)
        self._changed("accounts", id=id)
        return described

    def _signed_out(self, id: str) -> None:
        self.accounts.drop_token(id)
        self._forget_access(id)

    def reseal_accounts(self, old: bytes, new: bytes) -> None:
        """A new data key, for a new recovery key: the refresh tokens sealed again with it."""
        self.accounts.reseal(old, new)

    # ── Signing in (docs/communication/accounts.md#oauth) ────────────────────

    def sign_in_account(self, id: str, address: str = "") -> dict[str, str]:
        """The service's consent page for an OAuth account, coming back to `address` (the
        window's, or empty for this machine's: http://localhost and JIG's port). The account is
        signed in once the user agrees there; until then nothing changes."""
        a = self._account(id)
        if not a.oauth:
            raise Invalid("“{name}” signs in with a password, not with OAuth", name=a.name)
        if not a.client_id:
            raise Invalid(
                "Give “{name}” its client id first, from your {kind} client",
                name=a.name,
                kind=a.kind,
            )
        address = address.strip() or f"http://localhost:{self.environ().get('JIG_PORT') or 8730}"
        parts = urlsplit(address)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise Invalid(
                "“{address}” isn't JIG's address, such as http://localhost:8730", address=address
            )
        url = self.sign_ins.begin(
            a.kind, a.id, a.client_id, a.uses, f"{parts.scheme}://{parts.netloc}"
        )
        return {"url": url}

    async def finish_sign_in(self, state: str, code: str, error: str = "") -> dict[str, Any]:
        """The service's answer at the callback: the code becomes tokens, the refresh token kept
        sealed. Only the browser the service sends back calls this, with the `state` it was
        given: there's no node, as consent is the user's."""
        pending = self.sign_ins.take(state)
        if pending is None:
            raise Invalid("This sign-in isn't one JIG is waiting for: start it again")
        a = self._account(pending.account)
        if error:
            raise Invalid(
                "{label} said: {error}", label=accounts.SERVICES[a.kind].label, error=error
            )
        secret = self._client_secret(a)
        try:
            got = await accounts.oauth.exchange(a.kind, a.client_id, secret, code, pending)
            assert got.refresh is not None
            self.accounts.set_token(a.id, got.refresh)
        except (accounts.OAuthError, accounts.InvalidAccount) as e:
            raise Invalid(str(e)) from e
        if not accounts.SERVICES[a.kind].per_resource:
            # One for a resource of its own is asked for when it's first needed.
            self._access[(a.id, "")] = got
        self._done(f"Signed in to the account “{a.name}”", None, account=a.id)
        self._changed("accounts", id=a.id)
        return self._account_described(a)

    def _client_secret(self, a: Account) -> str:
        if not a.client_secret:
            return ""
        self.unlocked(a.client_secret)
        return self.environ().get(a.client_secret, "")

    async def _access_token(self, a: Account, use: str) -> str:
        """A current access token for `use`'s resource, renewed from the refresh token when it's
        about to expire. One the service refuses signs the account out, with a toast and an
        entry in Info."""
        resource = accounts.oauth.resource_of(a.kind, use)
        held = self._access.get((a.id, resource))
        if held is not None and held.expires - EARLY > time.time():
            return held.access
        if self.accounts.token_locked(a.id):
            raise Invalid("The secrets are locked until someone signs in to JIG")
        token = self.accounts.token(a.id)
        if token is None:
            raise Invalid(
                "“{name}” needs signing in: Sign In in Preferences › Connections › Accounts",
                name=a.name,
            )
        try:
            scope = accounts.oauth.resource_scopes(a.kind, a.uses, resource)
            secret = self._client_secret(a)
            got = await accounts.oauth.refresh(a.kind, a.client_id, secret, token, scope)
        except accounts.Revoked as e:
            self._signed_out(a.id)
            self.log.warning(
                f"The account “{a.name}” needs signing in again: {e}",
                notify=True,
                account=a.id,
            )
            self._changed("accounts", id=a.id)
            raise Invalid("“{name}” needs signing in again: {error}", name=a.name, error=e) from e
        except accounts.OAuthError as e:
            raise Invalid(str(e)) from e
        if got.refresh and got.refresh != token:
            self.accounts.set_token(a.id, got.refresh)
        self._access[(a.id, resource)] = got
        return got.access

    async def account_auth(self, id: str, use: str = "mail") -> accounts.Auth:
        """How requests to an account's servers for `use` sign in: its calendars' (and task
        lists'), contacts' or mail's."""
        a = self._account(id)
        if a.oauth:
            # XOAUTH2 names the user as well as giving the token.
            return accounts.Auth(username=a.login(), token=await self._access_token(a, use))
        if not a.password:
            return accounts.Auth(username=a.login())
        self.unlocked(a.password)
        if not self.environ().get(a.password):
            raise Invalid("Its password's variable, {password}, isn't set", password=a.password)
        return accounts.Auth(a.login(), self.environ()[a.password])

    async def account_adapter(self, id: str, use: str) -> accounts.Adapter:
        """What an account's calendars (`use` calendars), task lists (tasks) or address books
        (contacts) are synced through, chosen by its kind. Task lists sign in as calendars do."""
        a = self._account(id)
        auth = await self.account_auth(id, "contacts" if use == "contacts" else "calendars")
        if accounts.KINDS[a.kind].graph:
            if use == "contacts":
                return accounts.graph_contacts.GraphContacts(auth)
            if use == "tasks":
                return accounts.graph_tasks.GraphTasks(auth)
            return accounts.graph_calendars.GraphCalendars(auth)
        return accounts.syncing.Dav(auth, "carddav" if use == "contacts" else "caldav")

    async def test_account(self, id: str) -> dict[str, Any]:
        """Whether an account signs in and what it has: `ok`, in words what it found or what went
        wrong, and how many calendars, address books and mail folders (None for those it isn't
        used for). For mail it signs in to SMTP too, sending nothing."""
        a = self._account(id)
        out: dict[str, Any] = dict.fromkeys(("calendars", "address_books", "folders"))
        out["ok"] = False
        if not a.uses:
            try:
                await self.account_auth(id)
            except Invalid as e:
                return _tested(out, reason(e))
            said = (
                Message("Signed in.")
                if a.oauth
                else Message("Nothing to test: it isn't used for anything yet.")
            )
            return _tested({**out, "ok": True}, said)
        found: list[Message] = []
        graph: dict[str, int] | None = None
        for use in a.uses:
            try:
                auth = await self.account_auth(id, use)
                if use == "mail":
                    n = await (
                        accounts.jmap.test(a.jmap, auth)
                        if a.jmap
                        else accounts.mail.test(a.imap, a.smtp, auth)
                    )
                    out["folders"] = n
                    found.append(_counted("folders", n))
                    continue
                if accounts.KINDS[a.kind].graph:
                    # Calendars, To Do lists and contact folders, asked for once.
                    graph = graph or await accounts.graph.test(auth, a.uses)
                    n = graph["calendars" if use == "calendars" else "address_books"]
                else:
                    url = a.caldav if use == "calendars" else a.carddav
                    if not url:
                        return _tested(out, Message(NO_ADDRESS[use]))
                    n = len(await accounts.collections(url, PROTOCOL[use], auth))
            except (Invalid, accounts.MailError, accounts.DavError) as e:
                return _tested(out, reason(e))
            out["calendars" if use == "calendars" else "address_books"] = n
            found.append(_counted(use, n))
            if graph and use == "calendars":
                found.append(_counted("task_lists", graph["task_lists"]))
        if {"calendars", "contacts"} & set(a.uses):
            # Its calendars and address books are looked for now, rather than within the hour.
            self.syncing.found.pop(id, None)
            self.syncing.found.pop(f"contacts:{id}", None)
            self._wake_sync()
        return _tested({**out, "ok": True}, Message("Connected: {found}.", found=Listed(found)))
