"""Shells on pseudo-terminals for the Terminal, and when it may open them
(docs/editors/terminal.md#security)."""

from __future__ import annotations

import asyncio
import contextlib
import ipaddress
import os
import secrets
import shutil
import signal
import struct
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from ..messages import Message
from .commands import STOP_GRACE, UNIX, CommandError
from .sessions import MAX_PENDING_INPUT, Session, size

ENABLE = "JIG_TERMINAL"


def loopback(host: str) -> bool:
    """Whether a host name or address is this machine only."""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return False


def terminal_allowed(environ: Mapping[str, str]) -> tuple[bool, Message | None]:
    """Whether the Terminal may open shells, and if not, why (docs/editors/terminal.md#security):
    only on Linux and macOS, and only while the engine listens on this machine alone, unless
    `JIG_TERMINAL` turns it on."""
    if not UNIX:
        return False, Message("The Terminal needs Linux or macOS.")
    host = environ.get("JIG_HOST", "127.0.0.1")
    if loopback(host):
        return True, None
    if environ.get(ENABLE, "").strip().lower() in ("1", "true", "yes", "on"):
        return True, None
    return False, Message(
        "JIG listens on {host}, where anyone who can reach it would get a shell, so the "
        "Terminal is off. Set {setting}=1 when starting the engine to turn it on.",
        host=host,
        setting=ENABLE,
    )


def _shell(environ: Mapping[str, str]) -> str:
    """$SHELL, the user's login shell, or bash before sh when neither names one (a container run
    as a uid with no account)."""
    if shell := environ.get("SHELL"):
        return shell
    try:
        import pwd

        if shell := pwd.getpwuid(os.getuid()).pw_shell:
            return shell
    except (ImportError, KeyError):
        pass
    return shutil.which("bash", path=environ.get("PATH")) or "/bin/sh"


# A prompt, `user@jig:folder`, the name green and the folder blue, for shells that start without
# one of their own (sh's is "$ "). Each shell's startup files can still set their own, which win.
# The escapes are in the shells' own markings where they count a prompt's width (bash, zsh).
_PROMPTS = {
    "bash": r"\[\e[1;32m\]\u@jig\[\e[0m\]:\[\e[1;34m\]\w\[\e[0m\] \$ ",
    "zsh": "%B%F{green}%n@jig%f%b:%B%F{blue}%~%f%b %# ",
    "sh": "\x1b[1;32m${USER:-user}@jig\x1b[0m:\x1b[1;34m$PWD\x1b[0m $ ",
    "dash": "\x1b[1;32m${USER:-user}@jig\x1b[0m:\x1b[1;34m$PWD\x1b[0m $ ",
}


def _prompt(shell: str, environ: Mapping[str, str]) -> dict[str, str]:
    """PS1 for the shell, unless the environment already sets one."""
    found = _PROMPTS.get(Path(shell).name)
    return {"PS1": found} if found and "PS1" not in environ else {}


# Started through Python so the shell gets the pseudo-terminal as its controlling terminal (for
# job control and Ctrl+C), which subprocess can't ask for itself.
_SPAWN = (
    "import fcntl,os,sys,termios;"
    "fcntl.ioctl(0,termios.TIOCSCTTY,0);"
    "os.execvp(sys.argv[1],sys.argv[1:])"
)


