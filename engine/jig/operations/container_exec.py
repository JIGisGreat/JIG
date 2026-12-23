"""Processes run in a container through Docker's exec API
(docs/editors/containers/logs-and-console.md#the-console): a console, a Terminal session of its own
kind, and Run in Container, a command run to its end for a workflow or an agent, as Run Command runs
one on the engine's computer. What a run leaves running when it's stopped is ended
(`containers/ending.py`)."""

from __future__ import annotations

import asyncio
import secrets
from collections.abc import Callable
from typing import Any

from .. import containers, process
from ..containers import console, ending, execs
from ..messages import Message
from .base import Cause, Invalid, Unavailable
from .containers import ContainerOps

# A run that took longer than its timeout, by how what it ran was ended (`ending.py`).
TOOK_LONGER = "the command took longer than {timeout:g} s"
TIMED_OUT = {
    ending.GONE: TOOK_LONGER + ", and ended as JIG stopped it",
    ending.ENDED: TOOK_LONGER + ", so JIG ended it",
    ending.KILLED: TOOK_LONGER + ", so JIG ended it, killing it when it didn't end when asked",
    ending.LEFT: TOOK_LONGER
    + ": JIG stopped waiting, but couldn't end it, so it may still be running in {container}",
    ending.NO_SHELL: TOOK_LONGER + ": JIG stopped waiting, but {container} has no shell to end "
    "it with, so it may still be running there",
}


class ContainerExecOps(ContainerOps):
    def _console_rule(self) -> None:
        """A console is a shell, as root in most containers: it needs the Terminal's rule as well
        as the containers' (docs/editors/terminal.md#security), which `_docker` asks."""
        if not self.terminals.allowed:
            raise Unavailable(self.terminals.why or Message("the Terminal is off"))

    async def open_container_console(
        self,
        container: str,
        command: str = "",
        user: str = "",
        folder: str = "",
        cols: int = 80,
        rows: int = 24,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """A console in a running container (by name, id or the start of one): `command` run
        on a TTY there, or a shell (bash where the image has it, else sh), as `user` and in
        `folder` when given. It's a Terminal session, listed with the others and reached over
        `/api/terminals/<id>`. Call it on the engine's event loop."""
        self._console_rule()
        try:
            argv = process.command_line(command, [], False) if command.strip() else execs.SHELL
            user, folder = execs.user_of(user), execs.folder_of(folder)
        except (process.CommandError, containers.Refused) as e:
            raise Invalid(str(e)) from e
        session = console.Console(
            secrets.token_urlsafe(9), command.strip(), lambda: self._changed("terminals")
        )
        await session.start(
            self._docker,
            container,
            argv,
            self.terminals.unique,
            self._container_shells,
            user,
            folder,
            cols,
            rows,
        )
        self.terminals.add(session)
        program, there = session.describe()["shell"], session.container["name"]
        self._done(f"Opened {session.name} ({program}) in container {there}", cause)
        self._changed("terminals")
        return session.describe()

    async def run_in_container(
        self,
        container: str,
        command: str,
        arguments: list[Any] | None = None,
        shell: bool = False,
        folder: str = "",
        user: str = "",
        variables: dict[str, Any] | None = None,
        timeout: float = 0,
        on_output: Callable[[str, str], None] | None = None,
        on_ended: Callable[[str], None] | None = None,
        cause: Cause | None = None,
    ) -> process.CommandResult:
        """Run a program in a running container to its end, as Run Command runs one here: its
        standard output and standard error (each kept to 10 MB) and its exit code. Without
        `shell`, `command` is a program and its arguments, split as a shell would, and
        `arguments` added as they are; with it, a line for the container's `sh`, refused for a
        container without one. In `folder` (absolute in the container; empty for the image's
        own), as `user`, with `variables` added. Past `timeout` (seconds, 0 for none) or
        cancelled, what it runs is ended, its children too, and `on_ended` told how
        (`ending.py`); past `timeout` it raises TimeoutError saying so."""
        try:
            argv = process.command_line(command, list(arguments or []), shell)
            user, folder = execs.user_of(user), execs.folder_of(folder)
            env = execs.environment_of(variables)
        except (process.CommandError, containers.Refused) as e:
            raise Invalid(str(e)) from e
        output = execs.Output(on_output)
        async with self._docker() as (api, _):
            found = await containers.logs.about(api, container)
            name = found["name"]
            if not found["running"]:
                raise containers.Refused(Message(execs.NOT_RUNNING, container=name))
            has_shell = await self._container_shells.of(api, found["id"])
            if shell and not has_shell:
                raise Invalid(Message(execs.NO_SHELL_LINE, container=name, sh=execs.SH))
            made = await execs.create(
                api,
                found,
                argv,
                tty=False,
                user=user,
                folder=folder,
                env=env,
                mark=execs.new_mark(),
            )
            try:
                async with asyncio.timeout(timeout or None):
                    code = await execs.run(api, made, output)
            except TimeoutError:
                how = await ending.end(api, made, has_shell)
                if on_ended:
                    on_ended(how)
                raise TimeoutError(TIMED_OUT[how].format(timeout=timeout, container=name)) from None
            except asyncio.CancelledError:
                how = await ending.end(api, made, has_shell)
                if on_ended:
                    on_ended(how)
                raise
        refused = execs.not_started(output.text("stdout") + output.text("stderr"), name)
        if refused is not None and code in (None, 126, 127):
            raise Invalid(refused)
        if code is None:
            raise Invalid("{container} stopped before the command ended", container=name)
        program = argv[2].split()[0] if shell else argv[0]
        self._done(f"Ran “{program}” in container {name}, which exited with {code}", cause)
        return process.CommandResult(
            output.text("stdout"), output.text("stderr"), code, list(output.cut)
        )
