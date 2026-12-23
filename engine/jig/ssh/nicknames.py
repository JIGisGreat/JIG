"""Host nicknames (docs/architecture/ssh-keys/hosts.md#host-nicknames): a short name for a known
host, so `ssh work` reaches `deploy@build.example.org`. JIG keeps them as `Host` blocks in an SSH
config of its own, `ssh_config` beside its `known_hosts`, which includes the user's own config after
them and the system's, so ssh read with `-F` behaves as it does without it. The user's
`~/.ssh/config` is never written. The programs JIG starts are given it through `ssh`, `scp` and
`sftp` of JIG's own first on their `PATH`, each running the real one with `-F` (`wrappers`)."""

from __future__ import annotations

import os
import shlex
import shutil
import threading
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path

from ..storage import write_atomic
from .authorized import user_name
from .hosts import PORT, InvalidHost, host_name, named, port_number

HEADER = (
    "# JIG's host nicknames, kept by JIG (docs/architecture/ssh-keys/hosts.md#host-nicknames): add "
    "and remove them through JIG.\n# Your own ~/.ssh/config is read after them, then the "
    "system's.\n"
)
# After the nicknames: every host again, then the user's own config and the system's, which
# `-F` would otherwise leave out. A missing one is skipped.
INCLUDES = "Match all\nInclude ~/.ssh/config\nInclude /etc/ssh/ssh_config\n"
ADDED = "# added:"
# The programs that take `-F`, and are given JIG's config through a script of the same name.
WRAPPED = ("ssh", "scp", "sftp")
SCRIPT = """#!/bin/sh
# {name} with JIG's SSH config: its host nicknames, then your own config
# (docs/architecture/ssh-keys/hosts.md#host-nicknames). Written by JIG, the same for every program.
config={config}
case $0 in */*) here=${{0%/*}} ;; *) here=. ;; esac
here=$(CDPATH= cd -- "$here" && pwd -P) || exit 1
rest=
old=$IFS
IFS=:
set -f
for dir in $PATH; do
    [ -n "$dir" ] || continue
    [ "$(CDPATH= cd -- "$dir" 2>/dev/null && pwd -P)" = "$here" ] && continue
    rest=${{rest:+$rest:}}$dir
done
set +f
IFS=$old
real=$(PATH=$rest command -v {name}) || real=
case $real in
    /*) ;;
    *) echo "{name}: no {name} found on PATH, OpenSSH's client isn't installed" >&2; exit 127 ;;
esac
# Without the file (the last nickname removed), the real one as it is.
[ -f "$config" ] && set -- -F "$config" "$@"
exec "$real" "$@"
"""


@dataclass(frozen=True)
class Nickname:
    nickname: str
    host: str
    port: int = PORT
    # Empty for ssh's own: the user's config, or the local user's name.
    user: str = ""
    added: str = ""

    @property
    def name(self) -> str:
        """The host as known_hosts names it."""
        return named(self.host, self.port)

    @property
    def target(self) -> str:
        """As people write it: `user@host`, `[host]:port` for another port."""
        return f"{self.user}@{self.name}" if self.user else self.name

    def block(self, known: str) -> str:
        lines = [f"Host {self.nickname}"]
        if self.added:
            lines.append(f"\t{ADDED}{self.added}")
        lines += [f"\tHostName {self.host}", f"\tPort {self.port}"]
        if self.user:
            lines.append(f"\tUser {self.user}")
        # Checked against JIG's known hosts, where its host was picked from, and the user's own.
        lines.append(f"\tUserKnownHostsFile {known} ~/.ssh/known_hosts")
        return "\n".join(lines) + "\n\n"


def nickname_given(value: object) -> str:
    """A nickname, lower case as ssh compares names: a host's name would do, without a pattern,
    a space or anything starting with `-`."""
    text = value.strip() if isinstance(value, str) else ""
    if not text:
        raise InvalidHost("Give the nickname to type after ssh, such as work")
    try:
        return host_name(text)
    except InvalidHost as e:
        raise InvalidHost(
            "{nickname} can't be a nickname: letters, digits, dots, _ and -, not starting with -",
            nickname=repr(text),
        ) from e


def checked(nickname: object, host: object, port: object = PORT, user: object = "") -> Nickname:
    """A nickname with its host, port and user checked, none of which ssh could read as an
    option."""
    who = user.strip() if isinstance(user, str) else ""
    return Nickname(
        nickname_given(nickname),
        host_name(host),
        port_number(port),
        user_name(who) if who else "",
    )


def _date(text: str) -> str:
    try:
        datetime.fromisoformat(text)
    except ValueError:
        return ""
    return text