class Terminal(Session):
    """One shell on a pseudo-terminal."""

    def __init__(
        self,
        id: str,
        name: str,
        folder: Path,
        environ: Mapping[str, str],
        cols: int,
        rows: int,
        on_change: Callable[[], None],
    ):
        import pty

        super().__init__(id, name, on_change)
        self.folder = folder
        self._loop = asyncio.get_running_loop()
        self._pending = bytearray()
        self._cwd = str(folder)
        self._cwd_check: asyncio.TimerHandle | None = None
        self.shell = _shell(environ)
        env = {
            **environ,
            **_prompt(self.shell, environ),
            "TERM": "xterm-256color",
            "COLORTERM": "truecolor",
        }
        master, slave = pty.openpty()
        try:
            self._size(slave, cols, rows)
            self.proc = subprocess.Popen(
                [sys.executable, "-I", "-c", _SPAWN, self.shell],
                stdin=slave,
                stdout=slave,
                stderr=slave,
                cwd=folder,
                env=env,
                start_new_session=True,
            )
        except BaseException:
            os.close(master)
            raise
        finally:
            os.close(slave)
        self.fd: int | None = master
        os.set_blocking(master, False)
        self._loop.add_reader(master, self._read)

    @staticmethod
    def _size(fd: int, cols: int, rows: int) -> None:
        import fcntl
        import termios

        cols, rows = size(cols, rows)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

    def describe(self) -> dict[str, Any]:
        return {
            **super().describe(),
            "folder": str(self.folder),
            "cwd": self._cwd,
            "shell": Path(self.shell).name,
            "pid": self.proc.pid,
        }

    def _read(self) -> None:
        assert self.fd is not None
        try:
            data = os.read(self.fd, 65536)
        except BlockingIOError:
            return
        except OSError:  # EIO: the shell and everything on the terminal have gone
            data = b""
        if not data:
            self._ended()
            return
        self._output(data)
        if self._cwd_check is None:
            self._cwd_check = self._loop.call_later(0.3, self._check_cwd)

    def _check_cwd(self) -> None:
        """Follow the shell's working folder (after `cd`), for the area's header."""
        self._cwd_check = None
        try:
            cwd = os.readlink(f"/proc/{self.proc.pid}/cwd")
        except OSError:
            return
        if cwd != self._cwd:
            self._cwd = cwd
            self._send({"type": "cwd", "cwd": cwd})

    def _ended(self) -> None:
        self._close_fd()
        self._loop.create_task(self._reap())

    async def _reap(self) -> None:
        code = await asyncio.to_thread(self.proc.wait)
        self._finish(code if code >= 0 else 128 - code)

    def _close_fd(self) -> None:
        if self.fd is None:
            return
        self._loop.remove_reader(self.fd)
        if self._pending:
            self._loop.remove_writer(self.fd)
            self._pending.clear()
        if self._cwd_check:
            self._cwd_check.cancel()
            self._cwd_check = None
        os.close(self.fd)
        self.fd = None

    def write(self, data: bytes) -> None:
        if self.fd is None or not data:
            return
        if self._pending:
            if len(self._pending) + len(data) <= MAX_PENDING_INPUT:
                self._pending += data
            return
        try:
            n = os.write(self.fd, data)
        except BlockingIOError:
            n = 0
        except OSError:
            return
        if n < len(data):
            self._pending += data[n:]
            self._loop.add_writer(self.fd, self._flush)

    def _flush(self) -> None:
        assert self.fd is not None
        try:
            n = os.write(self.fd, self._pending)
        except BlockingIOError:
            return
        except OSError:
            n = len(self._pending)
        del self._pending[:n]
        if not self._pending:
            self._loop.remove_writer(self.fd)

    def resize(self, cols: int, rows: int) -> None:
        if self.fd is not None:
            with contextlib.suppress(OSError, ValueError):
                self._size(self.fd, cols, rows)

    async def close(self) -> None:
        """End the shell (a hang-up, as closing a terminal window does) and what it started."""
        if self.running:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(self.proc.pid, signal.SIGHUP)
            try:
                await asyncio.wait_for(asyncio.to_thread(self.proc.wait), STOP_GRACE)
            except TimeoutError:
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(self.proc.pid, signal.SIGKILL)
                await asyncio.to_thread(self.proc.wait)
        self._close_fd()
        self._send({"type": "closed"})


class Terminals:
    """The engine's terminal sessions, of every kind. They outlive the areas showing them and end
    with the engine."""

    def __init__(self, environ: Mapping[str, str], on_change: Callable[[], None]):
        self.environ = environ
        self.sessions: dict[str, Session] = {}
        self.on_change = on_change
        self.allowed, self.why = terminal_allowed(environ)

    def list(self) -> list[dict[str, Any]]:
        return [t.describe() for t in self.sessions.values()]

    def get(self, term_id: str) -> Session | None:
        return self.sessions.get(term_id)

    def unique(self, name: str) -> str:
        """`name`, numbered when a session has it already (Terminal.001)."""
        from ..names import unique_name

        return unique_name(name, {t.name for t in self.sessions.values()})

    def add(self, session: Session) -> None:
        """A session of another kind (a container's console), opened by its own operation."""
        self.sessions[session.id] = session

    def open(
        self, folder: Path, cols: int = 80, rows: int = 24, extra: Mapping[str, str] | None = None
    ) -> Terminal:
        """A new session in `folder`, with the engine's environment and `extra` over it (JIG's
        ssh-agent, and its ssh while there are host nicknames)."""
        if not self.allowed:
            raise CommandError(self.why or Message("the Terminal is off"))
        if not folder.is_dir():
            raise CommandError("{folder} isn't a folder", folder=folder)
        name = self.unique("Terminal")
        term = Terminal(
            secrets.token_urlsafe(9),
            name,
            folder,
            {**self.environ, **(extra or {})},
            cols,
            rows,
            self.on_change,
        )
        self.sessions[term.id] = term
        return term

    async def close(self, term_id: str) -> Session | None:
        term = self.sessions.pop(term_id, None)
        if term:
            await term.close()
        return term

    async def close_all(self) -> None:
        await asyncio.gather(*(self.close(i) for i in list(self.sessions)))
