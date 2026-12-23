"""macOS and Windows, faked on Linux (docs/architecture/deployment/running.md#helpers): helpers
stopped with the engine, a graceful stop on Windows, Ctrl+C and a closed terminal reaching the
engine alone, system memory read on each, and a Python under Rosetta. macOS's pid files
are tried for real, since Linux's `ps` says when a process started as macOS's does."""

import asyncio
import ctypes
import json
import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from jig import hardware
from jig.database import releases
from jig.process import commands, helpers
from jig.providers import memory  # Before PyTorch's runtime, which imports it.
from jig.runtimes import builds
from jig.runtimes.pytorch import builds as torch_builds


@pytest.fixture
def mac(tmp_path, monkeypatch):
    """The engine as on macOS, keeping its helpers' pid files in a folder of the test's own."""
    monkeypatch.setattr(helpers, "PLATFORM", "darwin")
    monkeypatch.setattr(helpers, "_folder", None)
    monkeypatch.setattr(helpers, "_hang_up", lambda: None)  # The tests' own process keeps its own
    folder = tmp_path / "helpers"
    asyncio.run(helpers.setup(folder))
    return folder


def test_each_system_starts_a_helper_so_it_stops_with_the_engine(monkeypatch):
    for platform, expected in (
        ("linux", {"preexec_fn", "start_new_session"}),
        ("win32", {"creationflags"}),
        ("darwin", {"start_new_session"}),
    ):
        monkeypatch.setattr(helpers, "PLATFORM", platform)
        assert set(helpers.options()) == expected, platform
    monkeypatch.setattr(helpers, "PLATFORM", "win32")
    assert helpers.options()["creationflags"] == 0x200  # CREATE_NEW_PROCESS_GROUP


def test_on_macos_a_helper_has_a_pid_file_while_it_runs(mac):
    async def go():
        p = await helpers.start("sleep", "30")
        record = json.loads((mac / f"{p.pid}.json").read_text())
        assert record["pid"] == p.pid and record["program"] == "sleep"
        assert record["started"] == helpers.started(p.pid)
        assert record["engine"] == {"pid": os.getpid(), "started": helpers.started(os.getpid())}
        await helpers.end(p)
        assert p.returncode is not None
        assert not (mac / f"{p.pid}.json").exists()

    asyncio.run(go())


def _left(folder: Path, pid: int, started: str | None, engine: dict) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / f"{pid}.json"
    record = {"pid": pid, "started": started, "program": "surreal", "engine": engine}
    file.write_text(json.dumps(record))
    return file


def test_on_macos_the_next_engine_ends_the_helpers_a_killed_one_left(tmp_path, monkeypatch):
    monkeypatch.setattr(helpers, "PLATFORM", "darwin")
    monkeypatch.setattr(helpers, "_folder", None)
    # The test's own children stay till it waits for them, so they're given no grace.
    monkeypatch.setattr(helpers, "STOP_GRACE", 0.2)
    folder = tmp_path / "helpers"
    # A killed engine's: a process ended, so its pid's start says it's gone.
    gone = subprocess.Popen(["true"])
    gone.wait()
    dead = {"pid": gone.pid, "started": "Mon Jan  1 00:00:00 2024"}
    left = subprocess.Popen(["sleep", "30"])
    # A running engine's (this one), and a pid given to another process since.
    running = subprocess.Popen(["sleep", "30"])
    me = {"pid": os.getpid(), "started": helpers.started(os.getpid())}
    reused = subprocess.Popen(["sleep", "30"])
    try:
        files = [
            _left(folder, left.pid, helpers.started(left.pid), dead),
            _left(folder, running.pid, helpers.started(running.pid), me),
            _left(folder, reused.pid, "Mon Jan  1 00:00:00 2024", dead),
        ]
        (folder / "broken.json").write_text("{")
        assert asyncio.run(helpers.setup(folder)) == ["surreal"]
        assert left.wait(5) is not None
        assert running.poll() is None and reused.poll() is None
        assert [f.exists() for f in files] == [False, True, False]
        assert not (folder / "broken.json").exists()
    finally:
        for p in (left, running, reused):
            p.kill()
            p.wait()


