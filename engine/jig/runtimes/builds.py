"""llama.cpp's builds that JIG installs (docs/ai/models/runtime.md#installed-from-preferences): one
release, pinned so every install runs what JIG was tried with, each archive checked against its
SHA-256, and which build suits this machine: Linux's, macOS's and Windows'.

llama.cpp releases several times a day, so a new JIG pins a newer one, and Preferences offers
Update when the installed build isn't it. The CUDA builds come with a second archive, the CUDA
runtime they need, so nothing from NVIDIA has to be installed but the driver.

What the build loads and converts is in `architectures.py`. Every build comes with the release's
source too, for its converter (`converter.py`), which makes a GGUF file of a model in
safetensors."""

from __future__ import annotations

import platform
import sys
from dataclasses import dataclass
from typing import Any

from .. import hardware
from ..messages import Message

BUILD = "b12445"
RELEASES = "https://github.com/ggml-org/llama.cpp/releases/download"


# The oldest card CUDA 13 runs on (it dropped Maxwell, Pascal and Volta); each CUDA build says
# the oldest driver it runs on, by major version.
CUDA_13_COMPUTE = (7, 5)
# The system, read here so tests can stand in for another.
PLATFORM = sys.platform


@dataclass(frozen=True)
class Archive:
    name: str
    size: int
    sha256: str
    link: str = ""  # where it's from when it isn't one of the release's files

    @property
    def url(self) -> str:
        return self.link or f"{RELEASES}/{BUILD}/{self.name}"


# The release's source, GitHub's archive of its tag, for the converter's scripts in it.
SOURCE = Archive(
    f"llama.cpp-{BUILD}.tar.gz",
    39143910,
    "bfbc1c398f74b51c5a2e5d7ade6e73a5063e15267e2503b202c28c22a84124ee",
    f"https://codeload.github.com/ggml-org/llama.cpp/tar.gz/refs/tags/{BUILD}",
)


@dataclass(frozen=True)
class Build:
    """One build for one system and processor: `id` is what's saved and asked for (`cuda-13`,
    `metal`, `cpu`); a CUDA build's `driver` is the oldest NVIDIA driver it runs on."""

    id: str
    label: str
    archives: tuple[Archive, ...]
    driver: int = 0

    @property
    def downloads(self) -> tuple[Archive, ...]:
        """Its archives and the release's source."""
        return (*self.archives, SOURCE)

    @property
    def size(self) -> int:
        """What it downloads, in bytes."""
        return sum(a.size for a in self.downloads)

    def describe(self) -> dict[str, Any]:
        return {"build": self.id, "label": self.label, "size": self.size}


def _archive(name: str, size: int, sha256: str) -> Archive:
    return Archive(name.replace("{b}", BUILD), size, sha256)


