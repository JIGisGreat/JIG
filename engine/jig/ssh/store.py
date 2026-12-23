"""The SSH keys JIG keeps (docs/architecture/ssh-keys/keys.md#how-theyre-kept): `ssh_keys.json` in
the config folder, mode 0600, each key's name, type, comment, fingerprint, public half, date, hosts
and Rotate After plain under `keys`, and its private half under `private`, sealed with the
account's data key under `ssh-key:<id>` (`sealed.py`), so it can't be moved to another key."""

from __future__ import annotations

import re
import secrets
import threading
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from ..account import keys as account_keys
from ..sealed import Locked, Sealed, Sealing
from ..storage import read_json, write_json
from .keys import InvalidKey, Pair

FIELD = "private"
PREFIX = "ssh-key"
# What Edit SSH Key changes; the rest is the key's own.
FIELDS = ("name", "comment", "hosts", "rotate_after")
# A key's states: in use, or kept after Rotate until it's removed.
STATES = ("active", "replaced")
# What Rotate makes in place of each type: an imported ECDSA key's replacement is Ed25519.
ROTATED = {"ed25519": "ed25519", "rsa": "rsa", "ecdsa": "ed25519"}
# A host pattern as SSH's `Host` takes one: a name or address, `*` and `?`, `!` before one to
# leave it out, `[host]:port`. No spaces or commas, which would make it several.
HOST = re.compile(r"^!?[A-Za-z0-9._*?:\[\]%-]{1,255}$")
NAME_MOST = 120
COMMENT_MOST = 255


@dataclass(frozen=True)
class SshKey:
    id: str
    name: str
    type: str
    bits: int
    fingerprint: str
    # The public half without its comment: `ssh-ed25519 AAAA…`.
    public: str
    created: str
    comment: str = ""
    # Host patterns it's for; none is any host.
    hosts: tuple[str, ...] = field(default_factory=tuple)
    # Days after `created` it's due to be rotated; None is never.
    rotate_after: int | None = None
    state: str = "active"
    # The key Rotate made in its place, once it's `replaced`.
    replaced_by: str = ""

    def due(self) -> datetime | None:
        """When it's due to be rotated: its Rotate After days after it was made; None when it
        has none, or it's been replaced already."""
        if self.rotate_after is None or self.state != "active":
            return None
        try:
            made = datetime.fromisoformat(self.created)
        except ValueError:
            return None
        made = made if made.tzinfo else made.replace(tzinfo=UTC)
        return made + timedelta(days=self.rotate_after)


def _hosts(value: Any) -> tuple[str, ...]:
    if value is None or value == "":
        return ()
    if isinstance(value, str):
        value = [h for h in re.split(r"[\s,]+", value) if h]
    if not isinstance(value, list | tuple) or not all(isinstance(h, str) for h in value):
        raise InvalidKey("hosts is a list of host patterns, such as github.com or *.example.org")
    out: list[str] = []
    for h in (h.strip() for h in value):
        if not h:
            continue
        if not HOST.match(h):
            raise InvalidKey(
                "{host} isn't a host pattern: a name or address, with * and ? if you like",
                host=repr(h),
            )
        if h not in out:
            out.append(h)
    return tuple(out)


def _rotate_after(value: Any) -> int | None:
    if value is None or value == "" or value == 0:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float) or value != int(value):
        raise InvalidKey("rotate_after is a whole number of days, or null for never")
    if value < 1:
        raise InvalidKey("rotate_after is a number of days, 1 or more, or null for never")
    return int(value)


def _text(value: Any, what: str, most: int, empty: bool) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise InvalidKey("{field} is text", field=what)
    value = value.strip()
    if "\n" in value or "\r" in value:
        raise InvalidKey("{field} is one line", field=what)
    if not value and not empty:
        raise InvalidKey("A key needs a name")
    if len(value) > most:
        raise InvalidKey("{field} is at most {most} characters", field=what, most=most)
    return value


def _checked(k: SshKey) -> SshKey:
    return replace(
        k,
        name=_text(k.name, "name", NAME_MOST, False),
        comment=_text(k.comment, "comment", COMMENT_MOST, True),
        hosts=_hosts(list(k.hosts)),
        rotate_after=_rotate_after(k.rotate_after),
    )


def _new_id(items: list[SshKey]) -> str:
    taken = {k.id for k in items}
    id = secrets.token_hex(4)
    while id in taken:
        id = secrets.token_hex(4)
    return id