def test_ctrl_c_and_a_closed_terminal_reach_the_engine_alone_which_stops_its_helpers(monkeypatch):
    async def go():
        p = await helpers.start("sleep", "30")
        try:
            # A session, and so a process group, of its own: the terminal's signals miss it.
            assert os.getsid(p.pid) == p.pid != os.getsid(0)
        finally:
            await helpers.end(p)

    asyncio.run(go())
    before = signal.getsignal(signal.SIGHUP)
    raised: list[int] = []
    monkeypatch.setattr(signal, "raise_signal", raised.append)
    try:
        signal.signal(signal.SIGHUP, signal.SIG_DFL)
        helpers._hang_up()
        handler = signal.getsignal(signal.SIGHUP)
        assert callable(handler)
        handler(signal.SIGHUP, None)
        assert raised == [signal.SIGTERM]  # uvicorn's stop, which stops the helpers
        # Left alone under nohup, and on Windows, which has no SIGHUP to make.
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
        helpers._hang_up()
        assert signal.getsignal(signal.SIGHUP) is signal.SIG_IGN
        monkeypatch.setattr(helpers, "PLATFORM", "win32")
        signal.signal(signal.SIGHUP, signal.SIG_DFL)
        helpers._hang_up()
        assert signal.getsignal(signal.SIGHUP) is signal.SIG_DFL
    finally:
        signal.signal(signal.SIGHUP, before)


def test_linux_and_windows_keep_no_pid_files(tmp_path, monkeypatch):
    monkeypatch.setattr(helpers, "_folder", None)
    monkeypatch.setattr(helpers, "_hang_up", lambda: None)
    folder = tmp_path / "helpers"
    _left(folder, 1, "x", {"pid": 1, "started": "y"})
    assert asyncio.run(helpers.setup(folder)) == []
    assert (folder / "1.json").exists()

    async def go():
        p = await helpers.start("true")
        await p.wait()
        assert not (folder / f"{p.pid}.json").exists()

    asyncio.run(go())


class Kernel32:
    """Windows' kernel32, as far as the Job Object goes."""

    def __init__(self):
        self.calls: list[tuple] = []
        self.limits = None

    def CreateJobObjectW(self, *args):  # noqa: N802
        self.calls.append(("CreateJobObjectW",))
        return 77

    def SetInformationJobObject(self, job, kind, address, size):  # noqa: N802
        self.limits = helpers._Limits.from_address(address).BasicLimitInformation.LimitFlags
        self.calls.append(("SetInformationJobObject", job, kind, size))
        return 1

    def OpenProcess(self, access, inherit, pid):  # noqa: N802
        self.calls.append(("OpenProcess", access, pid))
        return 1000 + pid

    def AssignProcessToJobObject(self, job, handle):  # noqa: N802
        self.calls.append(("AssignProcessToJobObject", job, handle))
        return 1

    def CloseHandle(self, handle):  # noqa: N802
        self.calls.append(("CloseHandle", handle))
        return 1


def test_on_windows_helpers_go_in_one_job_that_kills_them_when_it_closes(monkeypatch):
    k = Kernel32()
    monkeypatch.setattr(helpers, "_kernel32", lambda: k)
    monkeypatch.setattr(helpers, "_job", None)
    helpers._contain(5)
    helpers._contain(6)
    size = ctypes.sizeof(helpers._Limits)
    assert k.calls == [
        ("CreateJobObjectW",),
        ("SetInformationJobObject", 77, 9, size),
        ("OpenProcess", 0x101, 5),
        ("AssignProcessToJobObject", 77, 1005),
        ("CloseHandle", 1005),
        ("OpenProcess", 0x101, 6),
        ("AssignProcessToJobObject", 77, 1006),
        ("CloseHandle", 1006),
    ]
    assert k.limits == 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if sys.maxsize > 2**32:
        assert size == 144  # As Windows' JOBOBJECT_EXTENDED_LIMIT_INFORMATION on 64 bits


class Process:
    """A process that stops when it's sent what's given as `stops`."""

    def __init__(self, stops=None, fails=False):
        self.pid, self.returncode, self.sent = 42, None, []
        self.stops, self.fails = stops, fails
        self.done = asyncio.Event()

    def _got(self, what):
        self.sent.append(what)
        if what == self.stops or what == "kill":
            self.returncode = 1
            self.done.set()

    def send_signal(self, sig):
        if self.fails:
            raise OSError("no console")
        self._got(sig)

    def terminate(self):
        self._got("terminate")

    def kill(self):
        self._got("kill")

    async def wait(self):
        await self.done.wait()
        return self.returncode