# By system and processor, then build, in the order Preferences offers them.
BUILDS: dict[tuple[str, str], dict[str, Build]] = {
    ("linux", "x64"): {
        "cuda-13": Build(
            "cuda-13",
            "CUDA 13",
            (
                _archive(
                    "llama-{b}-bin-ubuntu-cuda-13.5-x64.tar.gz",
                    202483232,
                    "cd48ba9e49dafb6005d145e2c1f34523f9fdf14ea7e22457c9bb558dfe428bf6",
                ),
                _archive(
                    "cudart-llama-{b}-bin-ubuntu-cuda-13.5-x64.tar.gz",
                    444078634,
                    "6762ab1e52f43028f1609ce97f358a749c52557124987ab3e304845d97183576",
                ),
            ),
            580,
        ),
        "cuda-12": Build(
            "cuda-12",
            "CUDA 12.8",
            (
                _archive(
                    "llama-{b}-bin-ubuntu-cuda-12.8-x64.tar.gz",
                    200104703,
                    "d096b36bca02941f65423989638bf1049c6a5abf9eebb05d8ac3350643a647f0",
                ),
                _archive(
                    "cudart-llama-{b}-bin-ubuntu-cuda-12.8-x64.tar.gz",
                    594376097,
                    "5e970da7e160df0e5e794b6bb37a51be7863200f6da2d8c607739006bcc5688b",
                ),
            ),
            570,
        ),
        "cpu": Build(
            "cpu",
            "CPU",
            (
                _archive(
                    "llama-{b}-bin-ubuntu-x64.tar.gz",
                    23465441,
                    "69571f7dd2e156a4aa2c985636956cfef11a725e49610d57bdf2809287ef04da",
                ),
            ),
        ),
    },
    ("linux", "arm64"): {
        "cuda-13": Build(
            "cuda-13",
            "CUDA 13",
            (
                _archive(
                    "llama-{b}-bin-ubuntu-cuda-13.5-arm64.tar.gz",
                    197533256,
                    "9db4e7c57c269bfdccc8bfc2bd003ec87ba41e374164e24919b71509a5db9c3d",
                ),
                _archive(
                    "cudart-llama-{b}-bin-ubuntu-cuda-13.5-arm64.tar.gz",
                    559873239,
                    "22092613c2a790e52dca2b2f4aa62e280c0049000fdf645b158df8d00243d59d",
                ),
            ),
            580,
        ),
        "cpu": Build(
            "cpu",
            "CPU",
            (
                _archive(
                    "llama-{b}-bin-ubuntu-arm64.tar.gz",
                    19096263,
                    "85b7369627e8af1d86cfb5ab14a192eaa4bec09c5063df9433a1f07af38b74d4",
                ),
            ),
        ),
    },
    ("macos", "arm64"): {
        "metal": Build(
            "metal",
            "Metal",
            (
                _archive(
                    "llama-{b}-bin-macos-arm64.tar.gz",
                    17011789,
                    "44a097f66c5ceadb3eb1b3eccd54c331cf1fa3d93cbb246eda583b1fe0980540",
                ),
            ),
        ),
    },
    ("macos", "x64"): {
        "cpu": Build(
            "cpu",
            "CPU",
            (
                _archive(
                    "llama-{b}-bin-macos-x64.tar.gz",
                    12768822,
                    "3dad217d237c631021eef83d47bff166c2bec2c3f3822543651ea8abd5e119f7",
                ),
            ),
        ),
    },
    # Windows' archives are zips, their files at the top, and its runtimes' aren't named by
    # the release.
    ("windows", "x64"): {
        "cuda-13": Build(
            "cuda-13",
            "CUDA 13",
            (
                _archive(
                    "llama-{b}-bin-win-cuda-13.5-x64.zip",
                    203533806,
                    "efe2d939d4c421a17b67c8e00e3fcd41c54c1e1c4a84a60d4a4f1c8f141f4116",
                ),
                _archive(
                    "cudart-llama-bin-win-cuda-13.5-x64.zip",
                    426314199,
                    "c2bf4cc202bfbaaa7a0b75f5082457c3811326947bb216059b72839d844e9cba",
                ),
            ),
            580,
        ),
        "cuda-12": Build(
            "cuda-12",
            "CUDA 12.4",
            (
                _archive(
                    "llama-{b}-bin-win-cuda-12.4-x64.zip",
                    320119361,
                    "f9fed2ff62227c70130a227e035fdd58a727aba44b5e4811e527d08ab04149c0",
                ),
                _archive(
                    "cudart-llama-bin-win-cuda-12.4-x64.zip",
                    391443627,
                    "8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6",
                ),
            ),
            551,
        ),
        "cpu": Build(
            "cpu",
            "CPU",
            (
                _archive(
                    "llama-{b}-bin-win-cpu-x64.zip",
                    25219081,
                    "2a224215f248cd32eab5f79a0478ed36492dfeb0c05ac85a82884d6afb386ffc",
                ),
            ),
        ),
    },
    ("windows", "arm64"): {
        "cpu": Build(
            "cpu",
            "CPU",
            (
                _archive(
                    "llama-{b}-bin-win-cpu-arm64.zip",
                    13562490,
                    "06760f53baa61ab74f466b02eb4250653cbf8defc0e3ad6d8ac36df4992337e8",
                ),
            ),
        ),
    },
}

PROCESSORS = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}


def system() -> str:
    """This machine's system as the builds name it: `linux`, `macos` or `windows`."""
    if PLATFORM.startswith("linux"):
        return "linux"
    return {"darwin": "macos", "win32": "windows"}.get(PLATFORM, PLATFORM)


def processor(native: bool = True) -> str | None:
    """This machine's processor as the builds name it, `x64` or `arm64`; None for another. A
    Python Rosetta runs as Intel's on Apple's chips (`hardware.rosetta`) has the chips' own, for
    the programs it starts, which run natively; with `native` False, its own, for the packages it
    loads (PyTorch's)."""
    found = platform.machine().lower()
    if native and system() == "macos" and found == "x86_64" and hardware.rosetta():
        found = "arm64"
    return PROCESSORS.get(found)


