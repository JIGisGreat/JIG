"""MCP servers (docs/ai/mcp/servers.md#servers): added, changed, removed, and tested by listing
their tools. A variable a server names is filled in only as its session opens, and its value is
never logged or returned: only its name and whether it's set."""

from __future__ import annotations

import functools
from collections.abc import Mapping
from typing import Any

from mcp.client.stdio import DEFAULT_INHERITED_ENV_VARS
from mcp_types import Tool

from .. import mcp
from ..mcp import McpServer
from ..messages import Message, Value, counted, reason, said_of
from .base import Cause, Invalid, NotFound, OperationsBase, by_run_or_agent


def _tool(t: Tool, read_only: tuple[str, ...]) -> dict[str, Any]:
    """A tool as Preferences shows it: what the server says of it, its hints shown and never
    trusted, and whether the user has said it changes nothing."""
    a = t.annotations
    return {
        "name": t.name,
        "title": t.title or (a.title if a else None) or "",
        "description": t.description or "",
        "read_only": t.name in read_only,
        "hints": {
            "read_only": a.read_only_hint if a else None,
            "destructive": a.destructive_hint if a else None,
            "idempotent": a.idempotent_hint if a else None,
            "open_world": a.open_world_hint if a else None,
        },
    }


def _tested(out: dict[str, Any], why: Value) -> dict[str, Any]:
    return {**out, "message": str(why), "said": said_of(why)}


