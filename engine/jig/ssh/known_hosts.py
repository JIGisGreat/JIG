"""The SSH hosts JIG trusts (docs/architecture/ssh-keys/hosts.md#known-hosts): `known_hosts` in the
config folder, in OpenSSH's own format so ssh reads it as a `UserKnownHostsFile`, each host's name
plain (not hashed) so it can be listed, one host to a line, with the date it was added as the
comment ssh skips. A host keeps one key of each type, as ssh compares them: a different key of a
type kept is a changed host key, refused until the kept one is removed."""

from __future__ import annotations

import threading
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from ..storage import write_atomic
from .hosts import HostKey, HostKeyChanged, InvalidHost, parse

HEADER = (
    "# The SSH hosts JIG trusts, kept by JIG (docs/architecture/ssh-keys/hosts.md#known-hosts): "
    "add and remove them through JIG.\n"
)


class KnownHosts:
    def __init__(self, file: Path):
        self.file = file
        self._lock = threading.RLock()

    def items(self) -> list[HostKey]:
        try:
            text = self.file.read_text(encoding="utf-8")
        except FileNotFoundError:
            return []
        out: list[HostKey] = []
        for line in text.splitlines():
            try:
                out.extend(k for k in parse(line) if k not in out)
            except InvalidHost:
                continue  # written by hand: left out, and dropped at the next change
        return out

    def at(self, host: str, port: int) -> list[HostKey]:
        return [k for k in self.items() if k.at(host, port)]

    def _save(self, items: list[HostKey]) -> None:
        write_atomic(self.file, HEADER + "".join(k.line() + "\n" for k in items), 0o600)

    def add(self, keys: list[HostKey]) -> tuple[list[HostKey], list[HostKey]]:
        """Keep host keys, each dated now: those added, and those kept already. Refused, with
        nothing kept, when one differs from the key of its type kept for its host."""
        with self._lock:
            items = self.items()
            now = datetime.now(UTC).isoformat(timespec="seconds")
            added: list[HostKey] = []
            already: list[HostKey] = []
            for k in keys:
                same = next(
                    (x for x in [*items, *added] if x.at(k.host, k.port) and x.type == k.type),
                    None,
                )
                if same is None:
                    added.append(replace(k, added=now))
                elif same.key != k.key:
                    raise HostKeyChanged(
                        "{host}'s {type} key is {new}, not the {kept} JIG trusts. The host may "
                        "have been set up again, or someone may be in the way: check with its "
                        "owner, then remove the kept key and add the new one",
                        host=k.name,
                        type=k.type,
                        new=k.fingerprint,
                        kept=same.fingerprint,
                    )
                elif same in items and same not in already:
                    already.append(same)
            if added:
                self._save([*items, *added])
            return added, already

    def remove(self, host: str, port: int, fingerprint: str = "") -> list[HostKey]:
        """Stop trusting a host: all its keys, or the one with `fingerprint`. LookupError for
        none."""
        with self._lock:
            items = self.items()
            gone = [
                k
                for k in items
                if k.at(host, port) and (not fingerprint or k.fingerprint == fingerprint)
            ]
            if not gone:
                raise LookupError(host)
            self._save([k for k in items if k not in gone])
            return gone

    def reset(self) -> None:
        """None at all, as on a first start."""
        with self._lock:
            self.file.unlink(missing_ok=True)
