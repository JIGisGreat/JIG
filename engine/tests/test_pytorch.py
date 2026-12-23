"""The PyTorch runtime (docs/ai/models/image-runtime.md): the build that suits a machine, the
lock it installs, and installing one (each wheel checked, then uv). Its worker's parts are in
test_image_parts.py."""

from __future__ import annotations

import ast
import asyncio
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import httpx2 as httpx
import pytest
from test_operations import client, one

from jig import hardware, web
from jig.runtimes import pytorch
from jig.runtimes.install import InstallError
from jig.runtimes.pytorch import builds
from jig.runtimes.pytorch import install as installing

NVIDIA = [{"name": "RTX 4090", "vendor": "nvidia", "total": 24 << 30}]
LINUX, MAC, WINDOWS = ("linux", "x64"), ("macos", "arm64"), ("windows", "x64")

# ── Choosing a build ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("gpus", "nvidia", "build", "why"),
    [
        (NVIDIA, {"driver": "580.95.05", "compute": ["8.9"]}, "cuda-13", "RTX 4090"),
        (NVIDIA, {"driver": "570.86", "compute": ["8.9"]}, "cuda-12", "needs NVIDIA's driver 580"),
        (NVIDIA, {"driver": "590.1", "compute": ["6.1"]}, "cuda-12", "older than CUDA 13"),
        # CUDA 12.6 doesn't run Blackwell's cards, so they wait for a newer driver.
        (NVIDIA, {"driver": "570.86", "compute": ["12.0"]}, "cpu", "older than 580"),
        (NVIDIA, {"driver": "550.54", "compute": ["8.9"]}, "cpu", "older than 560"),
        ([], None, "cpu", "No NVIDIA GPU"),
    ],
)
@pytest.mark.parametrize("where", [LINUX, WINDOWS])
def test_the_build_suits_the_driver_and_the_card(gpus, nvidia, build, why, where):
    chosen = builds.choose(where, gpus, nvidia, "3.12")
    assert chosen.build is not None and chosen.build.id == build
    assert why in str(chosen.why)
    # Passing the GPU through to Docker is Linux's alone.
    assert ("Docker" in str(chosen.why)) == (where == LINUX and nvidia is None)


def test_a_mac_with_apples_chip_runs_on_its_gpu_and_an_intel_mac_has_none():
    chosen = builds.choose(MAC, [{"name": "Apple M4", "vendor": "apple", "unified": True}], None)
    assert chosen.build is not None and chosen.build.id == "mps"
    assert "shares the system's memory" in str(chosen.why)
    [torch] = [w for w in chosen.build.wheels if w.name.startswith("torch-")]
    assert torch.name.endswith("macosx_14_0_arm64.whl")
    intel = builds.choose(("macos", "x64"), [], None)
    assert intel.build is None and "no build JIG installs for this machine" in str(intel.why)
    assert builds.offered(("macos", "x64")) == {} and builds.offered(("windows", "arm64")) == {}


def test_macos_13_isnt_offered_the_build_whose_wheels_need_14(monkeypatch):
    apple = [{"name": "Apple M1", "vendor": "apple", "unified": True}]
    monkeypatch.setattr(builds, "MACOS", "13.6.1")
    chosen = builds.choose(MAC, apple, None)
    assert chosen.build is None and "needs macOS 14 or later" in str(chosen.why)
    assert "13.6.1" in str(chosen.why) and builds.offered(MAC) == {}
    monkeypatch.setattr(builds, "MACOS", "14.0")
    assert builds.choose(MAC, apple, None).build is not None
    monkeypatch.setattr(builds, "MACOS", "13.6.1")
    intel = builds.choose(("macos", "x64"), [], None)
    assert "no build JIG installs for this machine" in str(intel.why)


def test_a_python_the_lock_has_no_build_for_has_none():
    chosen = builds.choose(LINUX, NVIDIA, {"driver": "580.1", "compute": ["8.9"]}, "3.9")
    assert chosen.build is None and "Python 3.9" in str(chosen.why)


