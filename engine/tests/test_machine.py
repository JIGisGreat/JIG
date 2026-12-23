"""The engine machine's state: storage, CPU, memory and GPUs, as Preferences › System and the
System State node read it (docs/editors/preferences/models.md#machine). conftest gives every test no
GPU; these patch the readings they need, so nothing real is read but the disk."""

from __future__ import annotations

import os
import subprocess

import pytest
from test_operations import client, one

from jig import hardware, machine

GB = 1 << 30
CARD = {"name": "RTX 4090", "vendor": "nvidia", "total": 24 * GB, "used": 6 * GB}
GPU = CARD | {"free": 18 * GB, "use": 37.0, "temperature": 61.0, "driver": "580.95.05"}
GPU |= {"temperature_limit": 83.0}


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    """No CPU reading carried between tests, and no wait for a first one."""
    monkeypatch.setattr(machine, "_last", None)
    monkeypatch.setattr(machine, "_use", None)
    monkeypatch.setattr(machine, "SAMPLE", 0.0)
    monkeypatch.setattr(hardware, "_tlimit", True)


def fake_smi(monkeypatch, answer):
    """`nvidia-smi` faked at the subprocess: `answer(query)` is its output, or an
    `(exit status, output)` for a failure. Returns the queries asked."""
    asked = []

    def run(cmd, **kwargs):
        query = cmd[1]
        asked.append(query)
        got = answer(query)
        if isinstance(got, tuple):
            raise subprocess.CalledProcessError(got[0], cmd, output=got[1], stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout=got, stderr="")

    monkeypatch.setattr(hardware.shutil, "which", lambda name: "/usr/bin/nvidia-smi")
    monkeypatch.setattr(hardware.subprocess, "run", run)
    return asked


NO_FIELD = (2, 'Field "temperature.gpu.tlimit" is not a valid field to query.\n')
NO_DRIVER = (9, "NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver.\n")
OLD = "RTX 4090, 24576, 6144, 18432, 37, 61, 580.95.05\n"


def test_nvidias_cards_give_their_use_temperature_and_driver_with_their_memory(monkeypatch):
    out = (
        "RTX 4090, 24576, 6144, 18432, 37, 61, 580.95.05, 22\n"
        "RTX A2000, 6144, 0, 6144, [N/A], [N/A], 580.95.05, [N/A]\n"
    )
    fake_smi(monkeypatch, lambda query: out)
    first, second = hardware._nvidia()
    # The limit is where it slows down: the degrees left (tlimit) above its temperature.
    assert first == GPU
    assert (second["use"], second["temperature"], second["driver"]) == (None, None, "580.95.05")
    assert second["temperature_limit"] is None
    # An older answer of memory alone still reads.
    fake_smi(monkeypatch, lambda query: "RTX 4090, 24576, 6144, 18432\n")
    nothing = {"use": None, "temperature": None, "driver": None, "temperature_limit": None}
    assert hardware._nvidia()[0] == GPU | nothing


def test_a_driver_that_doesnt_know_tlimit_is_asked_again_without_it_and_then_only_so(monkeypatch):
    asked = fake_smi(monkeypatch, lambda query: NO_FIELD if "tlimit" in query else OLD)
    assert hardware._nvidia()[0] == GPU | {"temperature_limit": None}
    assert hardware._nvidia()[0] == GPU | {"temperature_limit": None}
    assert ["tlimit" in a for a in asked] == [True, False, False]


def test_an_unreachable_driver_is_asked_once_and_tlimit_stays_on(monkeypatch):
    asked = fake_smi(monkeypatch, lambda query: NO_DRIVER)
    assert hardware._nvidia() == []
    assert len(asked) == 1
    # It comes back: the limit is read again, never turned off by the failures.
    out = "RTX 4090, 24576, 6144, 18432, 37, 61, 580.95.05, 22\n"
    fake_smi(monkeypatch, lambda query: out)
    assert hardware._nvidia()[0] == GPU


def test_a_failure_not_of_the_field_leaves_tlimit_on(monkeypatch):
    # A transient failure of the first query, with no word of the field.
    asked = fake_smi(monkeypatch, lambda query: (1, "busy\n") if "tlimit" in query else OLD)
    assert hardware._nvidia() == []
    assert hardware._tlimit is True
    assert len(asked) == 1


