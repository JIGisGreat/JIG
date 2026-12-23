"""The engine's machine: variables, the log, background pictures, commands and terminals."""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import (
    process,
    scripts,
    storage,
)
from ..environment import guarded, users_only
from .base import (
    Cause,
    Invalid,
    NotFound,
    OperationsBase,
    _os_message,
    by_run_or_agent,
    describe,
    user,
)


class SystemOps(OperationsBase):
    # ── Environment variables (docs/architecture/deployment/settings.md#settings) ──────
    # Values are never logged. `project` is the project Preferences edits, a key; a run's or an
    # agent's change is to its own project's, when it's in one (docs/library/projects.md#settings).

    def _variable(
        self,
        name: str,
        how: str,
        cause: Cause | None,
        project: str | None,
        value: str | None = None,
        secret: bool | None = None,
    ) -> dict:
        if users_only(name) and by_run_or_agent(cause):
            raise Invalid(
                "{name} is one of JIG's own variables: only the user changes it, in Preferences › "
                "Environment",
                name=name,
            )
        if guarded(name) and by_run_or_agent(cause):
            raise Invalid(
                "{name} changes what programs load or where they connect: only the user changes "
                "it, in Preferences › Environment",
                name=name,
            )
        p = self._settings_of(project, cause)
        if p is not None:
            return self._change_project_variable(p, name, how, value, secret, cause)
        fn: Callable[[], dict] = {
            "set": lambda: self.environment.set(name, value or "", secret),
            "remove": lambda: self.environment.remove(name),
            "reset": lambda: self.environment.reset(name),
        }[how]
        try:
            result = fn()
        except ValueError as e:
            raise Invalid(str(e)) from e
        said = {
            "set": f"Set the environment variable {name}",
            "remove": f"Removed the environment variable {name}",
            "reset": f"Reset the environment variable {name} to the system's value",
        }[how]
        self._done(said, cause)
        self._changed("environment", name=result["name"])
        return result

    def list_variables(self, project: str | None = None) -> list[dict[str, Any]]:
        """Preferences' variables, or with `project` as that project sees them."""
        p = self._settings_of(project)
        return self._project_variables(p) if p else self.environment.list()

    def get_variable(self, name: str) -> str | None:
        """A variable's value in the current project, or Preferences' outside one."""
        self.unlocked(name)
        return self.environ().get(name)

    def set_variable(
        self,
        name: str,
        value: str,
        cause: Cause | None = None,
        secret: bool | None = None,
        project: str | None = None,
    ) -> dict:
        """`secret` marks it secret, sealed and hidden, or not; None leaves it as it is."""
        return self._variable(name, "set", cause, project, value, secret)

    def remove_variable(
        self, name: str, cause: Cause | None = None, project: str | None = None
    ) -> dict:
        """Unset a variable; in a project, unset there whatever Preferences says."""
        return self._variable(name, "remove", cause, project)

    def reset_variable(
        self, name: str, cause: Cause | None = None, project: str | None = None
    ) -> dict:
        """Forget JIG's change, back to the system's value; in a project, back to Preferences'."""
        return self._variable(name, "reset", cause, project)

    # ── The log (docs/architecture/logging.md) ───────────────────────────────

    def write_log(self, level: str, message: str, cause: Cause | None = None) -> None:
        if level not in ("info", "warning", "error"):
            raise Invalid("unknown log level {level}", level=repr(level))
        fields: dict[str, Any] = {"by": describe(cause or user())}
        if cause and cause.get("kind") == "run":
            fields.update(
                workflow=cause.get("workflow"),
                run=cause.get("run"),
                node=cause.get("node"),
                label=cause.get("label"),
            )
        self.log.add(level, message, **fields)

    def activity(
        self,
        kind: str = "",
        level: str = "",
        workflow: str = "",
        failures: bool = False,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Recent activity records, newest first, from the log files (or, without them, the
        Info log), filtered."""
        records = (
            self.log.files.read(5_000)
            if self.log.files
            else [{"kind": "log", **e} for e in self.log.entries]
        )
        wf = workflow.strip().lower()
        out = []
        for r in reversed(records):
            if kind and r.get("kind") != kind:
                continue
            if level and r.get("level") != level:
                continue
            if failures and r.get("level") != "error" and r.get("status") != "failed":
                continue
            if wf:
                w = r.get("workflow") or {}
                if wf not in str(w.get("name", "")).lower() and wf != w.get("id"):
                    continue
            out.append(r)
            if len(out) >= limit:
                break
        return out

    # ── Background pictures (docs/editors/window/backgrounds.md) ─────────────

    def add_background_picture(self, path: str) -> dict[str, str]:
        """Copy a picture, a file or an image reference (a resource's), into the window's
        backgrounds, named by its content, for Preferences or an area to show behind an editor.
        Returns its name, which the layout keeps; pictures nothing names are cleared when the
        engine starts."""
        with self._fs():
            source = self.image_file(path)
            name = storage.copy_picture(self.paths.backgrounds, "background", source)
        return {"picture": name}

    def background_picture(self, name: str) -> Path:
        """Where one of the window's background pictures is, to show it."""
        path = storage.picture_in(self.paths.backgrounds, name)
        if path is None:
            raise NotFound("no picture {name}", name=repr(name))
        return path

    # ── Commands and terminals (docs/editors/terminal.md) ────────────────────

    async def run_command(
        self,
        command: str,
        arguments: list[Any] | None = None,
        shell: bool = False,
        folder: str = "",
        variables: dict[str, Any] | None = None,
        stdin: str = "",
        timeout: float = 0,
        sudo: bool = False,
        password_variable: str = "",
        on_output: Callable[[str, str], None] | None = None,
        cause: Cause | None = None,
    ) -> process.CommandResult:
        """Run a program to the end, as the Terminal would, in `folder` (default: the files
        folder) with the engine's environment plus `variables`. With `sudo`, the password is the
        value of the environment variable `password_variable`, which the command itself doesn't
        get; without one, sudo mustn't need a password."""
        argv = process.command_line(command, list(arguments or []), shell)
        await self.ssh_agent_settled()
        env = self._program_env()
        for name, value in (variables or {}).items():
            try:
                self.environment.check(name, str(value))
            except ValueError as e:
                raise Invalid("variable {name}: {error}", name=repr(name), error=e) from e
            env[name] = str(value)
        password = None
        if password_variable := password_variable.strip():
            if not sudo:
                raise Invalid("a password variable is only used with sudo")
            self.unlocked(password_variable)
            password = env.pop(password_variable, None)
            if not password:
                raise Invalid(
                    "the environment variable {password_variable} isn't set. Add it in "
                    "Preferences › Environment",
                    password_variable=password_variable,
                )
        cwd = self._folder(folder) or self.paths.files
        if cwd == self.paths.files:
            cwd.mkdir(parents=True, exist_ok=True)
        program = Path(argv[2].split()[0] if shell else argv[0]).name
        try:
            with self._writing(cause, cwd):
                result = await process.run_command(
                    argv,
                    cwd=cwd,
                    env=env,
                    stdin=stdin,
                    timeout=timeout,
                    sudo=sudo,
                    sudo_password=password,
                    on_output=on_output,
                )
        except process.CommandError as e:
            raise Invalid(str(e)) from e
        finally:
            # It may have changed files anywhere; browsers showing its folder refresh.
            self._changed("files", paths=[str(cwd)], by=describe(cause or user()))
        self._done(
            f"Ran “{program}”{' with sudo' if sudo else ''} in {cwd}, which exited with "
            f"{result.exit_code}",
            cause,
        )
        return result

    async def run_script(
        self,
        script: str = "",
        code: str = "",
        inputs: dict[str, Any] | None = None,
        outputs: list[str] | None = None,
        python: str = "",
        folder: str = "",
        timeout: float = 0,
        on_output: Callable[[str, str], None] | None = None,
        cause: Cause | None = None,
    ) -> tuple[dict[str, Any], str]:
        """Run a Python script, the file `script` or else `code`, in a Python process of its own
        (`python`, by default the engine's), in `folder` (default: the files folder), with each of
        `inputs` as a variable, and read back the variables of `outputs`
        (docs/nodes/python-script.md). Returns the outputs by name and what it printed."""
        cwd = self._folder(folder) or self.paths.files
        if cwd == self.paths.files:
            cwd.mkdir(parents=True, exist_ok=True)
        await self.ssh_agent_settled()
        env = scripts.environment(self._program_env())
        named = list(outputs or [])
        try:
            program = scripts.interpreter(python, self.paths.files, env)
            path = self.path(script) if script.strip() else None
            job, first = scripts.job(cwd, path, code, dict(inputs or {}), named)
        except scripts.ScriptError as e:
            raise Invalid(str(e)) from e
        what = f"the script “{path.name}”" if path else "the Python code"
        with tempfile.TemporaryDirectory(prefix="jig-script-") as tmp:
            job["result"] = str(Path(tmp) / "result.json")
            scripts.write_job(Path(tmp) / "job.json", job)
            try:
                with self._writing(cause, cwd):
                    result = await process.run_command(
                        scripts.command(program, Path(tmp) / "job.json", first),
                        cwd=cwd,
                        env=env,
                        timeout=timeout,
                        on_output=on_output,
                    )
                values = scripts.outcome(
                    Path(job["result"]),
                    result.exit_code,
                    result.stderr,
                    path.name if path else "the code",
                )
            except (process.CommandError, scripts.ScriptError) as e:
                raise Invalid(str(e)) from e
            except TimeoutError as e:
                raise TimeoutError(f"{what} took longer than {timeout:g} s and was stopped") from e
            finally:
                # It may have changed files anywhere; browsers showing its folder refresh.
                self._changed("files", paths=[str(cwd)], by=describe(cause or user()))
        self._done(f"Ran {what} with {program} in {cwd}", cause)
        out = scripts.variables(named, "outputs")
        return {out[v]: value for v, value in values.items()}, result.stdout

    def list_terminals(self) -> dict[str, Any]:
        return {
            "terminals": self.terminals.list(),
            "available": self.terminals.allowed,
            "why": str(why) if (why := self.terminals.why) else None,
            "why_said": why.said() if why else None,
            "files": str(self.paths.files),
        }

    def open_terminal(
        self, folder: str = "", cols: int = 80, rows: int = 24, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Start a shell on a pseudo-terminal in `folder` (default: the files folder). Call it on
        the engine's event loop."""
        path = self._folder(folder) or self.paths.files
        if path == self.paths.files:
            path.mkdir(parents=True, exist_ok=True)
        try:
            extra = self.ssh_agent_env()
            extra |= self.ssh_config_env({**self.terminals.environ, **extra})
            term = self.terminals.open(path, cols, rows, extra)
        except process.CommandError as e:
            raise Invalid(str(e)) from e
        except OSError as e:
            raise Invalid(
                "the shell couldn't start: {os_message}", os_message=_os_message(e)
            ) from e
        self._done(f"Opened {term.name} ({Path(term.shell).name}) in {path}", cause)
        self._changed("terminals")
        return term.describe()

    async def close_terminal(self, term_id: str, cause: Cause | None = None) -> None:
        term = await self.terminals.close(term_id)
        if term is None:
            raise NotFound("no terminal {term_id}", term_id=repr(term_id))
        self._done(f"Closed {term.name}{term.note}", cause)
        self._changed("terminals")
