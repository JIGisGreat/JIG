"""JIG's own `ssh-agent` (docs/architecture/ssh-keys/agent.md#the-agent): started as a helper once
there are keys to lend, its socket in a private folder (0700) of its own, each key's private half
added from standard input (`ssh-add -`), never a file, and taken out by its public half when the
key goes. Stopped with the engine, the folder removed.

Native Windows has no agent of JIG's own: OpenSSH's `ssh-agent` there is a system service on one
named pipe, `\\\\.\\pipe\\openssh-ssh-agent`, with no way to start one of a process's own on a pipe
of its own, so keys aren't lent there yet and the status says so."""

from __future__ import annotations

import asyncio
import contextlib
import errno
import logging
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

from .. import process
from ..messages import Message
from ..process import helpers

log = logging.getLogger(__name__)

# The system, read here so tests can stand in for another.
PLATFORM = sys.platform
SOCKET = "agent.sock"
# What ssh-agent says, kept to name why it didn't start.
SAID = "agent.log"
# A Unix socket's path is at most 104 bytes on macOS (108 on Linux), its ending included.
SOCKET_MOST = 100
# How long ssh-agent gets to make its socket.
START_WAIT = 5.0
# The variables the agent and ssh-add are given: no display, so nothing asks.
KEPT = ("PATH", "HOME", "LANG", "LC_ALL", "SYSTEMROOT", "TMPDIR")


class Agent:
    def __init__(self) -> None:
        self.folder: Path | None = None
        self.process: asyncio.subprocess.Process | None = None
        # The keys added, by id, in the order they were added (which ssh-agent offers them in):
        # their public halves' files are in the folder, and each one's line is kept here too.
        self.lent: dict[str, str] = {}
        # Why keys can't be lent here (Windows, OpenSSH missing, the agent failing), or None.
        self.why: Message | None = None

    @property
    def socket(self) -> Path | None:
        return self.folder / SOCKET if self.folder else None

    def running(self) -> bool:
        p, sock = self.process, self.socket
        return p is not None and p.returncode is None and sock is not None and sock.exists()

    def public_file(self, id: str) -> Path | None:
        return self.folder / f"{id}.pub" if self.folder else None

    def environ(self) -> dict[str, str]:
        """`SSH_AUTH_SOCK` for the programs JIG starts, while the agent runs."""
        return {"SSH_AUTH_SOCK": str(self.socket)} if self.running() else {}

    async def sync(self, wanted: Mapping[str, tuple[str, str]], env: Mapping[str, str]) -> None:
        """Lend exactly `wanted`, by key id each its public line and private half, in its order
        (ssh-agent offers keys in the order they were added): the agent started for the first,
        keys added and taken out, and stopped when none is left. Anything that goes wrong is
        `AgentFailed`; what's lent is left as it was when it went wrong."""
        if PLATFORM == "win32":
            self.why = Message(
                "SSH keys aren't lent to programs on Windows yet: OpenSSH's ssh-agent there is a "
                "system service, not one JIG can start"
            )
            return
        if not wanted:
            self.why = None
            await self.stop()
            return
        try:
            agent = process.program(env, "ssh-agent", "OpenSSH's client", "openssh.com")
            adder = process.program(env, "ssh-add", "OpenSSH's client", "openssh.com")
        except process.CommandError as e:
            taken = Message.taken(str(e), e.said())
            self.why = taken if isinstance(taken, Message) else Message(taken)
            await self.stop()
            return
        try:
            await self._in_step(agent, adder, wanted, env)
        except AgentFailed:
            raise
        except (OSError, TimeoutError, process.CommandError) as e:
            raise AgentFailed.of(e) from e
        self.why = None

    async def _in_step(
        self, agent: str, adder: str, wanted: Mapping[str, tuple[str, str]], env: Mapping[str, str]
    ) -> None:
        if not self.running():
            await self.stop()
            await self._start(agent, env)
        for id in [id for id in self.lent if id not in wanted]:
            await self._remove(adder, id, env)
        # Those still lent, in the order they were added, should be the start of `wanted`'s
        # order, the rest added after them. When they aren't (a key rotated, so its replacement
        # comes first now), every key is taken out and added again in `wanted`'s order, so the
        # active keys are offered first.
        if list(self.lent) != list(wanted)[: len(self.lent)]:
            await self._ssh_add(adder, ["-D"], env)
            self.lent = {}
        for id in wanted:
            if id not in self.lent:
                await self._add(adder, id, *wanted[id], env)

    def _env(self, env: Mapping[str, str]) -> dict[str, str]:
        own = {k: env[k] for k in KEPT if env.get(k)}
        own.setdefault("PATH", os.defpath)
        return {**own, "SSH_AUTH_SOCK": str(self.socket)}

    async def _start(self, agent: str, env: Mapping[str, str]) -> None:
        self.folder = private_folder()
        sock, said = self.folder / SOCKET, self.folder / SAID
        with said.open("wb") as errors:
            self.process = await helpers.start(
                agent,
                "-D",
                "-a",
                str(sock),
                env=self._env(env),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=errors,
            )
        waited = 0.0
        while not sock.exists():
            if self.process.returncode is not None or waited >= START_WAIT:
                lines = said.read_text(errors="replace").strip().splitlines()
                await self.stop()
                raise AgentFailed(
                    "ssh-agent didn't start, so SSH keys can't be lent{why}",
                    why=f": {lines[-1]}" if lines else "",
                )
            await asyncio.sleep(0.02)
            waited += 0.02

    async def _ssh_add(self, adder: str, args: list[str], env: Mapping[str, str], stdin=""):
        assert self.folder is not None
        result = await process.run_command(
            [adder, "-q", *args], cwd=self.folder, env=self._env(env), stdin=stdin, timeout=30
        )
        if result.exit_code != 0:
            said = (result.stderr or result.stdout).strip().splitlines()
            raise AgentFailed(
                "ssh-add couldn't {what} a key: {why}",
                what="take out" if args[0] in ("-d", "-D") else "add",
                why=said[-1] if said else f"it exited with {result.exit_code}",
            )

    async def _add(self, adder: str, id: str, public: str, private: str, env: Mapping[str, str]):
        file = self.public_file(id)
        assert file is not None
        file.write_text(public.strip() + "\n")
        await self._ssh_add(adder, ["-"], env, private.rstrip("\n") + "\n")
        self.lent[id] = public.strip()

    async def _remove(self, adder: str, id: str, env: Mapping[str, str]) -> None:
        """Taken out by its public half: its line, kept since it was added, on standard input,
        so it goes even when its file has been removed."""
        await self._ssh_add(adder, ["-d", "-"], env, self.lent[id] + "\n")
        file = self.public_file(id)
        if file is not None:
            file.unlink(missing_ok=True)
        self.lent.pop(id, None)

    async def stop(self) -> None:
        """Stop the agent, which forgets every key, and remove its folder."""
        p, self.process = self.process, None
        if p is not None:
            with contextlib.suppress(ProcessLookupError, RuntimeError):
                await helpers.end(p)
        if self.folder is not None:
            shutil.rmtree(self.folder, ignore_errors=True)
        self.folder = None
        self.lent = {}


