"""Commands for Run Command and the programs nodes run, with sudo through a one-time askpass
helper."""

from __future__ import annotations

import asyncio
import codecs
import contextlib
import os
import shlex
import shutil
import signal
import subprocess
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..messages import Said

UNIX = os.name == "posix"

# Each of standard output and standard error is kept up to this size; more is streamed but dropped.
MAX_OUTPUT = 10 * 1024 * 1024
# How long a stopped process gets to exit before it's killed.
STOP_GRACE = 3.0
# Windows' values, which Python's `subprocess` and `signal` have only there: a process started in a
# group of its own, which CTRL_BREAK_EVENT is sent to.
CREATE_NEW_PROCESS_GROUP = 0x200
CTRL_BREAK_EVENT = 1


class CommandError(Said, ValueError):
    """The command can't be started as given."""


def program(env: Mapping[str, str], name: str, product: str, site: str) -> str:
    """A program the nodes run (git, ffmpeg) on the PATH of `env`, the engine's environment as
    Preferences sets it, or an error saying to install `product` from `site`."""
    found = shutil.which(name, path=env.get("PATH") or None)
    if not found:
        which = "" if name == product.lower() else f" ({name} wasn't found)"
        raise CommandError(
            "{product} isn't installed on the engine's computer{which}: install it ({site}) and "
            "restart the engine",
            product=product,
            which=which,
            site=site,
        )
    return found


# ── Commands ───────────────────────────────────────────────────────────────────

# JIG's sudo password helper (`SUDO_ASKPASS`). It answers once: when sudo asks again the
# password was wrong, and it gives up instead of counting more failures against the account.
ASKPASS = """#!/bin/sh
[ -e "$0.used" ] && exit 1
: > "$0.used"
printf '%s\\n' "$JIG_SUDO_PASSWORD"
"""


def command_line(command: str, arguments: list[Any], shell: bool) -> list[str]:
    """The program and its arguments. Without `shell`, the command is split as a shell would
    (quotes work) and `arguments` are added as they are, so values from links need no quoting.
    With it, the command is one line for the system's shell, and `arguments` follow as `$1`…"""
    command = command.strip()
    if not command:
        raise CommandError("give a command")
    extra = [str(a) for a in arguments]
    if shell:
        if UNIX:
            return ["/bin/sh", "-c", command, "sh", *extra]
        return [os.environ.get("COMSPEC", "cmd.exe"), "/c", command, *extra]
    try:
        argv = shlex.split(command, posix=UNIX)
    except ValueError as e:
        raise CommandError("the command can't be read: {error}", error=e) from e
    return [*argv, *extra]


@dataclass
class CommandResult:
    stdout: str
    stderr: str
    exit_code: int
    # Each stream that was longer than MAX_OUTPUT, and so cut.
    cut: list[str] = field(default_factory=list)


async def _stop(proc: asyncio.subprocess.Process) -> None:
    """Stop a process and what it started (its process group), politely and then not: SIGTERM
    and SIGKILL to the group, or on Windows CTRL_BREAK_EVENT to the group and then `taskkill`
    of the process and every process it started."""
    if proc.returncode is not None:
        return

    def send(sig: int) -> None:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(proc.pid, sig)

    if UNIX:
        send(signal.SIGTERM)
    else:
        with contextlib.suppress(OSError):
            proc.send_signal(CTRL_BREAK_EVENT)
    try:
        await asyncio.wait_for(proc.wait(), STOP_GRACE)
    except TimeoutError:
        if UNIX:
            send(signal.SIGKILL)
        else:
            await _kill_tree(proc)
        await proc.wait()


def _group() -> dict[str, Any]:
    """A process group of its own: a new session on Linux and macOS, as `start_new_session`
    starts, or on Windows a new group."""
    return {} if UNIX else {"creationflags": CREATE_NEW_PROCESS_GROUP}


