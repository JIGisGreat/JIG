"""Host nicknames (docs/architecture/ssh-keys/hosts.md#host-nicknames): a short name for a known
host, added, listed and removed, as Preferences › Connections › SSH Keys and the nickname nodes do,
and JIG's SSH config given to the programs it starts while there's one."""

from __future__ import annotations

import functools
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .. import ssh
from ..messages import Message
from ..ssh import nicknames
from .base import Cause, Invalid, NotFound, OperationsBase


def _described(n: ssh.Nickname, known: bool) -> dict[str, Any]:
    """As Preferences and List Host Nicknames show one: what to type after ssh, the host, port
    and user it stands for, `user@host` as people write it, when it was added, and whether its
    host is still a known host."""
    return {
        "nickname": n.nickname,
        "host": n.host,
        "port": n.port,
        "name": n.name,
        "user": n.user,
        "target": n.target,
        "added": n.added,
        "known": known,
    }


class HostNicknameOps(OperationsBase):
    @functools.cached_property
    def host_nicknames(self) -> ssh.HostNicknames:
        """The nicknames in the config folder's `ssh_config`, beside `known_hosts`."""
        return ssh.HostNicknames(self.paths.ssh_config, self.paths.known_hosts)

    def _nickname_known(self, n: ssh.Nickname) -> bool:
        return bool(self.known_hosts.at(n.host, n.port))

    def list_host_nicknames(self) -> list[dict[str, Any]]:
        known = {(k.host, k.port) for k in self.known_hosts.items()}
        return [_described(n, (n.host, n.port) in known) for n in self.host_nicknames.items()]

    def add_host_nickname(
        self,
        nickname: str,
        host: str,
        port: Any = ssh.PORT,
        user: str = "",
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """A nickname for a known host, so `ssh nickname` reaches `user@host` in the programs JIG
        starts. The same again changes nothing (`new` false); a nickname that's another
        host's, or a host JIG doesn't know, is refused."""
        try:
            name, number = ssh.target(host, port)
            n = nicknames.checked(nickname, name, number, user)
        except ssh.InvalidHost as e:
            raise Invalid(Message.taken(str(e), e.said())) from e
        if not self._nickname_known(n):
            raise Invalid(
                "JIG doesn't know the SSH host {host}: add it to the known hosts first, in "
                "Preferences › Connections › SSH Keys or with Add Known Host",
                host=n.name,
            )
        try:
            kept, added = self.host_nicknames.add(n)
        except ssh.InvalidHost as e:
            raise Invalid(Message.taken(str(e), e.said())) from e
        if added:
            self._done(f"Added the SSH host nickname {kept.nickname} for {kept.target}", cause)
            self._changed("host_nicknames")
        return {**_described(kept, True), "new": added}

    def remove_host_nickname(self, nickname: str, cause: Cause | None = None) -> dict[str, Any]:
        try:
            name = nicknames.nickname_given(nickname)
            gone = self.host_nicknames.remove(name)
        except ssh.InvalidHost as e:
            raise Invalid(Message.taken(str(e), e.said())) from e
        except LookupError as e:
            raise NotFound("There's no SSH host nickname {nickname}", nickname=nickname) from e
        self._done(f"Removed the SSH host nickname {gone.nickname} for {gone.target}", cause)
        self._changed("host_nicknames")
        return _described(gone, self._nickname_known(gone))

    def ssh_config_file(self) -> Path | None:
        """JIG's SSH config while there's a nickname, for ssh's `-F`; None otherwise."""
        return self.host_nicknames.config()

    def ssh_config_env(self, env: Mapping[str, str]) -> dict[str, str]:
        """`PATH` with JIG's `ssh`, `scp` and `sftp` first, which give the real ones its config,
        while there's a nickname; nothing otherwise, so a program's `PATH` stays as it was."""
        config = self.ssh_config_file()
        if config is None:
            return {}
        return nicknames.wrappers(self.paths.cache / "ssh-bin", config, env)

    def nicknamed(self, host: str, port: int) -> tuple[str, int]:
        """The host and port a nickname stands for, when `host` is one (and the port isn't
        given otherwise); `host` and `port` otherwise."""
        n = self.host_nicknames.get(host)
        if n is None:
            return host, port
        return n.host, n.port if port == ssh.PORT else port