class AgentFailed(Exception):
    def __init__(self, text: str, **values: object):
        self.message = Message(text, **values)
        super().__init__(str(self.message))

    @classmethod
    def of(cls, e: BaseException) -> AgentFailed:
        """Anything else that stopped keys being lent (ssh-add timing out, the folder unwritable),
        in words."""
        return cls(
            "JIG's ssh-agent couldn't be brought in step, so SSH keys aren't lent: {why}",
            why=str(e) or type(e).__name__,
        )


def private_folder() -> Path:
    """A new folder only the engine's user can open (mkdtemp makes it 0700), with a path short
    enough for a socket: in the user's runtime folder where there is one, else the system's
    temporary folder."""
    for place in places():
        if len(place) + len(f"/jig-ssh-xxxxxxxx/{SOCKET}") > SOCKET_MOST:
            continue
        with contextlib.suppress(OSError):
            return Path(tempfile.mkdtemp(prefix="jig-ssh-", dir=place))
    raise AgentFailed("There's no folder for ssh-agent's socket with a path short enough")


def places() -> list[str]:
    return [p for p in (os.environ.get("XDG_RUNTIME_DIR"), tempfile.gettempdir(), "/tmp") if p]


# A folder younger than this may be another engine's agent still starting.
SWEEP_AGE = 60.0


def sweep() -> list[Path]:
    """At start-up, the folders an engine killed outright left (its agent died with it): this
    user's `jig-ssh-*` folders over a minute old whose socket nothing answers. Another engine's
    live agent answers, so its folder stays. Returns those removed."""
    import socket as sockets
    import time

    removed: list[Path] = []
    now = time.time()
    for place in dict.fromkeys(places()):
        with contextlib.suppress(OSError):
            for folder in Path(place).glob("jig-ssh-*"):
                with contextlib.suppress(OSError):
                    st = folder.lstat()
                    if not folder.is_dir() or folder.is_symlink() or st.st_uid != os.getuid():
                        continue
                    if now - st.st_mtime < SWEEP_AGE or _answers(folder / SOCKET, sockets):
                        continue
                    shutil.rmtree(folder)
                    removed.append(folder)
    return removed


# What connecting says of a socket nothing listens on, or that isn't there: anything else (a
# timeout, no permission) may be a live agent, and its folder stays.
DEAD = (errno.ECONNREFUSED, errno.ENOENT, errno.ENOTSOCK)


def _answers(path: Path, sockets) -> bool:
    if not path.exists():
        return False
    with sockets.socket(sockets.AF_UNIX, sockets.SOCK_STREAM) as s:
        s.settimeout(1.0)
        try:
            s.connect(str(path))
        except OSError as e:
            return e.errno not in DEAD
    return True
