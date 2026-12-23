"""The engine's machine: its GPUs' memory and its system memory, for estimating what a model
needs beside what's free (docs/editors/agents.md#sidebar-n), and NVIDIA's driver and each card's
compute capability, for choosing the build of JIG's runtime
(docs/ai/models/runtime.md#installed-from-preferences).

Memory is read only when the connection runs on this machine (Preferences › AI), since the
figures are about the machine the engine runs on. NVIDIA cards are read with `nvidia-smi`, AMD
cards from the driver's files in `/sys/class/drm`, and Apple's chips' GPU as the system memory it
shares, up to Metal's limit (`unified`); system memory from `/proc/meminfo` on Linux,
`sysctl` and `vm_stat` on macOS, and `GlobalMemoryStatusEx` on Windows. NVIDIA's and AMD's
cards' use, temperature and driver come with their memory, for Preferences › System's Machine
(`machine.py`). Readings are kept for a few seconds, as the sidebar and that panel ask often."""

from __future__ import annotations

import asyncio
import contextlib
import ctypes
import functools
import platform
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Seconds a reading is reused.
FRESH = 5.0
_cache: dict[str, tuple[float, Any]] = {}

# Tests point these elsewhere.
PLATFORM = sys.platform
MACHINE = platform.machine().lower()
DRM = Path("/sys/class/drm")
MEMINFO = Path("/proc/meminfo")
NVIDIA_SMI = "nvidia-smi"


def _cached(key: str, read):
    now = time.monotonic()
    hit = _cache.get(key)
    if hit and now - hit[0] < FRESH:
        return hit[1]
    value = read()
    _cache[key] = (now, value)
    return value


def gpus() -> list[dict[str, Any]]:
    """Each GPU's name and memory in bytes: `total`, `used`, `free`, with its `use` (%),
    `temperature` and `temperature_limit` (°C: where NVIDIA's slows down, AMD's critical point)
    and `driver` where they can be read (NVIDIA's and AMD's), None otherwise.
    Empty when there's none that can be read. Apple's is `unified`: its memory is the system's."""
    return _cached("gpus", lambda: _nvidia() or _amd() or _apple())


# What `nvidia-smi` is asked of each card; `temperature.gpu.tlimit`, the degrees left before it
# slows down, only drivers from about 2023 know, and an older one refuses the whole query.
NVIDIA_FIELDS = (
    "name,memory.total,memory.used,memory.free,utilization.gpu,temperature.gpu,driver_version"
)
TLIMIT = "temperature.gpu.tlimit"
# Cleared once a driver has answered without it, so it's asked once a run, not each time.
_tlimit = True


def _nvidia() -> list[dict[str, Any]]:
    global _tlimit
    unit = "--format=csv,noheader,nounits"
    if _tlimit:
        out, problem = _smi_run(f"--query-gpu={NVIDIA_FIELDS},{TLIMIT}", unit)
        # Only a driver that names the field as unknown is asked again without it; one that
        # can't be reached would fail the second query too, so it isn't asked.
        if not out and "valid field" in problem.lower():
            out = _smi(f"--query-gpu={NVIDIA_FIELDS}", unit)
            _tlimit = not out
    else:
        out = _smi(f"--query-gpu={NVIDIA_FIELDS}", unit)
    found = []
    for line in out.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 4:
            continue
        try:
            total, used, free = (int(float(p)) * 1024 * 1024 for p in parts[1:4])
        except ValueError:
            continue
        use, temperature, driver, margin = parts[4:8] + [""] * (8 - len(parts))
        heat, left = _number(temperature), _number(margin)
        found.append(
            {"name": parts[0], "vendor": "nvidia", "total": total, "used": used, "free": free}
            | {"use": _number(use), "temperature": heat, "driver": driver or None}
            | {"temperature_limit": heat + left if heat is not None and left is not None else None}
        )
    return found


def _number(text: str) -> float | None:
    """A reading, None for `[N/A]` and the like."""
    try:
        return float(text)
    except ValueError:
        return None


def nvidia() -> dict[str, Any] | None:
    """NVIDIA's driver version (`"580.95.05"`) and each card's compute capability (`"8.9"`), for
    choosing a CUDA build; None when there's no NVIDIA card that can be read."""
    return _cached("nvidia", _driver)


