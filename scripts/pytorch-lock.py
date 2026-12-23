"""Pin the PyTorch runtime's packages (docs/ai/models/image-runtime.md): for each build, machine
(system and processor) and Python the engine may run on, every wheel it installs, with its link,
size and SHA-256, written to engine/jig/runtimes/pytorch/lock.json, which the engine downloads and
checks each against. Linux's and Windows' builds come from PyTorch's index for each, a Mac's (MPS,
Apple's chips alone, macOS 14 or later) from PyPI.

Run from the repository root with uv on the PATH, when JIG moves to a newer PyTorch (change TORCH)
or its packages: python3 scripts/pytorch-lock.py. Naming machines (`macos-arm64 windows-x64`)
locks only theirs, keeping the others' as they are. A package locked already stays at its version,
so adding one changes nothing else, unless `--upgrade` is given: every package at its newest."""

import json
import os
import subprocess
import sys
import tempfile
import tomllib
import urllib.request
from pathlib import Path

TORCH = "2.14.1"
# torchvision's release built with it, from the same index as its build (Spandrel needs it).
TORCHVISION = "0.29.1"
# What the environment has beside PyTorch: the networks' code, the files' format, Spandrel for
# upscale models and face restorers (docs/ai/models/editing-images.md#upscaling), OpenCV for YuNet and putting
# faces back (docs/ai/models/editing-images.md#restoring-faces), and what llama.cpp's converter reads tokenizers
# with: SentencePiece's, with protobuf for T5's, and Mistral's own
# (docs/ai/models/converting.md).
PACKAGES = [
    "diffusers", "transformers", "safetensors", "spandrel==0.4.2",
    "opencv-python-headless==4.13.0.92", "sentencepiece", "protobuf", "mistral-common",
]  # fmt: skip
# Each build's PyTorch index and the local version naming it; a Mac's has neither.
BUILDS = {"cuda-13": "cu130", "cuda-12": "cu126", "cpu": "cpu", "mps": ""}
# Each machine as the lock names it, uv's platform for it, and its builds.
MACHINES = {
    "linux-x64": ("x86_64-manylinux_2_28", ["cuda-13", "cuda-12", "cpu"]),
    "linux-arm64": ("aarch64-manylinux_2_28", ["cuda-13", "cuda-12", "cpu"]),
    "macos-arm64": ("aarch64-apple-darwin", ["mps"]),
    "windows-x64": ("x86_64-pc-windows-msvc", ["cuda-13", "cuda-12", "cpu"]),
}
# The oldest macOS PyTorch's wheels are for.
MACOS = "14.0"
PYTHONS = ["3.12", "3.13", "3.14"]
OUT = Path("engine/jig/runtimes/pytorch/lock.json")


def held(lock: dict, build: str, machine: str, python: str) -> list[str]:
    """What `lock` has for one build, machine and Python, each package at its version
    (`name==version`), PyTorch's own aside, as they're pinned with the build."""
    names = lock.get("builds", {}).get(build, {}).get(machine, {}).get(python, [])
    pins = []
    for name in names:
        package, version = name.split("-")[:2]
        if package not in ("torch", "torchvision") and "+" not in version:
            pins.append(f"{package}=={version}")
    return pins


def compile(variant: str, platform: str, python: str, pins: list[str]) -> list[dict]:
    """The wheels uv resolves for one build on one platform and Python, the packages `pins`
    names at their versions."""
    local = f"+{variant}" if variant else ""
    torch = [f"torch=={TORCH}{local}", f"torchvision=={TORCHVISION}{local}"]
    index = ["--extra-index-url", f"https://download.pytorch.org/whl/{variant}"] if variant else []
    env = os.environ | {"UV_NO_CONFIG": "1", "MACOSX_DEPLOYMENT_TARGET": MACOS}
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "pylock.toml"
        constraints = Path(tmp) / "constraints.txt"
        constraints.write_text("\n".join(pins) + "\n")
        subprocess.run(
        [
            "uv", "pip", "compile", "-", "--quiet", "--format", "pylock.toml", "-o", str(out),
            "--python-version", python, "--python-platform", platform,
            *index, "--index-strategy", "unsafe-best-match", "-c", str(constraints),
        ],
        input="\n".join([*torch, *PACKAGES]), text=True, check=True, env=env,
        )  # fmt: skip
        packages = tomllib.loads(out.read_text())["packages"]
    wheels = []
    for p in packages:
        found = sorted(p.get("wheels") or [], key=lambda w: best(w["url"], python))
        if not found:
            sys.exit(f"{p['name']} {p['version']} has no wheel for {platform} {python}")
        wheels.append(found[0])
    return wheels


def best(url: str, python: str) -> int:
    """Where a wheel comes among a package's: one built for this Python before one for every
    version of it (abi3), before pure Python."""
    tags = url.rsplit("/", 1)[1].split("-")
    if tags[-3] == "cp" + python.replace(".", ""):
        return 0
    return 1 if tags[-2] == "abi3" else 2


def size(url: str) -> int:
    with urllib.request.urlopen(urllib.request.Request(url, method="HEAD")) as res:
        return int(res.headers["Content-Length"])


def kept(only: list[str]) -> tuple[dict[str, dict], dict[str, dict]]:
    """The lock's wheels and builds for the machines not in `only`, kept as they are."""
    if not only:
        return {}, {}
    unknown = set(only) - set(MACHINES)
    if unknown:
        sys.exit(f"There's no machine {', '.join(sorted(unknown))}: there's {', '.join(MACHINES)}")
    lock = json.loads(OUT.read_text())
    if lock["torch"] != TORCH:
        sys.exit(f"The lock is for PyTorch {lock['torch']}: lock every machine for {TORCH}")
    builds: dict[str, dict] = {}
    for build, by_machine in lock["builds"].items():
        for machine, by_python in by_machine.items():
            if machine not in only:
                builds.setdefault(build, {})[machine] = by_python
    names = {n for b in builds.values() for m in b.values() for ns in m.values() for n in ns}
    return {n: lock["wheels"][n] for n in names}, builds


def main(args: list[str]) -> None:
    upgrade = "--upgrade" in args
    only = [a for a in args if a != "--upgrade"]
    before = {} if upgrade or not OUT.exists() else json.loads(OUT.read_text())
    if before.get("torch") not in (None, TORCH):
        before = {}
    files, builds = kept(only)
    for machine, (platform, offered) in MACHINES.items():
        if only and machine not in only:
            continue
        for build in offered:
            for python in PYTHONS:
                names = []
                pins = held(before, build, machine, python)
                for w in compile(BUILDS[build], platform, python, pins):
                    name = w["url"].rsplit("/", 1)[1].replace("%2B", "+")
                    if name not in files and name in before.get("wheels", {}):
                        files[name] = before["wheels"][name]
                    if name not in files:
                        files[name] = {
                            "url": w["url"],
                            "size": w.get("size") or size(w["url"]),
                            "sha256": w["hashes"]["sha256"],
                        }
                    names.append(name)
                builds.setdefault(build, {}).setdefault(machine, {})[python] = sorted(names)
                print(build, machine, python, len(names), "wheels")
    # Each build's machines in MACHINES' order, whichever were kept.
    order = list(MACHINES)
    builds = {
        b: dict(sorted(builds[b].items(), key=lambda m: order.index(m[0])))
        for b in BUILDS
        if b in builds
    }
    lock = {"torch": TORCH, "wheels": dict(sorted(files.items())), "builds": builds}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(lock, indent=1) + "\n")
    print("Wrote", OUT, f"({len(files)} wheels)")


if __name__ == "__main__":
    main(sys.argv[1:])
