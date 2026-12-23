"""The engine machine's state, as Preferences › System › About's Machine panel and the System State
node show it (docs/editors/preferences/models.md#machine): the storage under JIG's folders, a row
per volume; the CPU's use, cores, name and load; the memory used; and each GPU's use, memory,
temperature and driver, with the runtimes JIG would run on it.

Everything is cheap to read, as the panel asks every two seconds while it shows: the GPUs and the
memory are `hardware.py`'s, kept a few seconds; the CPU's use is the busy share of its time since
the last reading, from `/proc/stat` on Linux and `GetSystemTimes` on Windows (none on macOS, which
says its load); storage is `shutil.disk_usage`."""

from __future__ import annotations

import contextlib
import ctypes
import functools
import os
import platform
import shutil
import threading
import time
from pathlib import Path
from typing import Any

from . import hardware

# Tests point these elsewhere.
PROC_STAT = Path("/proc/stat")
CPUINFO = Path("/proc/cpuinfo")
# A first reading, or one after a long pause, measures over this long (seconds).
SAMPLE = 0.1
# A reading older than this (seconds) is too old to measure from.
STALE = 30.0

_lock = threading.Lock()
# The last reading's time, busy and total, and the use it gave.
_last: tuple[float, int, int] | None = None
_use: float | None = None


def storage(places: dict[str, Path]) -> list[dict[str, Any]]:
    """Each volume that holds one of `places` (what JIG keeps there, by name): what it holds, the
    first place's path, and its `total`, `used` and `free` bytes. A place that isn't made yet is
    measured at the nearest folder above it that is."""
    volumes: dict[int, dict[str, Any]] = {}
    for what, path in places.items():
        at = path
        while not at.exists() and at.parent != at:
            at = at.parent
        try:
            device = at.stat().st_dev
            usage = shutil.disk_usage(at)
        except OSError:
            continue
        if device in volumes:
            volumes[device]["holds"].append(what)
            continue
        volumes[device] = {
            "holds": [what],
            "path": str(path),
            "total": usage.total,
            "used": usage.used,
            "free": usage.free,
        }
    return list(volumes.values())


def _proc_times() -> tuple[int, int] | None:
    """Linux: the CPUs' busy and total time, in ticks, from `/proc/stat`'s first line (user, nice,
    system, idle, iowait, irq, softirq, steal; guests are counted in user already)."""
    try:
        with PROC_STAT.open() as f:
            line = f.readline().split()
        ticks = [int(n) for n in line[1:9]]
    except (OSError, ValueError):
        return None
    if line[:1] != ["cpu"] or len(ticks) < 4:
        return None
    total = sum(ticks)
    idle = ticks[3] + (ticks[4] if len(ticks) > 4 else 0)
    return total - idle, total


def _windows_times() -> tuple[int, int] | None:
    """Windows: the CPUs' busy and total time from `GetSystemTimes` (kernel time includes idle)."""
    idle, kernel, user = (ctypes.c_uint64(), ctypes.c_uint64(), ctypes.c_uint64())
    try:
        kernel32 = ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
        if not kernel32.GetSystemTimes(
            ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)
        ):
            return None
    except (OSError, AttributeError):
        return None
    total = kernel.value + user.value
    return total - idle.value, total


def _times() -> tuple[int, int] | None:
    if hardware.PLATFORM == "win32":
        return _windows_times()
    if hardware.PLATFORM.startswith("linux"):
        return _proc_times()
    return None


def cpu_use() -> float | None:
    """The CPUs' use, 0 to 100, since the last reading; a first reading, or one after a long
    pause, waits `SAMPLE` to measure. None where it can't be read (macOS)."""
    global _last, _use
    with _lock:
        now, got = time.monotonic(), _times()
        if got is None:
            return None
        if _last is None or now - _last[0] > STALE:
            _last = (now, *got)
            time.sleep(SAMPLE)
            now, got = time.monotonic(), _times()
            if got is None:
                return None
        busy, total = got[0] - _last[1], got[1] - _last[2]
        # Asked again at once (two panels), the last use stands rather than a moment's.
        if total <= 0 or (_use is not None and now - _last[0] < SAMPLE / 2):
            return _use
        _last = (now, *got)
        _use = round(max(0.0, min(100.0, busy * 100 / total)), 1)
        return _use


@functools.cache
def cpu_name() -> str:
    """The CPU's model, as the system names it; "" when it doesn't."""
    if hardware.PLATFORM == "darwin":
        return hardware._run("sysctl", "-n", "machdep.cpu.brand_string").strip()
    if hardware.PLATFORM.startswith("linux"):
        with contextlib.suppress(OSError):
            for line in CPUINFO.read_text().splitlines():
                key, _, value = line.partition(":")
                if key.strip() in ("model name", "Model", "Hardware") and value.strip():
                    return value.strip()
    return platform.processor()


def cpu() -> dict[str, Any]:
    """The CPU's `use` (%), `cores` (those the system has) and `available` (those the engine may
    use), `name`, and `load` over 1, 5 and 15 minutes (None on Windows)."""
    try:
        available = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        available = os.cpu_count()
    load = None
    with contextlib.suppress(AttributeError, OSError):
        load = [round(n, 2) for n in os.getloadavg()]
    return {
        "use": cpu_use(),
        "cores": os.cpu_count(),
        "available": available,
        "name": cpu_name(),
        "load": load,
    }


def memory() -> dict[str, int] | None:
    """System memory in bytes, `total`, `available` and `used`; None where it can't be read."""
    ram = hardware.memory()
    return ram and {**ram, "used": ram["total"] - ram["available"]}


def gpus() -> tuple[list[dict[str, Any]], str | None]:
    """Each GPU (`hardware.gpus`), and why there's none: `none` when nothing was found, or
    `unreadable` when NVIDIA's tool is here but couldn't reach the driver (a container not given
    the GPU, or a driver not loaded)."""
    found = hardware.gpus()
    if found:
        return found, None
    return [], "unreadable" if shutil.which(hardware.NVIDIA_SMI) else "none"


def runtime_build(label: str, installed: dict[str, Any] | None) -> dict[str, Any]:
    """A runtime as the GPU's status says it: its `label`, the `build` installed (its label, None
    when it isn't installed) and whether that build runs on the GPU."""
    variant = (installed or {}).get("variant")
    return {
        "label": label,
        "build": (installed or {}).get("label") if installed else None,
        "gpu": bool(installed) and variant not in (None, "cpu"),
    }


def state(places: dict[str, Path], runtimes: list[dict[str, Any]]) -> dict[str, Any]:
    """Everything at once, as the panel and the node take it. Reading the GPUs can run
    `nvidia-smi` and a first CPU reading waits, so code on the event loop calls it in a thread."""
    found, why = gpus()
    return {
        "storage": storage(places),
        "cpu": cpu(),
        "memory": memory(),
        "gpus": found,
        "no_gpu": why,
        "runtimes": runtimes,
    }
