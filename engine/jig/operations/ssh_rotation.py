"""Rotating SSH keys (docs/architecture/ssh-keys/keys.md#rotation): Rotate, a new key in place of an
old one, which is kept as replaced until it's removed; Install and Remove Public Key, a key's
public half added to a host's `authorized_keys` or taken out, signing in with JIG's keys through
its agent and Git's ssh options; and the keys due to be rotated, as the tray's notifications."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .. import process, ssh
from ..messages import Listed, Message
from ..sealed import Locked
from ..ssh import authorized, lending
from .base import Cause, Invalid, OperationsBase
from .errors import Unavailable
from .known_hosts import WHERE
from .ssh_agent import SCAN_WAIT
from .ssh_keys import LOCKED

# Seconds ssh waits to connect when the caller gives none.
INSTALL_TIMEOUT = 30.0
# What run_command gives ssh beyond its wait to connect, to sign in and run the script.
GRACE = 30.0
SIGNING_LOCKED = (
    "The secrets are locked until someone signs in, so the SSH key {name} can't be used yet"
)


class SshRotationOps(OperationsBase):
    def rotate_ssh_key(self, id: str, cause: Cause | None = None) -> dict[str, Any]:
        """Make a new key in place of key `id`: of the same type (an imported ECDSA key's is
        Ed25519), with its name, comment, hosts and Rotate After. The old one is kept, its state
        `replaced` and `replaced_by` the new one, and still lent, until it's deleted: install the
        new one where the old is trusted first. `key`, the new key, and `replaced`, the old."""
        old = self._ssh_key(id)
        if old.state != "active":
            raise Invalid(
                "The SSH key “{name}” has been replaced already: rotate its replacement",
                name=old.name,
            )
        if not self.ssh_keys.can_seal():
            raise Invalid(LOCKED)
        pair = ssh.make(ssh.ROTATED.get(old.type, "ed25519"))
        try:
            made, was = self.ssh_keys.rotate(old.id, pair)
        except Locked as e:
            raise Invalid(LOCKED) from e
        except ssh.InvalidKey as e:
            raise Invalid(str(e)) from e
        self._ssh_agent_due()
        self._done(
            f"Rotated the SSH key “{made.name}”: {made.fingerprint} in place of "
            f"{was.fingerprint}, kept as replaced",
            cause,
            ssh_key=made.id,
        )
        self._changed("ssh_keys", id=made.id)
        return {"key": self._ssh_described(made), "replaced": self._ssh_described(was)}

    # ── Installing on a host ─────────────────────────────────────────────────

    async def install_public_key(
        self,
        id: str,
        host: str,
        port: Any = ssh.PORT,
        user: str = "",
        sign_with: str = "",
        timeout: float = INSTALL_TIMEOUT,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Add key `id`'s public half to `~/.ssh/authorized_keys` of `user` on `host`, unless
        it's there already, signing in with key `sign_with` (any key JIG lends when it's empty).
        The host must be in the known hosts. `added` is false when it was there already."""
        k, name, said = await self._on_host(id, host, port, user, sign_with, timeout, True)
        added = said == "added"
        if added:
            self._done(
                f"Installed the public key of the SSH key “{k.name}” ({k.fingerprint}) for {name}",
                cause,
                ssh_key=k.id,
            )
        return {"key": k.id, "host": name, "added": added}

    async def remove_public_key(
        self,
        id: str,
        host: str,
        port: Any = ssh.PORT,
        user: str = "",
        sign_with: str = "",
        timeout: float = INSTALL_TIMEOUT,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Take key `id`'s public half out of `~/.ssh/authorized_keys` of `user` on `host`
        (each line with its type and data, whatever its comment), keeping the other lines and
        the file's permissions, signing in as Install Public Key does. `removed` is false when
        it wasn't there."""
        k, name, said = await self._on_host(id, host, port, user, sign_with, timeout, False)
        removed = said == "removed"
        if removed:
            self._done(
                f"Removed the public key of the SSH key “{k.name}” ({k.fingerprint}) from {name}",
                cause,
                ssh_key=k.id,
            )
        return {"key": k.id, "host": name, "removed": removed}

    async def _on_host(
        self,
        id: str,
        host: str,
        port: Any,
        user: str,
        sign_with: str,
        timeout: float,
        install: bool,
    ) -> tuple[ssh.SshKey, str, str]:
        """The script run on the host: the key, `user@host` as the log names it, and what the
        script said it did."""
        k = self._ssh_key(id)
        host, port = self._host(host, port)
        try:
            user = authorized.user_name(user)
        except ssh.InvalidHost as e:
            raise Invalid(Message.taken(str(e), e.said())) from e
        name = f"{user}@{ssh.named(host, port)}"
        identities = await self._ssh_signing(sign_with.strip())
        env = self._program_env()
        try:
            program = process.program(env, "ssh", "OpenSSH's client", "openssh.com")
        except process.CommandError as e:
            raise Unavailable(Message.taken(str(e), e.said())) from e
        known = lending.known_files(self.paths.known_hosts, env)
        script = authorized.INSTALL if install else authorized.REMOVE
        wait = max(0.0, float(timeout or 0))
        argv = authorized.argv(
            program,
            lending.options(known, identities, self.ssh_config_file()),
            host,
            port,
            user,
            script,
            wait,
        )
        try:
            result = await process.run_command(
                argv,
                cwd=WHERE,
                env=env,
                stdin=ssh.line(k.public, k.comment) + "\n",
                timeout=wait + GRACE if wait else 0,
            )
        except TimeoutError as e:
            raise Unavailable(
                "{host} didn't answer within {timeout} s", host=name, timeout=f"{wait + GRACE:g}"
            ) from e
        if result.exit_code == 255:
            raise await self._ssh_refused(result.stderr, name)
        done = authorized.outcome(result.exit_code, result.stdout, result.stderr)
        if done.said is None:
            raise Unavailable(
                "The authorized_keys of {host} couldn't be changed: {why}", host=name, why=done.why
            )
        return k, name, done.said

    async def _ssh_signing(self, sign_with: str) -> list[Any] | None:
        """The public halves ssh is to sign in with through the agent: `sign_with`'s alone, or
        None for any key it lends. Refused while a key is locked, or none can be lent."""
        signer = self._ssh_key(sign_with) if sign_with else None
        locked_ids = self.ssh_keys.locked_ids()
        locked = [k for k in self.ssh_keys.items() if k.id in locked_ids]
        if (signer is not None and signer in locked) or (signer is None and locked):
            names = [signer] if signer is not None else locked
            raise Invalid(SIGNING_LOCKED, name=Listed([f"“{k.name}”" for k in names]))
        await self.ssh_agent_settled()
        agent = self.ssh_agent
        if not agent.running():
            raise Unavailable(
                agent.why or Message("JIG's ssh-agent isn't running, so SSH keys can't be lent")
            )
        if signer is None:
            return None
        file = agent.public_file(signer.id)
        if file is None or signer.id not in agent.lent:
            raise Unavailable(
                "JIG's ssh-agent isn't lending the SSH key “{name}”, so it can't sign in with it",
                name=signer.name,
            )
        return [file]

    async def _ssh_refused(self, stderr: str, name: str) -> Unavailable:
        """Why ssh didn't connect, in words: an unknown host's fingerprints named, scanned for a
        moment, as Git's are (`_git_refused`)."""
        found = lending.refusal(stderr)
        if found is None:
            said = [x.strip() for x in stderr.splitlines() if x.strip()]
            return Unavailable(
                "ssh couldn't sign in to {host}: {why}",
                host=name,
                why=said[-1] if said else "it exited with 255",
            )
        host = ssh.named(found.host, found.port)
        if found.kind == "unknown":
            try:
                keys = await ssh.scan(found.host, found.port, self._program_env(), WHERE, SCAN_WAIT)
            except (ssh.ScanFailed, ssh.InvalidHost):
                return Unavailable(
                    "JIG doesn't know the SSH host {host}, so it didn't connect to it: check its "
                    "fingerprints with whoever runs it (Scan SSH Host shows them), then add it to "
                    "the known hosts in Preferences › Connections › SSH Keys, or with Add Known "
                    "Host",
                    host=host,
                )
            return Unavailable(
                "JIG doesn't know the SSH host {host}, which offers {fingerprints}, so it didn't "
                "connect to it: check them with whoever runs it, then add it to the known hosts in "
                "Preferences › Connections › SSH Keys, or with Add Known Host",
                host=host,
                fingerprints=Listed([f"{k.type} {k.fingerprint}" for k in keys]),
            )
        if found.kind == "changed":
            return Unavailable(
                "The SSH host key of {host} has changed, so JIG didn't connect to it: the host "
                "may have been set up again, or someone may be in the way. Check with whoever "
                "runs it before removing the key kept for it from the known hosts",
                host=host,
            )
        return Unavailable(
            "{host} didn't accept the SSH key signing in: sign in with a key it trusts already",
            host=name,
        )

    # ── Due to be rotated ────────────────────────────────────────────────────

    def _ssh_due(self, now: float) -> list[tuple[ssh.SshKey, datetime]]:
        """The active keys whose Rotate After has come, with when it came."""
        out = []
        for k in self.ssh_keys.items():
            due = k.due()
            if due is not None and due.timestamp() <= now:
                out.append((k, due))
        return out

    def _ssh_key_notices(self, now: float) -> list[dict[str, Any]]:
        """The tray's notification of each key due to be rotated, until it's dismissed: one a
        key and due date, so a key rotated, or given another Rotate After, is forgotten."""
        n = self.notices
        due = [(k, at, at.isoformat(timespec="seconds")) for k, at in self._ssh_due(now)]
        kept = {k.id: n.ssh[k.id] for k, _, when in due if n.ssh.get(k.id) == when}
        if kept != n.ssh:
            n.ssh = kept
            self._save_notices(n)
        return [
            {
                "id": f"ssh_key:{k.id}",
                "kind": "ssh_key",
                "key": k.id,
                "name": k.name,
                "due": when,
                "at": at.timestamp(),
            }
            for k, at, when in due
            if k.id not in kept
        ]