def _driver() -> dict[str, Any] | None:
    out = _smi("--query-gpu=driver_version,compute_cap", "--format=csv,noheader")
    rows = [[p.strip() for p in line.split(",")] for line in out.splitlines() if line.strip()]
    rows = [r for r in rows if len(r) == 2]
    if not rows:
        return None
    return {"driver": rows[0][0], "compute": [r[1] for r in rows]}


@dataclass(frozen=True)
class Reading:
    """The GPUs and NVIDIA's driver, read together for choosing a runtime's build. Reading them
    can run `nvidia-smi`, so code on the event loop takes one from `read()`."""

    gpus: list[dict[str, Any]]
    nvidia: dict[str, Any] | None


def reading() -> Reading:
    return Reading(gpus(), nvidia())


async def read() -> Reading:
    """`reading()` in a thread, off the event loop."""
    return await asyncio.to_thread(reading)


def gpu_processes() -> dict[int, int]:
    """The GPU memory each process uses, in bytes, by process id: NVIDIA's cards only."""
    found: dict[int, int] = {}
    out = _smi("--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits")
    for line in out.splitlines():
        pid, _, used = (p.strip() for p in line.partition(","))
        with contextlib.suppress(ValueError):
            found[int(pid)] = found.get(int(pid), 0) + int(float(used)) * 1024 * 1024
    return found


def _smi(*args: str) -> str:
    """What `nvidia-smi` says, "" when it's missing or fails."""
    return _smi_run(*args)[0]


def _smi_run(*args: str) -> tuple[str, str]:
    """What `nvidia-smi` says and, when it fails, what it said about why ("" if it's missing,
    or when it worked): it reports an unknown field and an unreachable driver alike by failing."""
    exe = shutil.which(NVIDIA_SMI)
    if not exe:
        return "", ""
    try:
        done = subprocess.run([exe, *args], capture_output=True, text=True, timeout=5, check=True)
    except subprocess.CalledProcessError as e:
        return "", f"{e.stdout or ''}\n{e.stderr or ''}"
    except (OSError, subprocess.SubprocessError):
        return "", ""
    return done.stdout, ""


def _amd() -> list[dict[str, Any]]:
    found = []
    try:
        cards = sorted(DRM.glob("card[0-9]*/device"))
    except OSError:
        return []
    for dev in cards:
        try:
            total = int((dev / "mem_info_vram_total").read_text())
            used = int((dev / "mem_info_vram_used").read_text())
        except (OSError, ValueError):
            continue
        name = "AMD GPU"
        with contextlib.suppress(OSError):
            name = (dev / "product_name").read_text().strip() or name
        found.append(
            {"name": name, "vendor": "amd", "total": total, "used": used, "free": total - used}
            | _amd_state(dev)
        )
    return found


def _amd_state(dev: Path) -> dict[str, Any]:
    """An AMD card's use (%), temperature (°C), its critical temperature (its sensor's
    `temp1_crit`, where it shuts down, not where it slows) and driver, from the driver's files;
    None for what's missing."""
    use = temperature = limit = driver = None
    with contextlib.suppress(OSError, ValueError):
        use = float((dev / "gpu_busy_percent").read_text())
    sensor = next(iter(sorted(dev.glob("hwmon/hwmon*/temp1_input"))), None)
    if sensor is not None:
        with contextlib.suppress(OSError, ValueError):
            temperature = int(sensor.read_text()) / 1000
        with contextlib.suppress(OSError, ValueError):
            limit = int((sensor.parent / "temp1_crit").read_text()) / 1000
    with contextlib.suppress(OSError):
        driver = (dev / "driver").resolve().name or None
    return {"use": use, "temperature": temperature, "temperature_limit": limit, "driver": driver}


@functools.cache
def rosetta() -> bool:
    """Whether this Python runs as Intel's on Apple's chips, under Rosetta
    (`sysctl.proc_translated`): the programs it starts still run as the chips' own, and use their
    GPU, but the packages it loads have to be Intel's."""
    return PLATFORM == "darwin" and _run("sysctl", "-in", "sysctl.proc_translated").strip() == "1"