def test_every_build_installs_the_pinned_release_and_each_wheel_is_checked():
    lock = builds.lock()
    platforms = {"linux": "manylinux", "macos": "macosx", "windows": "win_amd64"}
    tags_of = {"linux": {"linux", "manylinux1", "manylinux2010", "manylinux2014", "manylinux"},
                   "macos": {"macosx"}, "windows": {"win"}}  # fmt: skip
    for id, by_machine in lock["builds"].items():
        for machine, by_python in by_machine.items():
            system, cpu = machine.split("-")
            for python, names in by_python.items():
                b = builds.offered((system, cpu), python)[id]
                [torch] = [w for w in b.wheels if w.name.startswith("torch-")]
                # A Mac's comes from PyPI, with no local version naming its build.
                local = "-" if id == "mps" else "+"
                assert torch.name.startswith(f"torch-{builds.release()}{local}")
                assert f"-cp{python.replace('.', '')}-" in torch.name
                assert platforms[system] in torch.name
                # Every wheel is for any system or this one.
                tags = {w.name.removesuffix(".whl").rsplit("-", 1)[1] for w in b.wheels}
                assert {t.split("_")[0] for t in tags} <= {"any", *tags_of[system]}
                assert {"diffusers", "transformers", "safetensors"} <= {
                    w.name.split("-")[0] for w in b.wheels
                }
                assert all(len(w.sha256) == 64 and w.size > 0 for w in b.wheels)
                assert len(names) == len(b.wheels)


# ── Installing ───────────────────────────────────────────────────────────────


def serve(monkeypatch, wheels: dict[str, bytes], served: dict[str, bytes] | None = None) -> Any:
    """A build of `wheels` (name to bytes) for this machine, served as PyPI would (`served`
    instead, for a download that isn't what the lock names), and uv and Python as recorded
    calls that make the environment."""
    made = builds.Build(
        "cpu",
        "CPU",
        tuple(
            builds.Wheel(n, f"https://files.example/{n}", len(d), hashlib.sha256(d).hexdigest())
            for n, d in wheels.items()
        ),
    )
    monkeypatch.setattr(builds, "machine", lambda: LINUX)
    monkeypatch.setattr(builds, "offered", lambda where, version=None: {"cpu": made})
    monkeypatch.setattr(installing.shutil, "which", lambda _: "/bin/uv")
    content = served or wheels

    def handle(request: httpx.Request) -> httpx.Response:
        name = request.url.path.rsplit("/", 1)[-1]
        return (
            httpx.Response(200, content=content[name]) if name in content else httpx.Response(404)
        )

    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(handle))
    ran: list[tuple[str, ...]] = []

    async def run(*args: str, timeout: float | None = None) -> None:
        ran.append(args)
        if args[1] == "venv":
            python = installing.environment_python(Path(args[-1]))
            python.parent.mkdir(parents=True)
            python.write_text("")
        elif args[1] == "pip":
            assert all(Path(a).is_file() for a in args if a.endswith(".whl"))

    monkeypatch.setattr(installing, "_run", run)
    return ran


WHEELS = {"torch-1-cp312-cp312-x.whl": b"torch", "safetensors-1-py3-none-any.whl": b"safe"}


def test_installing_downloads_checks_and_installs_with_uv_offline(tmp_path, monkeypatch):
    ran = serve(monkeypatch, WHEELS)
    r = pytorch.PyTorch(tmp_path / "pytorch", tmp_path / "models", lambda: {})
    steps: list[str] = []
    info = asyncio.run(r.install(r.build(hardware.reading()), lambda step, *_: steps.append(step)))
    assert info["variant"] == "cpu" and info["build"] == builds.release()
    assert info["python"] == builds.python() and r.installed() == info
    assert steps[0] == "download" and steps[-1] == "unpack"
    venv, pip, check = ran
    assert venv[1:3] == ("venv", "--quiet") and sys.executable in venv
    assert "--offline" in pip and "--no-index" in pip and "--no-deps" in pip
    assert check[1:] == ("-I", "-c", "import torch, safetensors, spandrel, cv2")
    # Nothing's left beside it: the wheels and the work folder are gone.
    assert sorted(p.name for p in tmp_path.iterdir()) == ["pytorch"]
    assert not (tmp_path / "pytorch/wheels").exists()


def test_on_windows_the_environments_python_is_in_scripts(tmp_path, monkeypatch):
    ran = serve(monkeypatch, WHEELS)
    monkeypatch.setattr(builds, "machine", lambda: WINDOWS)
    r = pytorch.PyTorch(tmp_path / "pytorch", tmp_path / "models", lambda: {})
    asyncio.run(r.install(r.build(hardware.reading()), lambda *_: None))
    assert r.installed() is not None
    assert (tmp_path / "pytorch/Scripts/python.exe").is_file()
    # The check that PyTorch imports ran with it.
    assert ran[-1][0].endswith("Scripts/python.exe") or ran[-1][0].endswith("Scripts\\python.exe")