def where(native: bool = True) -> tuple[str, str]:
    """This machine's system and processor (`("macos", "arm64")`), the processor "" when it's
    another: what JIG's downloads, llama.cpp's, PyTorch's and SurrealDB's, are chosen by."""
    return system(), processor(native) or ""


def machine() -> tuple[str, str] | None:
    """This machine's system and processor, None where JIG has no build of llama.cpp for them."""
    found = where()
    return found if found in BUILDS else None


def server() -> str:
    """The name of llama.cpp's server program on this system."""
    return "llama-server.exe" if system() == "windows" else "llama-server"


def quantizer() -> str:
    """The name of its `llama-quantize` on this system, which converting quantizes with
    (docs/ai/models/converting.md)."""
    return "llama-quantize.exe" if system() == "windows" else "llama-quantize"


@dataclass(frozen=True)
class Choice[B]:
    """The build that suits this machine, and why in words; `build` None when none does. PyTorch's
    builds are chosen as llama.cpp's are (`runtimes/pytorch/builds.py`)."""

    build: B | None
    why: Message


def version(text: str) -> tuple[int, ...]:
    parts = []
    for p in text.split("."):
        if not p.isdigit():
            break
        parts.append(int(p))
    return tuple(parts)


def without_nvidia(system: str, gpus: list[dict[str, Any]]) -> Message:
    """Why a machine with no NVIDIA card runs models on the CPU, on `system`."""
    if any(g.get("vendor") == "amd" for g in gpus):
        return Message("AMD's GPUs come later: until then models run on the CPU, more slowly.")
    if system == "linux":
        return Message(
            "No NVIDIA GPU found, so models run on the CPU, more slowly. In Docker the GPU is "
            "passed through to the container (see the setup guide)."
        )
    return Message("No NVIDIA GPU found, so models run on the CPU, more slowly.")


def choose(
    where: tuple[str, str] | None, gpus: list[dict[str, Any]], nvidia: dict[str, Any] | None
) -> Choice[Build]:
    """The build for a machine with system and processor `where` (`machine()`), its GPUs
    (`hardware.gpus`) and NVIDIA's driver and cards (`hardware.nvidia`), saying why: on a Mac,
    Metal on Apple's chips and the CPU on Intel's; elsewhere CUDA 13 where the driver and every
    card run it, else CUDA 12 where the driver does, else the CPU's."""
    if where is None:
        return Choice(None, Message("llama.cpp has no build JIG installs for this machine."))
    builds = BUILDS[where]
    if where[0] == "macos":
        if "metal" in builds:
            return Choice(
                builds["metal"], Message("For Apple's GPU, which shares the system's memory.")
            )
        return Choice(
            builds["cpu"],
            Message("llama.cpp doesn't use an Intel Mac's GPU, so models run on the CPU."),
        )
    cpu_build = builds["cpu"]
    if nvidia is None:
        return Choice(cpu_build, without_nvidia(where[0], gpus))
    driver = nvidia["driver"]
    major = (version(driver) or (0,))[0]
    card = next((g["name"] for g in gpus if g.get("vendor") == "nvidia"), "NVIDIA GPU")
    old_card = any(version(c) < CUDA_13_COMPUTE for c in nvidia.get("compute") or [])
    cuda_13, cuda_12 = builds.get("cuda-13"), builds.get("cuda-12")
    if cuda_13 and major >= cuda_13.driver and not old_card:
        return Choice(
            cuda_13,
            Message("For the {card}, with NVIDIA's driver {driver}.", card=card, driver=driver),
        )
    if cuda_12 and major >= cuda_12.driver:
        if old_card or cuda_13 is None:
            why = Message(
                "The {card} is older than CUDA 13 runs on, so {build}.",
                card=card,
                build=cuda_12.label,
            )
        else:
            why = Message(
                "CUDA 13 needs NVIDIA's driver {needs} or later, and this is {driver}, so {build}.",
                needs=cuda_13.driver,
                driver=driver,
                build=cuda_12.label,
            )
        return Choice(cuda_12, why)
    oldest = cuda_12 or cuda_13
    if oldest is None:
        return Choice(
            cpu_build, Message("llama.cpp has no CUDA build for this machine's processor.")
        )
    return Choice(
        cpu_build,
        Message(
            "NVIDIA's driver {driver} is older than {needs}, which llama.cpp's CUDA build needs: "
            "update it to run models on the GPU. Until then they run on the CPU, more slowly.",
            driver=driver,
            needs=oldest.driver,
        ),
    )
