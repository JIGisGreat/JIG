"""Signing in to MCP servers (docs/ai/mcp/signing-in.md): Sign In gives the server's consent page,
the callback keeps what the browser brings back, sealed, and Sign Out forgets it. A session of a
server signed in carries its token (`mcp.Held`); one the server refuses is said, and marks the
server as asking to sign in until it does."""

from __future__ import annotations

import contextlib
import functools
from typing import Any
from urllib.parse import urlsplit

import httpx2 as httpx

from .. import mcp
from ..mcp import Grant, McpServer
from ..messages import Message, reason, said_of
from ..sealed import Locked
from .base import Cause, Invalid, OperationsBase

LOCKED = "The secrets are locked until someone signs in to JIG"


class McpSignInOps(OperationsBase):
    @functools.cached_property
    def mcp_grants(self) -> mcp.Grants:
        """Each server's sign-in, sealed in `settings.json` under `mcp_tokens`."""
        return mcp.Grants.at(self.paths.settings, self.environment)

    @functools.cached_property
    def mcp_sign_ins(self) -> mcp.SignIns:
        """The sign-ins waiting for the user to come back from a consent page."""
        return mcp.SignIns()

    @functools.cached_property
    def mcp_asking(self) -> set[str]:
        """The servers that have asked JIG to sign in since it last did, while the engine runs."""
        return set()

    def _mcp_secret(self, s: McpServer) -> str:
        return mcp.fill(s.client_secret, self.environ())

    def _mcp_auth(self, id: str, spec: mcp.Spec) -> httpx.Auth | None:
        """How a session's requests sign in: the grant's token, renewed as it runs out."""
        grant = self.mcp_grants.get(id)
        if grant is None or grant.tokens is None or grant.url != spec.url:
            return None  # signed in to another address: its token isn't sent here

        def saved(g: Grant) -> None:
            # Renewed in memory, while the secrets are locked.
            with contextlib.suppress(Locked):
                self.mcp_grants.put(id, g)

        return mcp.Held(spec.url, grant, self._mcp_secret(self.mcp_servers.get(id)), saved)

    def _mcp_asked(self, id: str, e: mcp.McpError) -> None:
        """A server that refused JIG for want of signing in, marked so its card says so."""
        if isinstance(e, mcp.NeedsSignIn) and id not in self.mcp_asking:
            self.mcp_asking.add(id)
            self._changed("mcp_servers", id=id)

    def _mcp_reached(self, id: str) -> None:
        if id in self.mcp_asking:
            self.mcp_asking.discard(id)
            self._changed("mcp_servers", id=id)

    async def sign_in_mcp_server(self, id: str, address: str) -> dict[str, Any]:
        """The server's consent page, coming back to `address` (the window's): `url`, or None
        with a message when the server lets JIG in without signing in. Nothing is kept until
        the user agrees there."""
        s = self._mcp_server(id)
        if s.transport != "http":
            raise Invalid(
                "“{name}” is a command: only a server at an address signs in", name=s.name
            )
        parts = urlsplit(address.strip())
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise Invalid(
                "“{address}” isn't JIG's address, such as http://localhost:8730", address=address
            )
        if self.mcp_grants.locked(id):
            raise Invalid(LOCKED)
        spec = self._mcp_spec(s)
        redirect = f"{parts.scheme}://{parts.netloc}{mcp.CALLBACK}"
        had = self.mcp_grants.get(id)
        if s.client_id:
            seed = Grant(
                client=mcp.own_client(s.client_id, "", redirect), redirect=redirect, own=True
            )
        elif had and had.client and not had.own and had.redirect == redirect:
            seed = Grant(client=had.client, redirect=redirect)  # registered for this address
        else:
            seed = Grant(redirect=redirect)
        try:
            url = await self.mcp_sign_ins.begin(
                id, spec.url, dict(spec.headers), seed, self._mcp_secret(s)
            )
        except mcp.McpError as e:
            raise Invalid(reason(e)) from e
        if url is None:
            self.mcp_asking.discard(id)
            said = Message("“{name}” lets JIG in without signing in", name=s.name)
            return {"url": None, "message": str(said), "said": said_of(said)}
        return {"url": url}

    async def finish_mcp_sign_in(
        self, state: str, code: str, error: str = "", iss: str = ""
    ) -> dict[str, Any]:
        """The server's answer at the callback: the code becomes tokens, kept sealed. Only the
        browser the server sends back calls this, with the `state` it was given: there's no
        node, as consent is the user's."""
        flow = self.mcp_sign_ins.take(state)
        if flow is None:
            raise Invalid("This sign-in isn't one JIG is waiting for: start it again")
        s = self._mcp_server(flow.server)
        if s.transport != "http" or self._mcp_spec(s).url != flow.url:
            if flow.task is not None:
                flow.task.cancel()
            raise Invalid("“{name}”'s address changed while signing in: sign in again", name=s.name)
        try:
            grant = await self.mcp_sign_ins.finish(flow, code, state, iss, error)
            self.mcp_grants.put(s.id, grant)
        except mcp.McpError as e:
            raise Invalid("Not signed in to “{name}”: {error}", name=s.name, error=reason(e)) from e
        except Locked as e:
            raise Invalid(LOCKED) from e
        self.mcp_asking.discard(s.id)
        await self.mcp_sessions.close(s.id)
        self._done(f"Signed in to the MCP server “{s.name}”", None, mcp_server=s.id)
        self._changed("mcp_servers", id=s.id)
        return self._mcp_described(s)

    async def sign_out_mcp_server(self, id: str, cause: Cause | None = None) -> dict[str, Any]:
        """Its sign-in forgotten and its session closed; signing in again starts afresh."""
        s = self._mcp_server(id)
        self.mcp_grants.drop(id)
        self.mcp_sign_ins.cancel(id)
        await self.mcp_sessions.close(id)
        self._done(f"Signed out of the MCP server “{s.name}”", cause, mcp_server=id)
        self._changed("mcp_servers", id=id)
        return self._mcp_described(s)

    def reseal_mcp(self, old: bytes, new: bytes) -> None:
        """A new data key, for a new recovery key: the sign-ins sealed again with it."""
        self.mcp_grants.reseal(old, new)
