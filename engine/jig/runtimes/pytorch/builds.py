"""The PyTorch runtime's builds (docs/ai/models/image-runtime.md): one PyTorch release, pinned
with every package it installs in `lock.json` (written by scripts/pytorch-lock.py), each wheel's
link, size and SHA-256 for each build, machine (system and processor) and Python, and which build
suits this machine: CUDA's or the CPU's on Linux and Windows, MPS on Apple's chips.

PyTorch's CUDA builds bring the CUDA libraries they need as packages, so nothing from NVIDIA has
to be installed but the driver. A new JIG pins a newer release, and Preferences offers Update
when the installed one isn't it."""

from __future__ import annotations

import functools
import hashlib
import json
import platform
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ... import hardware
from ...messages import Message
from .. import builds as llama

LOCK = Path(__file__).with_name("lock.json")

# The oldest driver each CUDA build runs on, by major version; CUDA 13 dropped the cards older
# than compute capability 7.5, and CUDA 12.6 doesn't run those newer than 9.0 (Blackwell).
CUDA_13_DRIVER = 580
CUDA_12_DRIVER = 560
CUDA_13_COMPUTE = (7, 5)
CUDA_12_NEWEST = (9, 0)
# PyPI's wheels for Apple's chips are built for macOS 14 and later.
MPS_MACOS = (14,)
# This Mac's macOS ("" elsewhere), read here so tests can stand in for another.
MACOS = platform.mac_ver()[0]

LABELS = {"cuda-13": "CUDA 13", "cuda-12": "CUDA 12.6", "cpu": "CPU", "mps": "MPS"}


@dataclass(frozen=True)
class Wheel:
    name: str
    url: str
    size: int
    sha256: str


@dataclass(frozen=True)
class Build:
    """One build for one processor and Python: `id` is what's saved and asked for."""

    id: str
    label: str
    wheels: tuple[Wheel, ...]

    @property
    def size(self) -> int:
        """What it downloads, in bytes."""
        return sum(w.size for w in self.wheels)

    @property
    def packages(self) -> str:
        """Which wheels it is, in short: an install saves it, so one of the same PyTorch
        release whose packages have changed since (Spandrel added) is offered Update."""
        names = "\n".join(sorted(w.name for w in self.wheels))
        return hashlib.sha256(names.encode()).hexdigest()[:16]

    def describe(self) -> dict[str, Any]:
        return {"build": self.id, "label": self.label, "size": self.size}


@functools.cache
def lock() -> dict[str, Any]:
    return json.loads(LOCK.read_text())


def release() -> str:
    """The PyTorch release JIG installs (`2.14.1`)."""
    return lock()["torch"]


def python() -> str:
    """The engine's Python, which the runtime's environment is made for (`3.12`)."""
    return f"{sys.version_info.major}.{sys.version_info.minor}"


def machine() -> tuple[str, str]:
    """This Python's system and processor (`("macos", "arm64")`): its own, since PyTorch's
    wheels load into it, so Intel's for one Rosetta runs (`llama.where`)."""
    return llama.where(native=False)


def _old_macos(where: tuple[str, str]) -> bool:
    """Whether `where` is a Mac with Apple's chip whose macOS is older than PyTorch's builds for
    it need (an Intel Mac has no build at all, and is told so)."""
    return where == ("macos", "arm64") and bool(MACOS) and llama.version(MACOS) < MPS_MACOS


def _key(where: tuple[str, str]) -> str:
    return "-".join(where)


def offered(where: tuple[str, str], version: str | None = None) -> dict[str, Build]:
    """The builds for machine `where` and Python `version` (the engine's), in the order
    Preferences offers them; empty when the lock has none for them, or the Mac's macOS is older
    than they need."""
    version = version or python()
    found: dict[str, Build] = {}
    if _old_macos(where):
        return found
    files = lock()["wheels"]
    for id, by_machine in lock()["builds"].items():
        names = by_machine.get(_key(where), {}).get(version)
        if names:
            wheels = tuple(Wheel(n, **files[n]) for n in names)
            found[id] = Build(id, LABELS[id], wheels)
    return found


def choose(
    where: tuple[str, str],
    gpus: list[dict[str, Any]],
    nvidia: dict[str, Any] | None,
    version: str | None = None,
) -> llama.Choice[Build]:
    """The build for machine `where` with its GPUs and NVIDIA's driver and cards, as llama.cpp's
    is chosen (`builds.choose`): MPS on Apple's chips; elsewhere CUDA 13 where the driver and
    every card run it, else CUDA 12.6 where the driver and every card do, else the CPU's, saying
    why."""
    builds = offered(where, version)
    if where == ("macos", "x64") and hardware.rosetta():
        return llama.Choice(
            None,
            Message(
                "This Python runs as Intel's under Rosetta, and PyTorch's build for Apple's chips "
                "needs one made for them: install JIG again with an Apple silicon Python."
            ),
        )
    if _old_macos(where):
        return llama.Choice(
            None,
            Message(
                "PyTorch's build for Apple's chips needs macOS {needs} or later, and this Mac has "
                "{version}: update macOS to make pictures.",
                needs=".".join(map(str, MPS_MACOS)),
                version=MACOS,
            ),
        )
    if not any(_key(where) in by for by in lock()["builds"].values()):
        return llama.Choice(None, Message("PyTorch has no build JIG installs for this machine."))
    if not builds:
        return llama.Choice(
            None,
            Message(
                "PyTorch has no build JIG installs for Python {version}.",
                version=version or python(),
            ),
        )
    if "mps" in builds:
        return llama.Choice(
            builds["mps"], Message("For Apple's GPU, which shares the system's memory.")
        )
    cpu_build = builds["cpu"]
    if nvidia is None:
        return llama.Choice(cpu_build, llama.without_nvidia(where[0], gpus))
    driver = nvidia["driver"]
    major = (llama.version(driver) or (0,))[0]
    card = next((g["name"] for g in gpus if g.get("vendor") == "nvidia"), "NVIDIA GPU")
    compute = [llama.version(c) for c in nvidia.get("compute") or []]
    old_card = any(c < CUDA_13_COMPUTE for c in compute)
    new_card = any(c > CUDA_12_NEWEST for c in compute)
    if major >= CUDA_13_DRIVER and not old_card:
        return llama.Choice(
            builds["cuda-13"],
            Message("For the {card}, with NVIDIA's driver {driver}.", card=card, driver=driver),
        )
    if major >= CUDA_12_DRIVER and not new_card:
        if old_card:
            why = Message(
                "The {card} is older than CUDA 13 runs on, so {build}.",
                card=card,
                build="CUDA 12.6",
            )
        else:
            why = Message(
                "CUDA 13 needs NVIDIA's driver {needs} or later, and this is {driver}, so {build}.",
                needs=CUDA_13_DRIVER,
                driver=driver,
                build="CUDA 12.6",
            )
        return llama.Choice(builds["cuda-12"], why)
    needs = CUDA_13_DRIVER if new_card else CUDA_12_DRIVER
    return llama.Choice(
        cpu_build,
        Message(
            "NVIDIA's driver {driver} is older than {needs}, which PyTorch's CUDA build for the "
            "{card} needs: update it to make pictures on the GPU. Until then they're made on the "
            "CPU, taking minutes each.",
            driver=driver,
            needs=needs,
            card=card,
        ),
    )