def test_on_windows_a_helper_is_asked_to_stop_before_its_ended(monkeypatch):
    monkeypatch.setattr(helpers, "PLATFORM", "win32")
    monkeypatch.setattr(helpers, "STOP_GRACE", 0.05)

    async def go():
        polite = Process(stops=1)  # CTRL_BREAK_EVENT
        await helpers.end(polite)  # type: ignore[arg-type]
        stubborn = Process()
        await helpers.end(stubborn)  # type: ignore[arg-type]
        consoleless = Process(stops="terminate", fails=True)
        await helpers.end(consoleless)  # type: ignore[arg-type]
        return polite.sent, stubborn.sent, consoleless.sent

    assert asyncio.run(go()) == ([1], [1, "kill"], ["terminate"])


def test_on_windows_run_command_ends_what_the_command_started(monkeypatch):
    monkeypatch.setattr(commands, "UNIX", False)
    monkeypatch.setattr(commands, "STOP_GRACE", 0.05)
    ran = []

    async def exec_(*argv, **kwargs):
        ran.append(argv)
        p = Process()
        p.returncode = 0
        p.done.set()
        return p

    monkeypatch.setattr(commands.asyncio, "create_subprocess_exec", exec_)

    async def go():
        stubborn = Process()
        await commands._stop(stubborn)  # type: ignore[arg-type]
        return stubborn.sent

    assert asyncio.run(go()) == [1, "kill"]
    assert ran == [("taskkill", "/F", "/T", "/PID", "42")]
    assert commands._group() == {"creationflags": 0x200}


def test_system_memory_is_read_on_macos_and_windows(monkeypatch):
    said = {
        ("sysctl", "-n", "hw.memsize"): "17179869184\n",
        ("vm_stat",): (
            "Mach Virtual Memory Statistics: (page size of 16384 bytes)\n"
            "Pages free:                               10000.\n"
            "Pages active:                            300000.\n"
            "Pages inactive:                          200000.\n"
            "Pages speculative:                         5000.\n"
            "Pages wired down:                        100000.\n"
        ),
    }
    monkeypatch.setattr(hardware, "_run", lambda *args: said.get(args, ""))
    # The tests' own machine is faked (conftest.py), so what `memory` reads is asked directly.
    monkeypatch.setattr(hardware, "PLATFORM", "darwin")
    assert hardware._system_memory() == {"total": 16 << 30, "available": 215000 * 16384}

    def status(s):
        s.ullTotalPhys, s.ullAvailPhys = 32 << 30, 20 << 30
        return s.dwLength == ctypes.sizeof(s)

    monkeypatch.setattr(hardware, "_global_memory_status", status)
    monkeypatch.setattr(hardware, "PLATFORM", "win32")
    assert hardware._system_memory() == {"total": 32 << 30, "available": 20 << 30}
    monkeypatch.setattr(hardware, "_global_memory_status", lambda s: False)
    assert hardware._system_memory() is None


def test_an_apple_chips_gpu_is_the_system_memory_metal_lets_it_keep(monkeypatch):
    said = {
        ("sysctl", "-n", "hw.memsize"): str(48 << 30),
        ("vm_stat",): "(page size of 16384 bytes)\nPages free:      1000000.\n",
        ("sysctl", "-n", "machdep.cpu.brand_string"): "Apple M4 Pro\n",
        ("sysctl", "-n", "iogpu.wired_limit_mb"): "0\n",
    }
    monkeypatch.setattr(hardware, "_run", lambda *args: said.get(args, ""))
    monkeypatch.setattr(hardware, "PLATFORM", "darwin")
    monkeypatch.setattr(hardware, "MACHINE", "arm64")
    free = 1000000 * 16384
    [gpu] = hardware._apple()
    assert gpu == {
        "name": "Apple M4 Pro",
        "vendor": "apple",
        "unified": True,
        "total": 36 << 30,  # Three-quarters of 48 GB
        "used": (36 << 30) - free,
        "free": free,
    }
    said[("sysctl", "-n", "iogpu.wired_limit_mb")] = "40960\n"
    assert hardware._apple()[0]["total"] == 40 << 30
    said[("sysctl", "-n", "hw.memsize")] = str(16 << 30)
    said[("sysctl", "-n", "iogpu.wired_limit_mb")] = ""
    assert hardware._apple()[0]["total"] == (16 << 30) * 2 // 3
    monkeypatch.setattr(hardware, "MACHINE", "x86_64")  # An Intel Mac's isn't used
    monkeypatch.setattr(hardware, "rosetta", lambda: False)
    assert hardware._apple() == []
    # A Python under Rosetta is Intel's, on Apple's chip, whose GPU llama.cpp's server uses.
    monkeypatch.setattr(hardware, "rosetta", lambda: True)
    assert hardware._apple()[0]["vendor"] == "apple"