def _apple() -> list[dict[str, Any]]:
    """An Apple chip's GPU, whose memory is the system's: as much as Metal lets it keep
    (`_metal_limit`), what's free of it being the system's available memory up to that. Found
    under Rosetta too, as llama.cpp's server runs as the chip's own."""
    if PLATFORM != "darwin" or (MACHINE != "arm64" and not rosetta()):
        return []
    ram = _mac_memory()
    if ram is None:
        return []
    total = _metal_limit(ram["total"])
    free = min(total, ram["available"])
    name = _run("sysctl", "-n", "machdep.cpu.brand_string").strip() or "Apple GPU"
    gpu = {"name": name, "vendor": "apple", "unified": True}
    return [gpu | {"total": total, "used": total - free, "free": free}]


def _metal_limit(memory: int) -> int:
    """The memory Metal lets the GPU keep (its recommended working set, which llama.cpp keeps
    to): what `iogpu.wired_limit_mb` sets, else macOS's own, about two-thirds of the memory up to
    36 GB and three-quarters above."""
    with contextlib.suppress(ValueError):
        set_mb = int(_run("sysctl", "-n", "iogpu.wired_limit_mb").strip())
        if set_mb > 0:
            return min(memory, set_mb << 20)
    return memory * 3 // 4 if memory > 36 << 30 else memory * 2 // 3


def memory() -> dict[str, int] | None:
    """System memory in bytes: `total` and `available`; None where it can't be read."""
    return _cached("memory", _system_memory)


def _system_memory() -> dict[str, int] | None:
    if PLATFORM == "darwin":
        return _mac_memory()
    if PLATFORM == "win32":
        return _windows_memory()
    return _meminfo()


def _meminfo() -> dict[str, int] | None:
    try:
        lines = MEMINFO.read_text().splitlines()
    except OSError:
        return None
    got = {}
    for line in lines:
        k, _, v = line.partition(":")
        parts = v.split()
        if k in ("MemTotal", "MemAvailable") and parts:
            got[k] = int(parts[0]) * 1024
    if "MemTotal" not in got:
        return None
    return {"total": got["MemTotal"], "available": got.get("MemAvailable", 0)}


def _run(*args: str) -> str:
    """What a program says, "" when it's missing or fails."""
    try:
        return subprocess.run(
            list(args), capture_output=True, text=True, timeout=5, check=True
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _mac_memory() -> dict[str, int] | None:
    """macOS: its memory from `sysctl`, and what's available from `vm_stat` as the pages free,
    inactive and speculative, those the system gives a program without swapping."""
    try:
        total = int(_run("sysctl", "-n", "hw.memsize").strip())
    except ValueError:
        return None
    stat = _run("vm_stat")
    size = re.search(r"page size of (\d+) bytes", stat)
    pages = dict(re.findall(r"^Pages (\w+):\s+(\d+)\.", stat, re.MULTILINE))
    free = sum(int(pages.get(k, 0)) for k in ("free", "inactive", "speculative"))
    return {"total": total, "available": free * int(size[1]) if size else 0}


class _MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_uint32),
        ("dwMemoryLoad", ctypes.c_uint32),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]


def _global_memory_status(status: _MemoryStatus) -> bool:
    kernel32 = ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
    return bool(kernel32.GlobalMemoryStatusEx(ctypes.byref(status)))


def _windows_memory() -> dict[str, int] | None:
    """Windows: its physical memory and what's available, from `GlobalMemoryStatusEx`."""
    status = _MemoryStatus()
    status.dwLength = ctypes.sizeof(status)
    try:
        if not _global_memory_status(status):
            return None
    except OSError:
        return None
    return {"total": status.ullTotalPhys, "available": status.ullAvailPhys}


def gpus_now() -> list[dict[str, Any]]:
    """`gpus()` read now rather than kept, as a model about to load needs."""
    _cache.pop("gpus", None)
    return gpus()


def memory_now() -> dict[str, int] | None:
    """`memory()` read now rather than kept, as a part about to load needs."""
    _cache.pop("memory", None)
    return memory()


def forget() -> None:
    """Drop cached readings (tests)."""
    _cache.clear()
