"""Known hosts (docs/architecture/ssh-keys/hosts.md#known-hosts): the SSH hosts JIG trusts, scanned
and confirmed by fingerprint, imported from known_hosts lines, listed and removed, as Preferences ›
Connections › SSH Keys and the known host nodes do. Nothing is trusted on first sight: a scan
only shows a host's keys, and Add keeps only those whose fingerprints the caller gives."""

from __future__ import annotations

import functools
import tempfile
from pathlib import Path
from typing import Any

from .. import ssh
from ..messages import Message
from .base import Cause, Invalid, NotFound, OperationsBase
from .errors import HostKeyChanged, Unavailable

# Where ssh-keyscan runs: it reads and writes no files, so any folder that's there.
WHERE = Path(tempfile.gettempdir())
# Pasted known_hosts text past this is refused.
PASTED_MOST = 1024 * 1024


def _refused(e: ssh.InvalidHost | ssh.ScanFailed) -> Invalid | Unavailable:
    said = Message.taken(str(e), e.said())
    if isinstance(e, ssh.ScanFailed):
        return Unavailable(said)
    # A changed key has a code of its own, so Preferences warns of it (`host_key_changed`).
    return HostKeyChanged(said) if isinstance(e, ssh.HostKeyChanged) else Invalid(said)


def _described(k: ssh.HostKey) -> dict[str, Any]:
    """As Preferences and List Known Hosts show one: the host and port, the name known_hosts
    gives it, the key's type, fingerprint and public line, and when it was added."""
    return {
        "host": k.host,
        "port": k.port,
        "name": k.name,
        "type": k.type,
        "fingerprint": k.fingerprint,
        "key": f"{k.type} {k.key}",
        "added": k.added,
    }


def _keys(keys: list[ssh.HostKey]) -> str:
    """Keys as the log names them."""
    return ", ".join(f"{k.name} {k.type} {k.fingerprint}" for k in keys)