def test_under_rosetta_programs_are_the_chips_own_and_pytorch_says_why_it_has_none(monkeypatch):
    monkeypatch.setattr(builds, "PLATFORM", "darwin")
    monkeypatch.setattr(builds.platform, "machine", lambda: "x86_64")
    monkeypatch.setattr(hardware, "rosetta", lambda: True)
    assert builds.machine() == builds.where() == ("macos", "arm64")
    assert releases.CURRENT.asset() == releases.CURRENT.assets["macos", "arm64"]
    # PyTorch's wheels load into this Python, so they'd be Intel's, which PyTorch doesn't build.
    assert torch_builds.machine() == ("macos", "x64")
    chosen = torch_builds.choose(torch_builds.machine(), hardware._apple() or [], None)
    assert chosen.build is None and "Rosetta" in str(chosen.why)
    monkeypatch.setattr(hardware, "rosetta", lambda: False)  # An Intel Mac
    assert (
        builds.where() == ("macos", "x64")
        and releases.CURRENT.asset() == releases.CURRENT.assets["macos", "x64"]
    )
    assert "no build JIG installs" in str(torch_builds.choose(builds.where(), [], None).why)


def test_with_one_pool_a_model_fits_once_in_the_systems_memory():

    gb = 1 << 30
    # 10 GB of weights, 1 GB of them kept on the CPU, and 1 MB of cache a token.
    s = memory.Split(gpu=9 * gb, kv=(1 << 20, 0), cpu=gb)
    ram = {"total": 32 * gb, "available": 20 * gb}
    gpu = {"name": "GPU", "total": 16 * gb, "used": 0, "free": 16 * gb}
    apart = memory.fit(s, 1 << 20, [gpu], 0, ram)
    one = memory.fit(s, 1 << 20, [gpu | {"unified": True}], 0, ram)
    assert apart and one and one["limit"] == "gpu"
    # Apart, the weights kept on the CPU are in other memory; in one pool they take its room.
    assert apart["context"] - one["context"] == gb >> 20
    # What's too big for the GPU runs partly in system memory, which with one pool is the same.
    big = memory.Split(gpu=30 * gb, kv=(1 << 20, 0))
    assert memory.place(big, 4096, [gpu], ram)["where"] == "partly"
    assert memory.place(big, 4096, [gpu | {"unified": True}], ram)["where"] == "none"


def test_in_one_pool_theres_no_fp8_and_an_fp8_file_takes_twice_its_size():
    from test_image_files import GB, where

    # A 32 GB Mac: Metal keeps about 21 GB, and what's free of it is the system's available.
    mac = [{"name": "Apple M2 Max", "unified": True, "total": 21 * GB, "used": 0}]
    ram = {"total": 32 * GB, "available": 26 * GB}
    bf16 = {"kind": "diffusion_models", "precision": "bf16", "parameters": 12 * 10**9}
    # Apart, a 24 GB bf16 file fits in fp8; Apple's GPU has none, so it runs partly.
    assert where(bf16, 24 * GB, [{**mac[0], "unified": False}], ram) == "fp8"
    assert where(bf16, 24 * GB, mac, ram) == "partly"
    # Partly is what fits in the one pool, not the GPU's room and the system's both.
    assert where(bf16, 28 * GB, mac, ram) == "none"
    # An fp8 file is made bf16 as it loads.
    fp8 = {**bf16, "precision": "fp8"}
    assert where(fp8, 9 * GB, mac, ram) == "gpu"
    assert where(fp8, 12 * GB, mac, ram) == "partly"
    assert where(fp8, 14 * GB, mac, ram) == "none"
