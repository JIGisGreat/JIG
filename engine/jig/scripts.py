"""Python scripts for the Python Script node (docs/nodes/python-script.md): which Python
runs them, the job `script_runner.py` reads, and what it says back. The script runs in a process of
its own, through `process.run_command`, so it can be cancelled and timed out, and can't take the
engine down with it."""

from __future__ import annotations

import json
import keyword
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from .messages import Said, msg

RUNNER = Path(__file__).with_name("script_runner.py")
# The node's Code until it's changed, which an import lists as it lists what's typed
# (`sharing/trust.py`).
CODE = """\
# Each input is a variable named after it (Value.001 is Value_001);
# set a variable for each output.
"""


class ScriptError(Said, Exception):
    """What went wrong, in words for the node."""


def variable(name: str) -> str:
    """The Python variable an item's name is: `Value.001` is `Value_001`, `2nd` is `_2nd`."""
    v = re.sub(r"\W", "_", name.strip()) or "_"
    if v[0].isdigit():
        v = "_" + v
    return v + "_" if keyword.iskeyword(v) else v


def variables(names: list[str], side: str) -> dict[str, str]:
    """Each name's variable, by variable; two names that make the same one are an error."""
    out: dict[str, str] = {}
    for name in names:
        v = variable(name)
        if v in out:
            text = msg("the inputs {one} and {other} are both the variable {variable}")
            if side == "outputs":
                text = msg("the outputs {one} and {other} are both the variable {variable}")
            raise ScriptError(text, one=repr(out[v]), other=repr(name), variable=v)
        out[v] = name
    return out


def environment_python(folder: Path, windows: bool = sys.platform == "win32") -> Path:
    """The Python of the virtual environment in `folder`, where venv and uv put it:
    `Scripts\\python.exe` on Windows, `bin/python` elsewhere."""
    return folder / "Scripts" / "python.exe" if windows else folder / "bin" / "python"


def interpreter(python: str, base: Path, environ: dict[str, str]) -> Path:
    """The Python to run: the engine's own when `python` is empty, else a program's path
    (relative ones start in `base`), a virtual environment's folder, or a name on `PATH`."""
    python = python.strip()
    if not python:
        return Path(sys.executable)
    given = Path(python).expanduser()
    if not given.is_absolute() and len(given.parts) == 1 and not (base / given).exists():
        found = shutil.which(python, path=environ.get("PATH"))
        if found is None:
            raise ScriptError("there's no {python} on the PATH", python=python)
        return Path(found)
    path = given if given.is_absolute() else base / given
    if path.is_dir():
        found = environment_python(path)
        if found.is_file():
            return found
        raise ScriptError(
            "{path} is a folder with no {python}, so not a virtual environment",
            path=path,
            python=found.relative_to(path).as_posix(),
        )
    if not path.is_file():
        raise ScriptError("there's no Python at {path}", path=path)
    return path


def job(
    folder: Path,
    script: Path | None,
    code: str,
    inputs: dict[str, Any],
    outputs: list[str],
) -> tuple[dict[str, Any], str]:
    """The job for `script_runner.py`, without its `result`, and the folder to put first on
    `sys.path`: the script's own, or for Code the folder it runs in."""
    names = variables(list(inputs), "inputs")
    out = variables(outputs, "outputs")
    if script is not None:
        try:
            code = script.read_bytes().decode("utf-8-sig")
        except FileNotFoundError:
            raise ScriptError("there's no script {script}", script=repr(str(script))) from None
        except IsADirectoryError:
            raise ScriptError("{script} is a folder, not a script", script=script) from None
        except UnicodeDecodeError:
            raise ScriptError("{script} isn't UTF-8 text", script=script) from None
    first = str(script.parent if script is not None else folder)
    return {
        "script": str(script) if script is not None else "",
        "code": code,
        "inputs": {v: inputs[name] for v, name in names.items()},
        "outputs": out,
    }, first


def command(python: Path, job_path: Path, first: str) -> list[str]:
    return [str(python), "-c", RUNNER.read_text(encoding="utf-8"), str(job_path), first]


def environment(environ: dict[str, str]) -> dict[str, str]:
    """The engine's environment, with what `print` writes sent at once, as UTF-8."""
    return {**environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}


def outcome(result_path: Path, exit_code: int, stderr: str, script: str) -> dict[str, Any]:
    """The outputs by variable, or the error the script or its Python ended with."""
    try:
        result = json.loads(result_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        last = next((ln for ln in reversed(stderr.splitlines()) if ln.strip()), "")
        raise ScriptError(
            f"Python exited with {exit_code} before the script finished"
            + (f": {last.strip()}" if last else "")
        ) from None
    if "error" in result:
        line = result.get("line")
        raise ScriptError(result["error"] + (f", at line {line} of {script}" if line else ""))
    return result["outputs"]


def write_job(path: Path, data: dict[str, Any]) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, default=str)