def test_amds_cards_give_theirs_from_the_drivers_files(tmp_path, monkeypatch):
    dev = tmp_path / "card1/device"
    (dev / "hwmon/hwmon3").mkdir(parents=True)
    (tmp_path / "drivers/amdgpu").mkdir(parents=True)
    (dev / "driver").symlink_to(tmp_path / "drivers/amdgpu")
    for name, text in {
        "mem_info_vram_total": str(16 * GB),
        "mem_info_vram_used": str(4 * GB),
        "product_name": "Radeon RX 7800 XT",
        "gpu_busy_percent": "12",
        "hwmon/hwmon3/temp1_input": "48000",
        "hwmon/hwmon3/temp1_crit": "100000",
    }.items():
        (dev / name).write_text(text)
    monkeypatch.setattr(hardware, "DRM", tmp_path)
    [gpu] = hardware._amd()
    assert gpu["name"] == "Radeon RX 7800 XT" and gpu["free"] == 12 * GB
    assert (gpu["use"], gpu["temperature"], gpu["driver"]) == (12.0, 48.0, "amdgpu")
    assert gpu["temperature_limit"] == 100.0
    (dev / "gpu_busy_percent").unlink()
    (dev / "hwmon/hwmon3/temp1_crit").unlink()
    assert (hardware._amd()[0]["use"], hardware._amd()[0]["temperature_limit"]) == (None, None)


def test_the_cpus_use_is_its_busy_share_since_the_last_reading(tmp_path, monkeypatch):
    stat = tmp_path / "stat"
    # user nice system idle iowait irq softirq steal guest guest_nice: idle and iowait are idle,
    # guests are in user already.
    stat.write_text("cpu  100 0 100 700 100 0 0 0 50 0\ncpu0 1 2 3 4\n")
    monkeypatch.setattr(machine, "PROC_STAT", stat)
    assert machine._proc_times() == (200, 1000)
    real = machine._times
    readings = iter([(200, 1000), (300, 1200), (999, 9999)])
    monkeypatch.setattr(machine, "_times", lambda: next(readings))
    # A first reading measures over SAMPLE: 100 busy ticks of 200.
    assert machine.cpu_use() == 50.0
    # Asked again at once, the last use stands.
    monkeypatch.setattr(machine, "SAMPLE", 60.0)
    assert machine.cpu_use() == 50.0
    # Where it can't be read (macOS), there's none, and the rest still is.
    monkeypatch.setattr(hardware, "PLATFORM", "darwin")
    monkeypatch.setattr(machine, "_times", real)
    monkeypatch.setattr(hardware, "_run", lambda *args: "Apple M3 Max\n")
    machine.cpu_name.cache_clear()
    cpu = machine.cpu()
    assert cpu["use"] is None and cpu["name"] == "Apple M3 Max"
    assert cpu["cores"] == os.cpu_count()
    machine.cpu_name.cache_clear()


def test_storage_is_a_row_per_volume_of_what_jig_keeps_there(tmp_path):
    (tmp_path / "data").mkdir()
    rows = machine.storage(
        {"data": tmp_path / "data", "files": tmp_path, "models": tmp_path / "not/made/yet"}
    )
    # All on one volume, a folder not made yet measured at the one above it.
    [row] = rows
    assert row["holds"] == ["data", "files", "models"]
    assert row["total"] >= row["free"] > 0 and row["path"] == str(tmp_path / "data")


def test_the_endpoint_and_the_node_say_the_machines_state(tmp_path, monkeypatch):
    c = client(tmp_path)
    monkeypatch.setattr(hardware, "gpus", lambda: [GPU])
    state = c.get("/api/system/state").json()
    assert state["gpus"] == [GPU] and state["no_gpu"] is None
    assert state["memory"] == {"total": 64 * GB, "available": 32 * GB, "used": 32 * GB}
    assert {"data", "files", "cache", "models"} <= {h for v in state["storage"] for h in v["holds"]}
    assert [r["label"] for r in state["runtimes"]] == ["llama.cpp", "PyTorch"]
    assert not any(r["build"] or r["gpu"] for r in state["runtimes"])  # none installed
    assert one(c, "system.machine_state", {}, "gpus", "json")["outputs"]["r"] == [GPU]
    # Without a GPU, why: none found, or NVIDIA's tool here without its driver.
    monkeypatch.setattr(hardware, "gpus", lambda: [])
    monkeypatch.setattr(hardware, "NVIDIA_SMI", "no-such-program-here")
    assert c.get("/api/system/state").json()["no_gpu"] == "none"
    monkeypatch.setattr(hardware, "NVIDIA_SMI", "sh")
    assert one(c, "system.machine_state", {}, "no_gpu")["outputs"]["r"] == "unreadable"


def test_a_runtimes_build_says_whether_it_runs_on_the_gpu():
    cuda = {"variant": "cuda-13", "label": "CUDA 13"}
    assert machine.runtime_build("llama.cpp", cuda) == {
        "label": "llama.cpp",
        "build": "CUDA 13",
        "gpu": True,
    }
    assert machine.runtime_build("PyTorch", {"variant": "cpu", "label": "CPU"})["gpu"] is False
    assert machine.runtime_build("PyTorch", None) == {
        "label": "PyTorch",
        "build": None,
        "gpu": False,
    }