async def _kill_tree(proc: asyncio.subprocess.Process) -> None:
    """Windows: end a process and the processes it started, which outlive it there."""
    with contextlib.suppress(OSError):
        tree = await asyncio.create_subprocess_exec(
            "taskkill",
            "/F",
            "/T",
            "/PID",
            str(proc.pid),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        await tree.wait()
    with contextlib.suppress(ProcessLookupError):
        proc.kill()


async def run_command(
    argv: list[str],
    *,
    cwd: Path,
    env: Mapping[str, str],
    stdin: str = "",
    timeout: float = 0,
    sudo: bool = False,
    sudo_password: str | None = None,
    on_output: Callable[[str, str], None] | None = None,
    on_bytes: Callable[[bytes], None] | None = None,
) -> CommandResult:
    """Run a program to the end and return what it wrote. `on_output(text, "stdout" | "stderr")`
    gets the output as it arrives; with `on_bytes`, standard output is binary, given to it as it
    arrives and not kept. Cancelling stops the program; so does `timeout` (seconds, 0 for
    none), which raises TimeoutError. With `sudo`, `sudo_password` answers sudo's question; with
    no password sudo mustn't need one (`sudo -n`)."""
    if not cwd.is_dir():
        raise CommandError("the working folder {cwd} doesn't exist", cwd=cwd)
    env = dict(env)
    with contextlib.ExitStack() as stack:
        if sudo:
            if not UNIX:
                raise CommandError("sudo is only available on Linux and macOS")
            if sudo_password is None:
                argv = ["sudo", "-n", "--", *argv]
            else:
                folder = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="sudo-")))
                helper = folder / "askpass"
                helper.write_text(ASKPASS)
                helper.chmod(0o700)
                env["SUDO_ASKPASS"] = str(helper)
                env["JIG_SUDO_PASSWORD"] = sudo_password
                argv = ["sudo", "-A", "--", *argv]
        try:
            proc = await asyncio.create_subprocess_exec(
                *argv,
                cwd=cwd,
                env=env,
                stdin=subprocess.PIPE if stdin else subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=UNIX,
                **_group(),
            )
        except FileNotFoundError as e:
            raise CommandError("no program named {argv}", argv=repr(argv[0])) from e
        except PermissionError as e:
            raise CommandError(
                "{argv} can't be run: {strerror}", argv=repr(argv[0]), strerror=e.strerror
            ) from e

        kept = {"stdout": bytearray(), "stderr": bytearray()}
        cut: list[str] = []

        async def read(name: str, stream: asyncio.StreamReader) -> None:
            decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
            while chunk := await stream.read(65536):
                if on_bytes and name == "stdout":
                    on_bytes(chunk)
                    continue
                room = MAX_OUTPUT - len(kept[name])
                if room <= 0:
                    if name not in cut:
                        cut.append(name)
                    continue
                kept[name] += chunk[:room]
                if on_output and (text := decoder.decode(chunk[:room])):
                    on_output(text, name)

        async def write() -> None:
            assert proc.stdin is not None
            with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                proc.stdin.write(stdin.encode())
                await proc.stdin.drain()
            proc.stdin.close()

        assert proc.stdout is not None and proc.stderr is not None
        tasks = [read("stdout", proc.stdout), read("stderr", proc.stderr)]
        if stdin:
            tasks.append(write())
        try:
            async with asyncio.timeout(timeout or None):
                await asyncio.gather(*tasks)
                code = await proc.wait()
        except TimeoutError:
            await _stop(proc)
            raise TimeoutError(
                f"the command took longer than {timeout:g} s and was stopped"
            ) from None
        except asyncio.CancelledError:
            await _stop(proc)
            raise

    def text(name: str) -> str:
        return kept[name].decode("utf-8", errors="replace")

    # A program stopped by a signal exits with 128 + its number, as shells report it.
    return CommandResult(text("stdout"), text("stderr"), code if code >= 0 else 128 - code, cut)
