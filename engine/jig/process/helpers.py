"""Helpers (docs/architecture/deployment/running.md#helpers): the programs the engine starts to run
beside it, llama.cpp's and PyTorch's workers and the database's server. Each stops with the engine,
even when the engine is killed, so none is left holding GPU memory or the database's folder:

- on Linux the kernel sends it SIGTERM when the engine ends (PR_SET_PDEATHSIG);
- on Windows it's in a Job Object the engine holds, which kills what's in it when the engine
  ends and its last handle closes;
- on macOS, which has neither, it has a pid file in the engine's data folder, with its start
  time and its engine's, and the next engine to start ends those whose engine is gone (`setup`).

Stopping one asks first, with SIGTERM or on Windows CTRL_BREAK_EVENT to its process group, and
makes it stop after a grace. On macOS and Linux it's in a session of its own, so Ctrl+C in the
engine's terminal reaches the engine alone, which stops its helpers once it's done with them (the
database's server last); and a closed terminal's SIGHUP, which no longer reaches them, stops the
engine as SIGTERM does (`setup`), and them with it."""

from __future__ import annotations

import asyncio
import contextlib
import ctypes
import functools
import json
import logging
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from .commands import CREATE_NEW_PROCESS_GROUP, CTRL_BREAK_EVENT, STOP_GRACE

log = logging.getLogger(__name__)

# The system, read here so tests can stand in for another.
PLATFORM = sys.platform
# Windows' values, which Python's `ctypes` has only there.
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
PROCESS_SET_QUOTA = 0x100
PROCESS_TERMINATE = 0x1

# Where pid files are kept, set at start-up (`setup`); with none, as in most tests, none is.
_folder: Path | None = None
_job: int | None = None


def _how() -> str:
    """How helpers are stopped with the engine here: `linux`, `job` or `files`."""
    if PLATFORM.startswith("linux"):
        return "linux"
    return "job" if PLATFORM == "win32" else "files"


def _die_with_parent() -> None:
    """In the helper before it runs: be stopped when the engine is (Linux's PR_SET_PDEATHSIG)."""
    with contextlib.suppress(Exception):
        ctypes.CDLL(None).prctl(1, signal.SIGTERM)


def options() -> dict[str, Any]:
    """What `asyncio.create_subprocess_exec` is given for a helper on this system."""
    match _how():
        case "linux":
            return {"preexec_fn": _die_with_parent, "start_new_session": True}
        case "job":
            # Its own group, so CTRL_BREAK_EVENT reaches it and not the engine.
            return {"creationflags": CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


async def start(program: str, *args: str, **kwargs: Any) -> asyncio.subprocess.Process:
    """Start a helper, made to stop with the engine. Where that can't be arranged, it runs
    anyway, the reason logged: the engine stopped as it should still stops it."""
    process = await asyncio.create_subprocess_exec(program, *args, **kwargs, **options())
    try:
        if _how() == "job":
            _contain(process.pid)
        elif _how() == "files" and _folder is not None:
            await asyncio.to_thread(_note, _folder, process.pid, Path(program).name)
    except OSError as e:
        log.warning(f"{Path(program).name} won't be stopped if JIG is killed: {e}")
    return process


async def end(process: asyncio.subprocess.Process) -> None:
    """Stop a helper: asked, then made to after a grace."""
    if process.returncode is None:
        _ask(process)
        try:
            await asyncio.wait_for(process.wait(), STOP_GRACE)
        except TimeoutError:
            with contextlib.suppress(ProcessLookupError):
                process.kill()
            await process.wait()
    if _folder is not None:
        with contextlib.suppress(OSError):
            (_folder / f"{process.pid}.json").unlink(missing_ok=True)


def _ask(process: asyncio.subprocess.Process) -> None:
    with contextlib.suppress(ProcessLookupError):
        if _how() == "job":
            try:
                process.send_signal(CTRL_BREAK_EVENT)
                return
            except OSError:  # No console to send it through: TerminateProcess, then.
                pass
        process.terminate()


# Windows: the Job Object.


class _Basic(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", ctypes.c_uint32),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_uint32),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_uint32),
        ("SchedulingClass", ctypes.c_uint32),
    ]


class _Io(ctypes.Structure):
    _fields_ = [
        (f"{kind}{count}", ctypes.c_uint64)
        for count in ("OperationCount", "TransferCount")
        for kind in ("Read", "Write", "Other")
    ]


class _Limits(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _Basic),
        ("IoInfo", _Io),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


@functools.cache
def _kernel32() -> Any:
    k = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    void, dword = ctypes.c_void_p, ctypes.c_uint32
    k.CreateJobObjectW.restype = void
    k.CreateJobObjectW.argtypes = (void, ctypes.c_wchar_p)
    k.SetInformationJobObject.argtypes = (void, ctypes.c_int, void, dword)
    k.OpenProcess.restype = void
    k.OpenProcess.argtypes = (dword, ctypes.c_int, dword)
    k.AssignProcessToJobObject.argtypes = (void, void)
    k.CloseHandle.argtypes = (void,)
    return k


def _failed(what: str) -> OSError:
    code = ctypes.get_last_error()  # type: ignore[attr-defined]
    return OSError(f"{what} failed (Windows error {code})")


def _the_job() -> int:
    """The engine's Job Object, made the first time: what's in it is killed when it closes,
    which the engine's ending does, however it ends. Its handle is never closed before."""
    global _job
    if _job is not None:
        return _job
    k = _kernel32()
    job = k.CreateJobObjectW(None, None)
    if not job:
        raise _failed("CreateJobObject")
    limits = _Limits()
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    size = ctypes.sizeof(limits)
    if not k.SetInformationJobObject(
        job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION, ctypes.addressof(limits), size
    ):
        k.CloseHandle(job)
        raise _failed("SetInformationJobObject")
    _job = job
    return job


def _contain(pid: int) -> None:
    """Put the helper with `pid` in the engine's Job Object."""
    k, job = _kernel32(), _the_job()
    handle = k.OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE, False, pid)
    if not handle:
        raise _failed("OpenProcess")
    try:
        if not k.AssignProcessToJobObject(job, handle):
            raise _failed("AssignProcessToJobObject")
    finally:
        k.CloseHandle(handle)


