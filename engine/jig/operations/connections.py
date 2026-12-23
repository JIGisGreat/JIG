"""Connections to the services models run on (docs/ai/models/connections.md)."""

from __future__ import annotations

import functools
from typing import Any
from urllib.parse import urlsplit

from .. import pacing, providers
from ..messages import Message, Value, reason, said_of
from ..providers.demand import Demand
from ..providers.service import Service
from .base import (
    Cause,
    Invalid,
    NotFound,
    OperationsBase,
)


class ConnectionOps(OperationsBase):
    # ── Connections (docs/ai/models/connections.md) ──────────────────────────
    # A key's value is never logged or returned: only its variable's name, and whether it's set.

    def _connection(self, id: str) -> providers.Connection:
        try:
            return self.connections.get(id)
        except LookupError as e:
            raise NotFound(str(e)) from e

    def _described(self, c: providers.Connection) -> dict[str, Any]:
        return c.describe(self.settings(), self.environ())

    def list_connections(self) -> list[dict[str, Any]]:
        return [self._described(c) for c in self.connections.items]

    def connection_kinds(self) -> list[dict[str, Any]]:
        """The kinds a connection can be, for Preferences: each one's label, the address an
        empty one means and what to say of it, and its key's usual variable."""
        settings = self.settings()
        return [
            {
                "kind": k,
                "label": p.label,
                "address": p.default_url(settings),
                "hint": p.hint,
                "key": p.key_variable,
                "manages": p.manages,
                "addable": p.addable,
            }
            for k, p in providers.KINDS.items()
        ]

    def add_connection(
        self,
        kind: str,
        name: str = "",
        url: str = "",
        key: str | None = None,
        local: bool | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        try:
            made = self.connections.add(kind, name, url, key, local)
        except providers.InvalidConnection as e:
            raise Invalid(str(e)) from e
        self._done(f"Added the connection “{made.name}”", cause, connection=made.id)
        self._changed("connections", id=made.id)
        return self._described(made)

    def change_connection(
        self, id: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        self._connection(id)
        try:
            now = self.connections.change(id, changes)
        except providers.InvalidConnection as e:
            raise Invalid(str(e)) from e
        self._done(f"Changed the connection “{now.name}”", cause, connection=id)
        self._changed("connections", id=id)
        return self._described(now)

    def remove_connection(self, id: str, cause: Cause | None = None) -> dict[str, Any]:
        gone = self._connection(id)
        try:
            self.connections.remove(id)
        except providers.InvalidConnection as e:
            raise Invalid(str(e)) from e
        self._done(f"Removed the connection “{gone.name}”", cause, connection=id)
        self._changed("connections", id=id)
        return self._described(gone)

    async def test_connection(self, id: str) -> dict[str, Any]:
        """Whether a connection answers: `ok`, and in words what it said or what went wrong."""
        c = self._connection(id)
        said: Value
        if c.key and self._locked(c.key):
            said = Message("Its key, {key}, is locked until someone signs in.", key=c.key)
        elif c.key and not self.environ().get(c.key):
            said = Message("Its key's variable, {key}, isn't set.", key=c.key)
        else:
            try:
                said = await self.provider(id).test()
            except providers.Unreachable as e:
                said = e.short()  # the user is where its address is set
            except providers.ProviderError as e:
                said = reason(e)
            else:
                return {"ok": True, "message": str(said), "said": said_of(said)}
        return {"ok": False, "message": str(said), "said": said_of(said)}

    def provider(self, id: str) -> providers.Provider:
        c = self._connection(id)
        if c.key:
            self.unlocked(c.key)
        return self._provider(c)

    def _provider(self, c: providers.Connection) -> providers.Provider:
        """A connection's adapter, JIG's with its runtime. An online service's, one whose
        address isn't on this machine or the local network, counts its use today against the
        limit, by its kind and host, so a connection removed and added again counts on
        (docs/architecture/safeguards/what-goes-out.md#spending)."""
        settings = self.settings()
        p = c.provider(settings, self.environ(), self.runtime, self.demand, self.pytorch)
        if isinstance(p, Service) and c.kind != "jig":
            host = pacing.site_of(urlsplit(c.address(settings)).hostname or "")
            if not pacing.local(host):
                p.budget = self.budget(f"tokens:{c.kind}:{host}")
        return p

    @functools.cached_property
    def demand(self) -> Demand:
        """The models loaded on this machine, JIG's and Ollama's, sharing its GPU
        (docs/ai/models/runtime.md#loading-by-demand)."""
        return Demand(
            self._local_providers,
            lambda: self.engine_settings().keep_loaded,
            lambda said: self._done(said, {"kind": "jig"}),
            lambda: self.engine_settings().default_context,
        )

    def _local_providers(self) -> list[providers.Provider]:
        """The adapters of the connections that load models on this machine."""
        settings, environ = self.settings(), self.environ()
        return [
            c.provider(settings, environ, self.runtime, self.demand, self.pytorch)
            for c in self.connections.items
            if providers.KINDS[c.kind].manages and c.is_local(settings)
        ]