class McpOps(OperationsBase):
    # ── MCP servers (docs/ai/mcp/README.md) ─────────────────────────────────────────

    @functools.cached_property
    def mcp_servers(self) -> mcp.Servers:
        """The servers, saved in `settings.json` with the variables, connections and accounts."""
        return mcp.Servers(self.paths.settings)

    @functools.cached_property
    def mcp_sessions(self) -> mcp.Sessions:
        """The sessions open with servers, while the engine runs."""
        sessions = mcp.Sessions(self.paths.cache / "mcp")
        sessions.auth = self._mcp_auth
        return sessions

    def _mcp_server(self, id: str) -> McpServer:
        try:
            return self._mcp_checked(self.mcp_servers.get(id))
        except LookupError as e:
            raise NotFound(str(e)) from e

    def _mcp_environ(self, s: McpServer) -> Mapping[str, str] | None:
        """The variables as they are now, to tell what a server is by; None while one it names
        is sealed and locked, which can't be read."""
        if any(self._locked(name) for name in s.variables()):
            return None
        return self.environ()

    def _mcp_checked(self, s: McpServer) -> McpServer:
        """The server as it is: its Trusted and Read Only cleared, and said, when a variable it
        names has changed what it runs or reaches since they were set, as a changed field does
        (`Servers.checked`, docs/ai/mcp/servers.md#servers). Looked at as it's used."""
        environ = self._mcp_environ(s)
        if environ is None:
            return s
        now = self.mcp_servers.checked(s.id, environ)
        if (s.trusted or s.read_only) and not (now.trusted or now.read_only):
            self.log.warning(
                f"“{now.name}” runs differently now that its variables have changed, so its "
                "results count as outside again and its tools marked Read Only ask again"
            )
            self._changed("mcp_servers", id=now.id)
        return now

    def _mcp_described(self, s: McpServer) -> dict[str, Any]:
        """As Preferences and List MCP Servers show it: what's saved, the variables it names and
        whether each is set (never their values), whether it's signed in (`signed_in`), and
        `status`, what it still needs: `no_command`, `no_address`, `no_variables`,
        `needs_sign_in` (it refused JIG for want of signing in), or None."""
        environ = self.environ()
        names = [{"name": n, "set": bool(environ.get(n))} for n in s.variables()]
        status = None
        if s.transport == "stdio" and not s.command:
            status = "no_command"
        elif s.transport == "http" and not s.url:
            status = "no_address"
        elif any(not v["set"] for v in names):
            status = "no_variables"
        elif s.id in self.mcp_asking:
            status = "needs_sign_in"
        return {
            **{k: v for k, v in s.stored().items() if k != "seen"},
            "label": mcp.TRANSPORTS[s.transport],
            "variables": names,
            "signed_in": s.transport == "http" and self.mcp_grants.signed_in(s.id),
            "status": status,
        }

    def list_mcp_servers(self) -> list[dict[str, Any]]:
        return [self._mcp_described(self._mcp_checked(s)) for s in list(self.mcp_servers.items)]

    @staticmethod
    def mcp_transports() -> list[dict[str, str]]:
        return [{"transport": k, "label": v} for k, v in mcp.TRANSPORTS.items()]

    def add_mcp_server(
        self,
        name: str = "",
        transport: str = "stdio",
        command: str = "",
        args: list[str] | None = None,
        url: str = "",
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """A new server: a command run on this machine (stdio), or an address (http)."""
        name = name.strip() or (command.strip().split("/")[-1] if command.strip() else "Server")
        try:
            made = self.mcp_servers.add(
                McpServer("", name, transport.strip(), command, tuple(args or ()), url=url)
            )
        except mcp.InvalidServer as e:
            raise Invalid(str(e)) from e
        self._done(f"Added the MCP server “{made.name}”", cause, mcp_server=made.id)
        self._changed("mcp_servers", id=made.id)
        return self._mcp_described(made)

    async def change_mcp_server(
        self, id: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Set its fields (`mcp.FIELDS`). Its session closes, to open again with them; a new
        address or client signs it out, as what it signed in to is gone. Only the user marks a
        tool Read Only, so it's never asked about (docs/ai/mcp/servers.md#read-only-tools)."""
        was = self._mcp_server(id)
        if "read_only" in changes and by_run_or_agent(cause):
            raise Invalid(
                "Only you mark an MCP server's tools Read Only, in Preferences › Connections › MCP"
            )
        try:
            now = self.mcp_servers.change(id, changes, self._mcp_environ(was))
        except mcp.InvalidServer as e:
            raise Invalid(str(e)) from e
        if was.trusted and not now.trusted:  # another server now: untrusted-content.md
            self.log.warning(f"“{now.name}” changed, so its results count as outside again")
        if was.read_only and not now.read_only:
            self.log.warning(f"“{now.name}” changed, so its tools marked Read Only ask again")
        if (now.url, now.client_id, now.transport) != (was.url, was.client_id, was.transport):
            self.mcp_grants.drop(id)
            self.mcp_sign_ins.cancel(id)
            self.mcp_asking.discard(id)
        if set(changes) - {"name", "read_only"}:
            await self.mcp_sessions.close(id)
        self._done(f"Changed the MCP server “{now.name}”", cause, mcp_server=id)
        self._changed("mcp_servers", id=id)
        return self._mcp_described(now)

    async def remove_mcp_server(self, id: str, cause: Cause | None = None) -> dict[str, Any]:
        """Remove it, its session closed. The variables it names stay."""
        gone = self._mcp_server(id)
        described = self._mcp_described(gone)
        await self.mcp_sessions.close(id)
        self.mcp_servers.remove(id)
        self.mcp_sign_ins.cancel(id)
        self.mcp_asking.discard(id)
        self._done(f"Removed the MCP server “{gone.name}”", cause, mcp_server=id)
        self._changed("mcp_servers", id=id)
        return described

    def _mcp_spec(self, s: McpServer) -> mcp.Spec:
        """Its settings with its variables filled in, from the project's or Preferences'. One
        that's sealed, or not set, stops it starting."""
        if s.transport == "stdio" and not s.command:
            raise Invalid("Give “{name}” a command to run first", name=s.name)
        if s.transport == "http" and not s.url:
            raise Invalid("Give “{name}” its address first", name=s.name)
        environ = self.environ()
        for name in s.variables():
            self.unlocked(name)
            if not environ.get(name):
                raise Invalid(
                    "“{server}” names the variable {name}, which isn't set",
                    server=s.name,
                    name=name,
                )

        def filled(text: str) -> str:
            return mcp.fill(text, environ)

        if s.transport == "http":
            if self.mcp_grants.locked(s.id):
                raise Invalid("The secrets are locked until someone signs in to JIG")
            headers = tuple((k, filled(v)) for k, v in s.headers.items())
            oauth = self.mcp_grants.signed_in(s.id)
            return mcp.Spec("http", url=filled(s.url), headers=headers, oauth=oauth)
        # The few variables any program needs, from the engine's (PATH, HOME), then its own.
        usual = {k: environ[k] for k in DEFAULT_INHERITED_ENV_VARS if k in environ}
        env = {**usual, **{k: filled(v) for k, v in s.env.items()}}
        return mcp.Spec(
            "stdio",
            command=filled(s.command),
            args=tuple(filled(a) for a in s.args),
            env=tuple(env.items()),
            # In the files folder, where relative paths in its arguments are, while it exists.
            cwd=str(self.paths.files) if self.paths.files.is_dir() else "",
        )

    async def mcp_tools(self, id: str, fresh: bool = False) -> list[Tool]:
        """Every tool a server has, its session opened if it isn't."""
        s = self._mcp_server(id)
        try:
            found = await self.mcp_sessions.tools(id, self._mcp_spec(s), fresh)
        except mcp.McpError as e:
            raise Invalid(self._mcp_failure(s, e)) from e
        self._mcp_reached(id)
        return found

    def _mcp_failure(self, s: McpServer, e: mcp.McpError) -> Value:
        """What went wrong, with the last of what a command said on its way out."""
        self._mcp_asked(s.id, e)
        said = self.mcp_sessions.errors(s.id) if s.transport == "stdio" else ""
        if not said:
            return reason(e)
        return Message("{error}. It said: {said}", error=reason(e), said=said)

    async def test_mcp_server(self, id: str) -> dict[str, Any]:
        """Whether a server starts or answers, and its tools: `ok`, in words what it found or
        what went wrong, and each tool's name, title, description, hints, and whether the user
        has marked it Read Only."""
        s = self._mcp_server(id)
        out: dict[str, Any] = {"ok": False, "tools": []}
        try:
            spec = self._mcp_spec(s)
            found = await self.mcp_sessions.tools(id, spec, fresh=True)
        except Invalid as e:
            return _tested(out, reason(e))
        except mcp.McpError as e:
            return _tested(out, self._mcp_failure(s, e))
        self._mcp_reached(id)
        tools = [_tool(t, s.read_only) for t in found]
        said = counted("Connected: {n} tool.", "Connected: {n} tools.", n=len(tools))
        return _tested({**out, "ok": True, "tools": tools}, said)

    async def stop_mcp(self) -> None:
        """Every session closed, and JIG's own server stopped, as the engine stops."""
        await self.mcp_sessions.close_all()
        if serving := self.__dict__.get("mcp_serving"):
            await serving.stop()


# ── The user's alone (docs/architecture/operations/how-it-works.md#the-exceptions) ─────────


def trust_mcp_server(ops: McpOps, id: str, trusted: bool) -> dict[str, Any]:
    """Trust an MCP server, so its tools' results don't count as read from outside, or stop
    (docs/architecture/safeguards/untrusted-content.md#trusted-mcp-servers). Deliberately not a
    method of `Operations`: only Preferences calls this, through its endpoint, from a signed-in
    browser, so no workflow, agent or token can trust a server for the user."""
    s = ops._mcp_server(id)
    if s.trusted == trusted:
        return ops._mcp_described(s)
    now = ops.mcp_servers.trust(id, trusted, ops._mcp_environ(s))
    said = (
        f"Trusted the MCP server “{now.name}”: its results don't count as read from outside"
        if trusted
        else f"Stopped trusting the MCP server “{now.name}”"
    )
    ops._done(said, None, mcp_server=id)
    ops.security.note("mcp_trusted" if trusted else "mcp_untrusted", said)
    ops._changed("mcp_servers", id=id)
    return ops._mcp_described(now)