# macOS: pid files.


def started(pid: int) -> str | None:
    """When the process `pid` started, as `ps` says, or None when there's none: with its pid,
    what tells a helper from a process given the same pid after it ended."""
    try:
        done = subprocess.run(
            ["ps", "-o", "lstart=", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=10,
            env={"PATH": os.environ.get("PATH", "/bin:/usr/bin"), "LC_ALL": "C"},
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() or None


def _note(folder: Path, pid: int, program: str) -> None:
    """The helper's pid file, written as it starts."""
    me = os.getpid()
    record = {
        "pid": pid,
        "started": started(pid),
        "program": program,
        "engine": {"pid": me, "started": _engine_started(me)},
    }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{pid}.json").write_text(json.dumps(record))


@functools.cache
def _engine_started(pid: int) -> str | None:
    return started(pid)


async def setup(folder: Path) -> list[str]:
    """At start-up: on macOS and Linux, a closed terminal stops the engine as SIGTERM does
    (`_hang_up`); keep helpers' pid files in `folder` (macOS), and end the helpers a killed engine
    left there, those whose engine is gone. Says which it ended."""
    global _folder
    _folder = folder
    _hang_up()
    if _how() != "files" or not folder.is_dir():
        return []
    return await asyncio.to_thread(_sweep, folder)


def _hang_up() -> None:
    """SIGHUP, which a closed terminal sends, made SIGTERM, which uvicorn stops the engine for,
    stopping its helpers, which are in sessions of their own. Left as it is when it's ignored
    (`nohup`), and where signals can't be set: Windows, and a thread other than the main one, as
    in tests."""
    if _how() == "job" or threading.current_thread() is not threading.main_thread():
        return
    if signal.getsignal(signal.SIGHUP) is not signal.SIG_IGN:
        signal.signal(signal.SIGHUP, lambda *_: signal.raise_signal(signal.SIGTERM))


def _sweep(folder: Path) -> list[str]:
    ended = []
    for file in folder.glob("*.json"):
        try:
            record = json.loads(file.read_text())
            pid, engine = int(record["pid"]), record["engine"]
            if engine["started"] and started(int(engine["pid"])) == engine["started"]:
                continue  # Another engine's, still running.
            if record["started"] and started(pid) == record["started"]:
                _kill(pid, record["started"])
                ended.append(str(record.get("program") or pid))
        except (OSError, ValueError, KeyError, TypeError):
            pass
        with contextlib.suppress(OSError):
            file.unlink()
    for program in ended:
        log.info(f"Stopped {program}, left running by a JIG that was killed")
    return ended


def _kill(pid: int, since: str) -> None:
    """End a leftover helper: asked, then made to after a grace."""
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.kill(pid, signal.SIGTERM)
        deadline = time.monotonic() + STOP_GRACE
        while time.monotonic() < deadline:
            if started(pid) != since:
                return
            time.sleep(0.1)
        os.kill(pid, signal.SIGKILL)