def parse(text: str) -> list[Nickname]:
    """The nicknames in JIG's config, as JIG writes them; a block it can't read (written by hand)
    is left out, and dropped at the next change."""
    out: list[Nickname] = []
    block: dict[str, str] | None = None

    def done() -> None:
        if block is None:
            return
        try:
            found = checked(
                block.get("host"), block.get("hostname"), _port(block), block.get("user")
            )
        except InvalidHost:
            return
        if all(n.nickname != found.nickname for n in out):
            out.append(replace(found, added=_date(block.get("added", ""))))

    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith(ADDED) and block is not None:
            block["added"] = line[len(ADDED) :].strip()
        if not line or line.startswith("#"):
            continue
        word, _, rest = line.partition(" ")
        word = word.lower()
        if word in ("host", "match"):
            done()
            block = None
            if word == "match":
                break
            block = {"host": rest.strip()}
        elif block is not None and word in ("hostname", "port", "user"):
            block[word] = rest.strip()
    done()
    return out


def _port(block: dict[str, str]) -> int | str:
    text = block.get("port", "")
    return int(text) if text.isdigit() else text or PORT


class HostNicknames:
    def __init__(self, file: Path, known_hosts: Path):
        self.file = file
        self.known_hosts = known_hosts
        self._lock = threading.RLock()
        # The file read last, by its size and time, so asking on every program started is cheap.
        self._read: tuple[tuple[int, int], list[Nickname]] | None = None

    def items(self) -> list[Nickname]:
        try:
            st = self.file.stat()
        except FileNotFoundError:
            return []
        stamp = (st.st_mtime_ns, st.st_size)
        if self._read is not None and self._read[0] == stamp:
            return list(self._read[1])
        found = parse(self.file.read_text(encoding="utf-8"))
        self._read = (stamp, found)
        return list(found)

    def get(self, nickname: str) -> Nickname | None:
        return next((n for n in self.items() if n.nickname == nickname), None)

    def _save(self, items: list[Nickname]) -> None:
        if not items:
            self.file.unlink(missing_ok=True)
            return
        known = _quoted(self.known_hosts.as_posix())
        text = HEADER + "\n" + "".join(n.block(known) for n in items) + INCLUDES
        write_atomic(self.file, text, 0o600)

    def add(self, n: Nickname) -> tuple[Nickname, bool]:
        """Keep a nickname, dated now; the one kept and whether it's new. Refused when the
        nickname is another host's or user's already."""
        with self._lock:
            items = self.items()
            same = next((x for x in items if x.nickname == n.nickname), None)
            if same is not None:
                if (same.host, same.port, same.user) == (n.host, n.port, n.user):
                    return same, False
                raise InvalidHost(
                    "{nickname} is the nickname of {target} already: remove it first",
                    nickname=n.nickname,
                    target=same.target,
                )
            made = replace(n, added=datetime.now(UTC).isoformat(timespec="seconds"))
            self._save([*items, made])
            return made, True

    def remove(self, nickname: str) -> Nickname:
        """LookupError for none."""
        with self._lock:
            items = self.items()
            gone = next((n for n in items if n.nickname == nickname), None)
            if gone is None:
                raise LookupError(nickname)
            self._save([n for n in items if n is not gone])
            return gone

    def config(self) -> Path | None:
        """The config to give ssh, while there's a nickname."""
        return self.file if self.items() else None

    def reset(self) -> None:
        with self._lock:
            self.file.unlink(missing_ok=True)


def _quoted(path: str) -> str:
    """A path as ssh's config reads it: in double quotes when it has a space."""
    return f'"{path}"' if " " in path else path


_written: dict[Path, str] = {}


def wrappers(folder: Path, config: Path, env: Mapping[str, str]) -> dict[str, str]:
    """`PATH` with `folder` first, holding `ssh`, `scp` and `sftp` that find the real ones on the
    `PATH` they're run with and give them `-F config` while it exists. The scripts are the same
    for every program, so what's started with another `PATH` leaves them as they were; nothing
    on Windows, or when `env`'s `PATH` has no OpenSSH client."""
    if os.name == "nt":
        return {}
    rest = os.pathsep.join(
        p for p in env.get("PATH", os.defpath).split(os.pathsep) if p and Path(p) != folder
    )
    if not any(shutil.which(name, path=rest) for name in WRAPPED):
        return {}
    for name in WRAPPED:
        script = folder / name
        text = SCRIPT.format(name=name, config=shlex.quote(str(config)))
        if _written.get(script) != text or not script.exists():
            write_atomic(script, text, 0o755)
            _written[script] = text
    return {"PATH": os.pathsep.join([str(folder), rest])}
