"""Values kept sealed in a JSON file under one field, by id: accounts' refresh tokens
(`accounts/records.py`) and MCP servers' sign-ins (`mcp/oauth.py`) in `settings.json`, and SSH
keys' private halves in `ssh_keys.json` (`ssh/store.py`). Each is sealed with the
account's data key as the secret variables are (docs/architecture/sign-in/secrets.md#secrets), or
plain while there's no account to seal with, and sealed once there is; never in the environment,
where programs and nodes would see it."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any, Protocol

from .account import keys
from .storage import read_json, write_json


class Sealing(Protocol):
    """What seals them: the environment, which holds the account's data key once the password
    has opened it, and says whether there's an account to seal with."""

    key: bytes | None

    def sealing(self) -> bool: ...


class Locked(Exception):
    """The secrets are locked: nothing can be sealed until someone signs in to JIG."""


class Sealed:
    def __init__(
        self, file: Path, field: str, prefix: str, sealer: Sealing, mode: int | None = None
    ):
        self.file = file
        # The file's permissions when it's written: 0600 for one that holds nothing else.
        self.mode = mode
        self.field = field
        # What each is sealed under, with its id: `account:<id>`.
        self.prefix = prefix
        self.sealer = sealer

    def _all(self) -> tuple[dict[str, Any], dict[str, Any]]:
        data = read_json(self.file)
        stored = data.get(self.field)
        return data, stored if isinstance(stored, dict) else {}

    def _name(self, id: str) -> str:
        return f"{self.prefix}:{id}"

    def has(self, id: str) -> bool:
        return id in self._all()[1]

    def locked(self, id: str) -> bool:
        """Sealed, and the password hasn't opened the secrets since the engine started."""
        stored = self._all()[1].get(id)
        return isinstance(stored, dict) and self.sealer.key is None

    def locked_ids(self) -> set[str]:
        """Every id `locked` would say is, the file read once: for a listing."""
        if self.sealer.key is not None:
            return set()
        return {id for id, v in self._all()[1].items() if isinstance(v, dict)}

    def opened(self) -> dict[str, str]:
        """Every value that can be read now, by id, the file read once and nothing written:
        plain ones as they are, sealed ones the key opens. Sealing a plain one and forgetting one
        the key doesn't open are left to `get` and to the owner's own handling of a new key."""
        key, out = self.sealer.key, {}
        for id, stored in self._all()[1].items():
            if isinstance(stored, str):
                out[id] = stored
            elif key is not None and isinstance(stored, dict):
                try:
                    out[id] = keys.unseal(key, self._name(id), str(stored.get("sealed")))
                except keys.WrongKey:
                    continue
        return out

    def get(self, id: str) -> str | None:
        """Its value; None when it has none, or the key doesn't open it (a reset without the
        recovery key), which is then forgotten."""
        stored = self._all()[1].get(id)
        if isinstance(stored, str):
            if self.sealer.key is not None:
                self.set(id, stored)  # saved before there was an account: sealed now
            return stored
        if not isinstance(stored, dict) or not isinstance(stored.get("sealed"), str):
            return None
        key = self.sealer.key
        if key is None:
            return None
        try:
            return keys.unseal(key, self._name(id), stored["sealed"])
        except keys.WrongKey:
            self.drop(id)
            return None

    def set(self, id: str, value: str) -> None:
        key = self.sealer.key
        if key is None and self.sealer.sealing():
            raise Locked
        data, stored = self._all()
        stored[id] = value if key is None else {"sealed": keys.seal(key, self._name(id), value)}
        data[self.field] = stored
        write_json(self.file, data, self.mode)

    def drop(self, id: str) -> None:
        data, stored = self._all()
        if stored.pop(id, None) is not None:
            data[self.field] = stored
            write_json(self.file, data, self.mode)

    def keep(self, data: dict[str, Any], ids: Iterable[str]) -> None:
        """Only those of `ids`, in settings being saved."""
        stored = data.get(self.field)
        if isinstance(stored, dict):
            kept = set(ids)
            data[self.field] = {k: v for k, v in stored.items() if k in kept}

    def reseal(self, old: bytes, new: bytes) -> None:
        """A new data key: every value sealed again with it. One the old key doesn't open is
        forgotten."""
        data, stored = self._all()
        for id, value in list(stored.items()):
            try:
                plain = (
                    keys.unseal(old, self._name(id), value["sealed"])
                    if isinstance(value, dict)
                    else str(value)
                )
            except (keys.WrongKey, KeyError, TypeError):
                del stored[id]
                continue
            stored[id] = {"sealed": keys.seal(new, self._name(id), plain)}
        data[self.field] = stored
        write_json(self.file, data, self.mode)