def test_a_wheel_that_isnt_what_the_lock_names_isnt_installed(tmp_path, monkeypatch):
    serve(monkeypatch, WHEELS, {**WHEELS, "torch-1-cp312-cp312-x.whl": b"tampered"})
    r = pytorch.PyTorch(tmp_path / "pytorch", tmp_path / "models", lambda: {})
    with pytest.raises(InstallError, match="isn't what JIG's lock names"):
        asyncio.run(r.install(r.build(hardware.reading()), lambda *_: None))
    assert r.installed() is None and "checksum" in str(r.error or "")
    assert list(tmp_path.iterdir()) == []


def test_without_uv_it_says_so(tmp_path, monkeypatch):
    serve(monkeypatch, WHEELS)
    monkeypatch.setattr(installing.shutil, "which", lambda _: None)
    r = pytorch.PyTorch(tmp_path / "pytorch", tmp_path / "models", lambda: {})
    with pytest.raises(InstallError, match="needs uv"):
        asyncio.run(r.install(r.build(hardware.reading()), lambda *_: None))


def test_an_update_is_offered_for_another_release_python_or_packages(tmp_path, monkeypatch):
    serve(monkeypatch, WHEELS)
    r = pytorch.PyTorch(tmp_path / "pytorch", tmp_path / "models", lambda: {})
    asyncio.run(r.install(r.build(hardware.reading()), lambda *_: None))
    assert r.status(hardware.reading())["update"] is False
    path = tmp_path / "pytorch/runtime.json"
    info = json.loads(path.read_text())
    path.write_text(json.dumps({**info, "python": "3.11"}))
    assert r.status(hardware.reading())["update"] is True
    # The same release with other packages pinned since (Spandrel added), or installed before
    # its packages were kept.
    path.write_text(json.dumps({**info, "packages": "0123456789abcdef"}))
    assert r.status(hardware.reading())["update"] is True
    path.write_text(json.dumps({k: v for k, v in info.items() if k != "packages"}))
    assert r.status(hardware.reading())["update"] is True


def test_both_runtimes_are_listed_and_installed_by_name(tmp_path, monkeypatch):
    serve(monkeypatch, WHEELS)
    with client(tmp_path) as c:
        listed = {r["id"]: r for r in c.get("/api/runtimes").json()["runtimes"]}
        assert sorted(listed) == ["chromium", "llama.cpp", "pytorch"]
        assert listed["pytorch"]["label"] == "PyTorch" and listed["pytorch"]["installed"] is None
        started = c.post("/api/runtimes/pytorch/install", json={}).json()
        assert started["id"] == "pytorch" and started["installing"]["build"] == "cpu"
        for _ in range(100):
            if c.get("/api/runtimes").json()["runtimes"][1]["installed"]:
                break
            asyncio.run(asyncio.sleep(0.05))
        assert c.delete("/api/runtimes/pytorch").json()["variant"] == "cpu"
        assert c.delete("/api/runtimes/pytorch").status_code == 404
        # The nodes name the runtime.
        assert one(c, "ai.runtimes", {}, "pytorch", "bool")["outputs"]["r"] is False


def test_the_worker_starts_on_an_install_from_before_0_5():
    """Spandrel, OpenCV and torchvision came with 0.5's lock, so nothing the worker imports as
    it starts imports them; each is imported when first used (`networks.needs`), and an install
    from before still makes pictures until it's updated."""
    folder = Path(pytorch.__file__).parent
    newer = {"spandrel", "cv2", "torchvision"}
    for path in [folder / "serve.py", *(folder / "serving").glob("*.py")]:
        for statement in ast.parse(path.read_text()).body:
            if isinstance(statement, ast.Import):
                names = [a.name for a in statement.names]
            elif isinstance(statement, ast.ImportFrom):
                names = [statement.module or ""]
            else:
                continue
            assert not {n.split(".")[0] for n in names} & newer, (path.name, names)


ALONE = [
    "jig.runtimes.pytorch",
    "jig.runtimes.pytorch.schedulers",
    "jig.providers",
    "jig.providers.jig",
]


@pytest.mark.parametrize("module", ALONE)
def test_the_runtimes_modules_import_alone(module):
    """Each imports first in a fresh process: the runtime reads `providers.memory`, whose package
    imports JIG's provider, which takes `is_part` from `files.py` and `PyTorch` only as a type,
    so neither waits on the other half made (H120)."""
    done = subprocess.run([sys.executable, "-I", "-c", f"import {module}"], capture_output=True)
    assert done.returncode == 0, done.stderr.decode()