class SshKeys:
    def __init__(self, file: Path, sealer: Sealing):
        self.file = file
        self.sealer = sealer
        self.private = Sealed(file, FIELD, PREFIX, sealer, mode=0o600)
        self._lock = threading.RLock()

    def items(self) -> list[SshKey]:
        stored = read_json(self.file).get("keys")
        out: list[SshKey] = []
        for k in stored if isinstance(stored, list) else []:
            try:
                out.append(SshKey(**{**k, "hosts": tuple(k.get("hosts") or ())}))
            except (TypeError, AttributeError):
                continue  # one written by a later JIG, or by hand: left out, not fatal
        return out

    def get(self, id: str) -> SshKey:
        found = next((k for k in self.items() if k.id == id), None)
        if found is None:
            raise LookupError(f"There's no SSH key {id!r}")
        return found

    def locked(self, id: str) -> bool:
        """Its private half sealed, and the secrets not unlocked since the engine started."""
        return self.private.locked(id)

    def locked_ids(self) -> set[str]:
        """The ids of every locked key, the file read once: for a listing of them all."""
        return self.private.locked_ids()

    def lendable(self) -> list[tuple[SshKey, str]]:
        """Each key whose private half can be opened now, with it, active keys first and then
        those Rotate replaced: what the agent lends. Read under the store's lock, writing
        nothing (sealing a plain half or dropping an unopened one is `use_key`'s)."""
        with self._lock:
            items = self.items()
            halves = self.private.opened()
        ordered = sorted(items, key=lambda k: k.state != "active")
        return [(k, halves[k.id]) for k in ordered if k.id in halves]

    def can_seal(self) -> bool:
        """Whether a private half can be kept now: unlocked, or no account to seal with."""
        return self.sealer.key is not None or not self.sealer.sealing()

    def _save(self, items: list[SshKey]) -> None:
        data = read_json(self.file)
        data["keys"] = [{**asdict(k), "hosts": list(k.hosts)} for k in items]
        self.private.keep(data, (k.id for k in items))
        write_json(self.file, data, 0o600)

    def add(
        self,
        pair: Pair,
        name: str,
        comment: str = "",
        hosts: Any = (),
        rotate_after: Any = None,
    ) -> SshKey:
        """Keep a pair, its private half sealed. Refused while the secrets are locked (it
        couldn't be sealed), and for a key kept already (the same fingerprint)."""
        with self._lock:
            items = self.items()
            same = next((k for k in items if k.fingerprint == pair.fingerprint), None)
            if same is not None:
                raise InvalidKey(
                    "JIG keeps that key already, as “{name}” ({fingerprint})",
                    name=same.name,
                    fingerprint=same.fingerprint,
                )
            if not self.can_seal():
                raise Locked
            id = _new_id(items)
            made = _checked(
                SshKey(
                    id=id,
                    name=name,
                    type=pair.type,
                    bits=pair.bits,
                    fingerprint=pair.fingerprint,
                    public=pair.public,
                    created=datetime.now(UTC).isoformat(timespec="seconds"),
                    comment=comment,
                    hosts=tuple(hosts) if isinstance(hosts, list | tuple) else hosts,
                    rotate_after=rotate_after,
                )
            )
            self.private.set(id, pair.private)
            self._save([*items, made])
            return made

    def rotate(self, id: str, pair: Pair) -> tuple[SshKey, SshKey]:
        """Keep `pair` in place of key `id`: the new key takes its name, comment, hosts and
        Rotate After, and the old one is kept, `replaced` and linked to it, until it's removed.
        Refused while the secrets are locked, and for a key replaced already. The new key and
        the old, as kept."""
        with self._lock:
            items = self.items()
            old = self.get(id)
            if old.state != "active":
                raise InvalidKey(
                    "The SSH key “{name}” has been replaced already: rotate its replacement",
                    name=old.name,
                )
            if not self.can_seal():
                raise Locked
            made = replace(
                old,
                id=_new_id(items),
                type=pair.type,
                bits=pair.bits,
                fingerprint=pair.fingerprint,
                public=pair.public,
                created=datetime.now(UTC).isoformat(timespec="seconds"),
                state="active",
                replaced_by="",
            )
            was = replace(old, state="replaced", replaced_by=made.id)
            self.private.set(made.id, pair.private)
            self._save([was if k.id == id else k for k in items] + [made])
            return made, was

    def change(self, id: str, changes: Mapping[str, Any]) -> SshKey:
        """Set its `FIELDS`; its type, halves, fingerprint and date stay."""
        wrong = sorted(set(changes) - set(FIELDS))
        if wrong:
            raise InvalidKey(
                "an SSH key has no field {wrong} to change: it has {fields}",
                wrong=repr(wrong[0]),
                fields=", ".join(FIELDS),
            )
        with self._lock:
            items = self.items()
            was = self.get(id)
            fields = dict(changes)
            if "hosts" in fields:
                fields["hosts"] = _hosts(fields["hosts"])
            now = _checked(replace(was, **fields))
            self._save([now if k.id == id else k for k in items])
            return now

    def remove(self, id: str) -> SshKey:
        with self._lock:
            gone = self.get(id)
            self._save([k for k in self.items() if k.id != id])
            return gone

    def reset(self) -> None:
        """None at all, as on a first start."""
        with self._lock:
            self.file.unlink(missing_ok=True)

    def use_key(self, key: bytes) -> list[SshKey]:
        """The account's data key, given at setup or unlocking: private halves kept plain before
        there was an account are sealed with it, and keys whose private half it doesn't open (a
        reset without the recovery key left them) are removed, and given."""
        with self._lock:
            data = read_json(self.file)
            stored = data.get(FIELD)
            stored = stored if isinstance(stored, dict) else {}
            unopened: set[str] = set()
            changed = False
            for id, value in list(stored.items()):
                name = f"{PREFIX}:{id}"
                if isinstance(value, str):
                    stored[id] = {"sealed": account_keys.seal(key, name, value)}
                    changed = True
                    continue
                try:
                    account_keys.unseal(key, name, value["sealed"])
                except (account_keys.WrongKey, KeyError, TypeError):
                    unopened.add(id)
            items = self.items()
            gone = [k for k in items if k.id in unopened or k.id not in stored]
            if changed or gone:
                data[FIELD] = stored
                write_json(self.file, data, 0o600)
                self._save([k for k in items if k not in gone])
            return gone

    def reseal(self, old: bytes, new: bytes) -> None:
        """A new data key, for a new recovery key: every private half sealed again with it."""
        with self._lock:
            self.private.reseal(old, new)