class KnownHostOps(OperationsBase):
    @functools.cached_property
    def known_hosts(self) -> ssh.KnownHosts:
        """The hosts in the config folder's `known_hosts`, which ssh is given (F48c)."""
        return ssh.KnownHosts(self.paths.known_hosts)

    def _host(self, host: Any, port: Any) -> tuple[str, int]:
        try:
            return ssh.target(host, port)
        except ssh.InvalidHost as e:
            raise _refused(e) from e

    async def _scanned(self, host: str, port: int, timeout: float) -> list[ssh.HostKey]:
        try:
            return await ssh.scan(host, port, self._program_env(), WHERE, timeout)
        except (ssh.InvalidHost, ssh.ScanFailed) as e:
            raise _refused(e) from e

    def _trusted(self, keys: list[ssh.HostKey], cause: Cause | None) -> dict[str, Any]:
        try:
            added, already = self.known_hosts.add(keys)
        except ssh.InvalidHost as e:
            raise _refused(e) from e
        if added:
            self._done(f"Trusted the SSH host keys {_keys(added)}", cause)
            self._changed("known_hosts")
        return {"added": [_described(k) for k in added], "kept": [_described(k) for k in already]}

    def list_known_hosts(self) -> list[dict[str, Any]]:
        return [_described(k) for k in self.known_hosts.items()]

    async def scan_ssh_host(
        self, host: str, port: Any = ssh.PORT, timeout: float = ssh.SCAN_TIMEOUT
    ) -> dict[str, Any]:
        """A host's keys, fetched and shown, none trusted: each one's status is `new` (not
        kept), `kept`, or `changed` (a different key of its type is kept: the host was set up
        again, or someone is in the way), with the kept one's fingerprint."""
        name, number = self._host(host, port)
        found = await self._scanned(name, number, timeout)
        kept = self.known_hosts.at(name, number)
        keys: list[dict[str, Any]] = []
        for k in found:
            mine = next((x for x in kept if x.type == k.type), None)
            out = {key: v for key, v in _described(k).items() if key != "added"}
            out["status"] = "new" if mine is None else "kept" if mine.key == k.key else "changed"
            out["kept_fingerprint"] = mine.fingerprint if mine is not None else ""
            keys.append(out)
        return {
            "host": name,
            "port": number,
            "name": ssh.named(name, number),
            "keys": keys,
            "known": bool(kept),
            "changed": any(k["status"] == "changed" for k in keys),
        }

    async def add_known_host(
        self,
        host: str,
        port: Any = ssh.PORT,
        fingerprints: Any = (),
        timeout: float = ssh.SCAN_TIMEOUT,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Trust a host's keys: it's scanned again, and the keys with the fingerprints given
        are kept, once checked with its owner. Refused, nothing kept, when the host doesn't
        offer one of them, or offers a different key of a type kept for it."""
        if isinstance(fingerprints, str):
            fingerprints = [f for f in fingerprints.replace(",", " ").split() if f]
        if not isinstance(fingerprints, list | tuple) or not fingerprints:
            raise Invalid(
                "Give the fingerprints of the keys to trust, from Scan SSH Host, once you've "
                "checked them with the host's owner"
            )
        try:
            wanted = list(dict.fromkeys(ssh.fingerprint_given(f) for f in fingerprints))
        except ssh.InvalidHost as e:
            raise _refused(e) from e
        name, number = self._host(host, port)
        offered = {k.fingerprint: k for k in await self._scanned(name, number, timeout)}
        missing = [f for f in wanted if f not in offered]
        if missing:
            raise Invalid(
                "{host} doesn't offer the key {fingerprint}: it offers {offered}. Nothing was "
                "trusted",
                host=ssh.named(name, number),
                fingerprint=missing[0],
                offered=", ".join(offered),
            )
        done = self._trusted([offered[f] for f in wanted], cause)
        return {"host": name, "port": number, "name": ssh.named(name, number), **done}

    def import_known_hosts(self, text: str, cause: Cause | None = None) -> dict[str, Any]:
        """Trust the keys in known_hosts lines as given (`host type key`, several hosts to a
        line with commas, `[host]:port` for another port). Every line is checked first, and
        nothing is kept if one is wrong: a hashed name, a pattern, a marker, a key that isn't
        what it says, or a different key of a type kept for its host."""
        if len(text) > PASTED_MOST:
            raise Invalid("That's too long to be known_hosts lines")
        keys: list[ssh.HostKey] = []
        for number, line in enumerate(text.splitlines(), 1):
            try:
                keys.extend(k for k in ssh.parse(line) if k not in keys)
            except ssh.InvalidHost as e:
                raise Invalid("Line {number}: {why}", number=number, why=e) from e
        if not keys:
            raise Invalid(
                "There's no known_hosts line: give lines such as ssh-keyscan writes, a host, a "
                "key type and the key"
            )
        return self._trusted(keys, cause)

    def remove_known_host(
        self, host: str, port: Any = ssh.PORT, fingerprint: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """Stop trusting a host: all its keys, or the one with `fingerprint`."""
        name, number = self._host(host, port)
        try:
            one = ssh.fingerprint_given(fingerprint) if fingerprint.strip() else ""
            gone = self.known_hosts.remove(name, number, one)
        except ssh.InvalidHost as e:
            raise _refused(e) from e
        except LookupError as e:
            if fingerprint.strip():
                raise NotFound(
                    "JIG doesn't trust the key {fingerprint} for {host}",
                    fingerprint=fingerprint.strip(),
                    host=ssh.named(name, number),
                ) from e
            raise NotFound("JIG doesn't trust {host}", host=ssh.named(name, number)) from e
        self._done(f"Stopped trusting the SSH host keys {_keys(gone)}", cause)
        self._changed("known_hosts")
        return {
            "host": name,
            "port": number,
            "name": ssh.named(name, number),
            "removed": [_described(k) for k in gone],
        }
