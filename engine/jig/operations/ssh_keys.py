"""SSH keys (docs/architecture/ssh-keys/README.md): made, imported, changed and deleted, as
Preferences › Connections › SSH Keys and the SSH key nodes do. A key's private half is sealed as
it's kept and never leaves the engine: nothing here returns it, logs it or puts it in a package."""

from __future__ import annotations

import functools
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from .. import ssh
from ..sealed import Locked
from .base import Cause, Invalid, NotFound, OperationsBase
from .errors import WrongPassphrase

LOCKED = "The secrets are locked until someone signs in to JIG: an SSH key can't be kept until then"


class SshKeyOps(OperationsBase):
    @functools.cached_property
    def ssh_keys(self) -> ssh.SshKeys:
        """The keys in `ssh_keys.json`, sealed with the account's data key."""
        return ssh.SshKeys(self.paths.ssh_keys, self.environment)

    def _ssh_key(self, id: str) -> ssh.SshKey:
        try:
            return self.ssh_keys.get(id.strip())
        except LookupError as e:
            raise NotFound("There's no SSH key {id}", id=id) from e

    def _ssh_described(self, k: ssh.SshKey, locked: set[str] | None = None) -> dict[str, Any]:
        """As Preferences and List SSH Keys show it: everything kept plain, the public half as
        an `authorized_keys` line, and whether it's locked (from `locked`, the locked ids a
        listing read once, when given). Never the private half."""
        out = {**asdict(k), "hosts": list(k.hosts)}
        out["public_key"] = ssh.line(k.public, k.comment)
        out["locked"] = k.id in locked if locked is not None else self.ssh_keys.locked(k.id)
        # When it's due to be rotated, and whether that's come (ssh-keys.md#rotate-after).
        due = k.due()
        out["due_at"] = due.isoformat(timespec="seconds") if due else None
        out["due"] = due is not None and due <= datetime.now(UTC)
        return out

    def list_ssh_keys(self) -> list[dict[str, Any]]:
        locked = self.ssh_keys.locked_ids()
        return [self._ssh_described(k, locked) for k in self.ssh_keys.items()]

    def ssh_public_key(self, id: str) -> dict[str, Any]:
        """A key's public half, its line and fingerprint, to give a server or a Git host."""
        k = self._ssh_key(id)
        return {
            "id": k.id,
            "name": k.name,
            "public_key": ssh.line(k.public, k.comment),
            "fingerprint": k.fingerprint,
        }

    def _kept(
        self, pair: ssh.Pair, name: str, comment: str, hosts: Any, rotate_after: Any
    ) -> ssh.SshKey:
        try:
            return self.ssh_keys.add(pair, name, comment, hosts, rotate_after)
        except Locked as e:
            raise Invalid(LOCKED) from e
        except ssh.InvalidKey as e:
            raise Invalid(str(e)) from e

    def create_ssh_key(
        self,
        name: str = "",
        type: str = "ed25519",
        comment: str = "",
        hosts: Any = (),
        rotate_after: Any = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """A new key pair, Ed25519 or RSA 4096, kept with its private half sealed. An empty name
        names it for its type."""
        type = (type or "ed25519").strip().lower()
        if type not in ssh.MADE:
            raise Invalid("A key made here is ed25519 or rsa, not {type}", type=type)
        if not self.ssh_keys.can_seal():
            raise Invalid(LOCKED)
        pair = ssh.make(type)
        name = name.strip() or ("Ed25519 key" if type == "ed25519" else "RSA key")
        made = self._kept(pair, name, comment, hosts, rotate_after)
        self._ssh_agent_due()
        self._done(f"Made the SSH key “{made.name}” ({made.fingerprint})", cause, ssh_key=made.id)
        self._changed("ssh_keys", id=made.id)
        return self._ssh_described(made)

    def import_ssh_key(
        self,
        text: str = "",
        path: str = "",
        passphrase: str = "",
        name: str = "",
        comment: str = "",
        hosts: Any = (),
        rotate_after: Any = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Keep a private key from its text (OpenSSH's or PEM) or its file, opened with
        `passphrase` when it has one, which isn't kept. Its public half and fingerprint are
        worked out from it; a key kept already is refused. An empty name names it for its file,
        or its comment."""
        if text.strip() and path.strip():
            raise Invalid("Give the key's text or its file, not both")
        source = ""
        if path.strip():
            file = self.path(path)
            self._keep_out(cause, file)
            if not file.is_file():
                raise Invalid("There's no file at {path}", path=str(file))
            if file.stat().st_size > ssh.MOST:
                raise Invalid("{path} is too long to be a private key", path=str(file))
            try:
                text = file.read_text(encoding="utf-8", errors="replace")
            except OSError as e:
                raise Invalid("{path} couldn't be read: {why}", path=str(file), why=str(e)) from e
            source = file.name
        try:
            pair = ssh.read(text, passphrase)
        except ssh.WrongPassphrase as e:
            raise WrongPassphrase(str(e)) from e
        except ssh.InvalidKey as e:
            raise Invalid(str(e)) from e
        name = name.strip() or comment.strip() or source or f"Imported {pair.type} key"
        made = self._kept(pair, name, comment, hosts, rotate_after)
        self._ssh_agent_due()
        self._done(
            f"Imported the SSH key “{made.name}” ({made.fingerprint})", cause, ssh_key=made.id
        )
        self._changed("ssh_keys", id=made.id)
        return self._ssh_described(made)

    def edit_ssh_key(
        self, id: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Set a key's name, comment, hosts or Rotate After (`ssh.FIELDS`). Its halves, type,
        fingerprint and date stay; it can be changed while the secrets are locked."""
        self._ssh_key(id)
        try:
            now = self.ssh_keys.change(id.strip(), changes)
        except ssh.InvalidKey as e:
            raise Invalid(str(e)) from e
        self._done(f"Changed the SSH key “{now.name}”", cause, ssh_key=now.id)
        self._changed("ssh_keys", id=now.id)
        return self._ssh_described(now)

    def delete_ssh_key(self, id: str, cause: Cause | None = None) -> dict[str, Any]:
        """Delete a key, both halves. Where its public half was given stays as it is: a server
        that has it should have it removed too."""
        gone = self._ssh_key(id)
        described = self._ssh_described(gone)
        self.ssh_keys.remove(gone.id)
        self._own_signers.forget(gone.id)  # its packages unknown again, should it come back
        self._ssh_agent_due()
        self._done(
            f"Deleted the SSH key “{gone.name}” ({gone.fingerprint})", cause, ssh_key=gone.id
        )
        self._changed("ssh_keys", id=gone.id)
        return described

    def ssh_keys_keyed(self, key: bytes | None) -> None:
        """The data key given at setup or unlocking: private halves kept before there was an
        account are sealed, and keys whose private half it doesn't open are removed, named in the
        log to make or import again. The agent is brought in step after, from the halves as
        they're left: none lent when the key is taken away (`jig reset-password`). Called after
        the environment, which seals them, has the key (`app.py`'s one `keyed` listener)."""
        gone = self.ssh_keys.use_key(key) if key is not None else []
        for k in gone:
            self._own_signers.forget(k.id)
            self.log.warning(
                f"The SSH key “{k.name}” ({k.fingerprint}) couldn't be opened with this account's "
                "key, and was removed: make or import it again",
                source="jig",
            )
        self._ssh_agent_due()
        if gone:
            self._changed("ssh_keys")

    def reseal_ssh_keys(self, old: bytes, new: bytes) -> None:
        """A new data key, for a new recovery key: the private halves sealed again with it."""
        self.ssh_keys.reseal(old, new)
