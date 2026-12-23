"""JIG's own runtime (docs/ai/models/runtime.md): the build that suits a machine, and
installing one (checked, unpacked, moved into place). Its workers are `test_workers.py`'s."""

from __future__ import annotations

import asyncio
import errno
import hashlib
import io
import sys
import tarfile
import zipfile

import httpx2 as httpx
import pytest
from helpers import make_ops
from test_operations import client

from jig import hardware, web
from jig.runtimes import architectures, builds

NVIDIA = [{"name": "RTX 4090", "vendor": "nvidia", "total": 24 << 30}]
LINUX, WINDOWS = ("linux", "x64"), ("windows", "x64")

# ── Choosing a build ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("where", "gpus", "nvidia", "build", "why"),
    [
        (LINUX, NVIDIA, {"driver": "580.95.05", "compute": ["8.9"]}, "cuda-13", "RTX 4090"),
        (LINUX, NVIDIA, {"driver": "570.86", "compute": ["8.9"]}, "cuda-12", "driver 580 or"),
        (LINUX, NVIDIA, {"driver": "590.1", "compute": ["6.1"]}, "cuda-12", "older than CUDA 13"),
        (LINUX, NVIDIA, {"driver": "550.54", "compute": ["8.9"]}, "cpu", "older than 570"),
        (("linux", "arm64"), NVIDIA, {"driver": "575.1", "compute": ["8.7"]}, "cpu", "than 580"),
        (("linux", "arm64"), NVIDIA, {"driver": "580.1", "compute": ["8.7"]}, "cuda-13", "4090"),
        (LINUX, [{"name": "RX 7900", "vendor": "amd"}], None, "cpu", "AMD"),
        (LINUX, [], None, "cpu", "In Docker"),
        (("macos", "arm64"), [], None, "metal", "Apple's GPU"),
        (("macos", "x64"), [], None, "cpu", "Intel Mac"),
        (WINDOWS, NVIDIA, {"driver": "581.57", "compute": ["8.9"]}, "cuda-13", "RTX 4090"),
        (WINDOWS, NVIDIA, {"driver": "566.36", "compute": ["8.9"]}, "cuda-12", "so CUDA 12.4"),
        (WINDOWS, NVIDIA, {"driver": "537.58", "compute": ["8.9"]}, "cpu", "older than 551"),
        (("windows", "arm64"), NVIDIA, {"driver": "581.5", "compute": ["8.9"]}, "cpu", "no CUDA"),
    ],
)
def test_the_build_suits_the_system_the_driver_and_the_card(where, gpus, nvidia, build, why):
    chosen = builds.choose(where, gpus, nvidia)
    assert chosen.build is not None and chosen.build.id == build
    assert why in str(chosen.why)
    assert "Docker" not in str(chosen.why) or where == LINUX


def test_a_machine_without_a_build_has_none():
    chosen = builds.choose(None, NVIDIA, {"driver": "580.1", "compute": ["8.9"]})
    assert chosen.build is None and "no build" in str(chosen.why)


def test_each_system_has_its_builds_and_its_server(monkeypatch):
    monkeypatch.setattr(builds.platform, "machine", lambda: "AMD64")
    for platform, where, server in (
        ("linux", LINUX, "llama-server"),
        ("darwin", ("macos", "x64"), "llama-server"),
        ("win32", WINDOWS, "llama-server.exe"),
        ("freebsd14", None, "llama-server"),
    ):
        monkeypatch.setattr(builds, "PLATFORM", platform)
        assert (builds.machine(), builds.server()) == (where, server), platform


def test_the_tests_never_read_the_gpu(tmp_path, monkeypatch):
    """conftest's `no_gpu`: a runtime's status and choice run no `nvidia-smi` (engine/CLAUDE.md)."""

    def ran(*args, **kwargs):
        raise AssertionError(f"ran {args}")

    monkeypatch.setattr(hardware, "NVIDIA_SMI", "sh")  # found, even on a machine without one
    monkeypatch.setattr(hardware.subprocess, "run", ran)
    hardware.forget()
    [status] = make_ops(tmp_path).runtimes()[:1]
    assert status["gpus"] == [] and status["driver"] is None


def test_every_archive_is_the_pinned_builds():
    for by_cpu in builds.BUILDS.values():
        for b in by_cpu.values():
            for a in b.archives:
                # Windows' CUDA runtimes alone aren't named by the release.
                named = builds.BUILD in a.name or a.name.startswith("cudart-llama-bin-win-")
                assert named and len(a.sha256) == 64
                assert a.url.endswith(f"/{builds.BUILD}/{a.name}")


def test_the_architectures_are_the_pinned_builds():
    """Pinning another build means listing its architectures again
    (scripts/llama-architectures.py), the converter's too, and its source's checksum."""
    assert architectures.LOADED_BUILD == builds.BUILD == architectures.CONVERTED_BUILD
    assert {"llama", "qwen3", "lfm3"} <= architectures.ARCHITECTURES
    assert builds.SOURCE.url.endswith(f"/{builds.BUILD}") and len(builds.SOURCE.sha256) == 64
    assert builds.BUILD in builds.SOURCE.name


# ── Installing ───────────────────────────────────────────────────────────────


def archive(
    top: str, files: dict[str, tuple[bytes, int]], links: dict[str, str] | None = None
) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name, (data, mode) in files.items():
            info = tarfile.TarInfo(f"{top}/{name}" if top else name)
            info.size, info.mode = len(data), mode
            tar.addfile(info, io.BytesIO(data))
        for name, to in (links or {}).items():
            info = tarfile.TarInfo(f"{top}/{name}")
            info.type, info.linkname = tarfile.SYMTYPE, to
            tar.addfile(info)
    return out.getvalue()


def source(files: dict[str, bytes] | None = None) -> bytes:
    """A release's source archive, its files in its one folder at the top."""
    if files is None:
        files = {
            "convert_hf_to_gguf.py": b"import conversion\n",
            "convert_lora_to_gguf.py": b"",
            "conversion/__init__.py": b"",
            "gguf-py/gguf/__init__.py": b"",
            "LICENSE": b"MIT",
            "src/llama.cpp": b"int main() {}",
            "tools/server/server.cpp": b"",
        }
    return archive("llama.cpp-b1", {n: (d, 0o644) for n, d in files.items()})


def serve(monkeypatch, parts: dict[str, bytes], code: bytes | None = None) -> builds.Build:
    """A build of `parts` (archive name to bytes) for this machine, served as GitHub would, with
    the source archive `code` (`source()`'s if not given)."""
    code = source() if code is None else code
    monkeypatch.setattr(
        builds,
        "SOURCE",
        builds.Archive(
            "source.tar.gz",
            len(code),
            hashlib.sha256(code).hexdigest(),
            "https://codeload.github.com/tags/source.tar.gz",
        ),
    )
    parts["source.tar.gz"] = code  # in place, so a test can change what's served
    made = builds.Build(
        "cpu",
        "CPU",
        tuple(
            builds.Archive(n, len(d), hashlib.sha256(d).hexdigest())
            for n, d in parts.items()
            if n != "source.tar.gz"
        ),
    )
    monkeypatch.setattr(builds, "machine", lambda: LINUX)
    monkeypatch.setattr(builds, "BUILDS", {LINUX: {"cpu": made}})

    def handle(request: httpx.Request) -> httpx.Response:
        name = request.url.path.rsplit("/", 1)[-1]
        return httpx.Response(200, content=parts[name]) if name in parts else httpx.Response(404)

    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(handle))
    return made


def llama(server: bytes = b"#!/bin/sh\n") -> dict[str, bytes]:
    return {
        "llama.tar.gz": archive(
            "llama-b1",
            {"llama-server": (server, 0o755), "libllama.so.0.7.0": (b"lib", 0o755)},
            {"libllama.so.0": "libllama.so.0.7.0"},
        ),
        "cudart.tar.gz": archive("cudart-llama-b1", {"libcudart.so.13": (b"cuda", 0o644)}),
    }


def test_installing_downloads_checks_and_unpacks_into_one_folder(tmp_path, monkeypatch):
    serve(monkeypatch, llama())
    ops = make_ops(tmp_path)
    seen: list[dict] = []
    ops.listeners.add(seen.append)
    info = asyncio.run(ops.install_runtime())
    folder = tmp_path / "data/runtimes/llama.cpp"
    assert info["variant"] == "cpu" and info["build"] == builds.BUILD
    assert sorted(p.name for p in folder.iterdir()) == [
        "convert",
        "libcudart.so.13",
        "libllama.so.0",
        "libllama.so.0.7.0",
        "llama-server",
        "runtime.json",
    ]
    assert (folder / "llama-server").stat().st_mode & 0o100
    assert (folder / "libllama.so.0").resolve() == folder / "libllama.so.0.7.0"
    assert ops.runtimes()[0]["installed"]["label"] == "CPU"
    # Its progress is announced, then that it's done.
    steps = [e["progress"]["step"] for e in seen if "progress" in e]
    assert steps[0] == "download" and "unpack" in steps
    assert seen[-1] == {"type": "changed", "what": "runtimes"}
    # Nothing's left beside it.
    assert [p.name for p in folder.parent.iterdir()] == ["llama.cpp"]


def test_an_install_reads_the_gpus_off_the_event_loop(tmp_path, monkeypatch):
    """Reading them can run `nvidia-smi`, which would hold up everything else on the loop."""
    serve(monkeypatch, llama())
    on_loop: list[bool] = []

    def gpus() -> list:
        try:
            asyncio.get_running_loop()
            on_loop.append(True)
        except RuntimeError:
            on_loop.append(False)
        return []

    monkeypatch.setattr(hardware, "gpus", gpus)
    asyncio.run(make_ops(tmp_path).install_runtime())
    assert on_loop and not any(on_loop)


def test_an_installs_downloads_are_written_off_the_event_loop(tmp_path, monkeypatch):
    """Each piece is written and hashed in a thread (H123)."""
    from helpers import written_on_loop

    serve(monkeypatch, llama())
    on_loop = written_on_loop(monkeypatch)
    asyncio.run(make_ops(tmp_path).install_runtime())
    assert on_loop and not any(on_loop)


def test_an_archive_that_isnt_what_was_released_isnt_installed(tmp_path, monkeypatch):
    parts = llama()
    serve(monkeypatch, parts)
    ops = make_ops(tmp_path)
    asyncio.run(ops.install_runtime())
    # The same name, other bytes: the old install stays as it was.
    parts["cudart.tar.gz"] = archive("cudart-llama-b1", {"libcudart.so.13": (b"evil", 0o644)})
    from jig.operations import Unavailable

    with pytest.raises(Unavailable, match="checksum"):
        asyncio.run(ops.install_runtime())
    folder = tmp_path / "data/runtimes/llama.cpp"
    assert (folder / "libcudart.so.13").read_bytes() == b"cuda"
    assert "checksum" in ops.runtimes()[0]["error"]
    assert [p.name for p in folder.parent.iterdir()] == ["llama.cpp"]


def test_a_disk_error_while_installing_is_said(tmp_path, monkeypatch):
    serve(monkeypatch, llama())
    ops = make_ops(tmp_path)

    def full(*_):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(sys.modules["jig.runtimes.install"], "_unpack", full)
    from jig.operations import Unavailable

    with pytest.raises(Unavailable, match="No space left"):
        asyncio.run(ops.install_runtime())
    assert ops.runtimes()[0]["error"] == "Couldn't install: No space left on device"
    assert ops.runtimes()[0]["installed"] is None


def test_an_archive_reaching_outside_its_folder_isnt_unpacked(tmp_path, monkeypatch):
    serve(monkeypatch, {"bad.tar.gz": archive("", {"top/../../escaped": (b"x", 0o644)})})
    ops = make_ops(tmp_path)
    from jig.operations import Unavailable

    with pytest.raises(Unavailable, match="Couldn't unpack"):
        asyncio.run(ops.install_runtime())
    assert not list(tmp_path.rglob("escaped"))
    assert ops.runtimes()[0]["installed"] is None


def test_on_windows_a_rename_is_tried_again_while_a_program_holds_the_folder(tmp_path, monkeypatch):
    install = sys.modules["jig.runtimes.install"]
    (tmp_path / "made").mkdir()
    (tmp_path / "llama.cpp").mkdir()
    real = install.Path.rename
    held = iter([True, True])

    def rename(self, to):
        if next(held, False):
            raise PermissionError(13, "The process cannot access the file")
        return real(self, to)

    monkeypatch.setattr(install.Path, "rename", rename)
    monkeypatch.setattr(install, "RENAME_WAIT", 0)
    with pytest.raises(PermissionError):  # Elsewhere it's what it seems, said at once.
        asyncio.run(install.replace(tmp_path / "llama.cpp", tmp_path / "made"))
    monkeypatch.setattr(install, "PLATFORM", "win32")
    asyncio.run(install.replace(tmp_path / "llama.cpp", tmp_path / "made"))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["llama.cpp"]


def zipped(files: dict[str, bytes], links: dict[str, str] | None = None) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
        for name, to in (links or {}).items():
            info = zipfile.ZipInfo(name)
            info.external_attr = (0o120777) << 16
            z.writestr(info, to)
    return out.getvalue()


def test_on_windows_its_zips_are_unpacked_and_its_server_is_an_exe(tmp_path, monkeypatch):
    monkeypatch.setattr(builds, "PLATFORM", "win32")
    serve(
        monkeypatch,
        {
            "llama.zip": zipped({"llama-server.exe": b"MZ", "ggml-cuda.dll": b"dll"}),
            "cudart.zip": zipped({"cudart64_13.dll": b"cuda"}),
        },
    )
    ops = make_ops(tmp_path)
    asyncio.run(ops.install_runtime())
    folder = tmp_path / "data/runtimes/llama.cpp"
    assert sorted(p.name for p in folder.iterdir()) == [
        "convert",
        "cudart64_13.dll",
        "ggml-cuda.dll",
        "llama-server.exe",
        "runtime.json",
    ]
    assert ops.runtime.server() == folder / "llama-server.exe"


@pytest.mark.parametrize(
    "bad",
    [
        zipped({"llama-server.exe": b"MZ", "../escaped": b"x"}),
        zipped({"llama-server.exe": b"MZ", "C:/escaped": b"x"}),
        zipped({"llama-server.exe": b"MZ"}, {"ggml.dll": "../../escaped"}),
    ],
)
def test_a_zip_reaching_outside_its_folder_or_with_a_link_isnt_unpacked(tmp_path, monkeypatch, bad):
    monkeypatch.setattr(builds, "PLATFORM", "win32")
    serve(monkeypatch, {"bad.zip": bad})
    ops = make_ops(tmp_path)
    from jig.operations import Unavailable

    with pytest.raises(Unavailable, match="Couldn't unpack"):
        asyncio.run(ops.install_runtime())
    assert not list(tmp_path.rglob("escaped")) and not list(tmp_path.rglob("ggml.dll"))
    assert ops.runtimes()[0]["installed"] is None


def test_the_endpoints_install_and_remove(tmp_path, monkeypatch):
    serve(monkeypatch, llama())
    with client(tmp_path) as c:
        before = c.get("/api/runtimes").json()["runtimes"][0]
        assert before["installed"] is None and before["recommended"]["build"] == "cpu"
        started = c.post("/api/runtimes/llama.cpp/install", json={}).json()
        assert started["installing"]["build"] == "cpu"
        for _ in range(100):
            if c.get("/api/runtimes").json()["runtimes"][0]["installed"]:
                break
            asyncio.run(asyncio.sleep(0.05))
        assert c.get("/api/runtimes").json()["runtimes"][0]["installed"]["build"] == builds.BUILD
        assert (
            c.post("/api/runtimes/llama.cpp/install", json={"build": "cuda-9"}).status_code == 400
        )
        assert c.post("/api/runtimes/llama.cpp/cancel").status_code == 400
        assert c.delete("/api/runtimes/llama.cpp").is_success
        assert c.delete("/api/runtimes/llama.cpp").status_code == 404
        assert c.get("/api/runtimes/nope").status_code in (404, 405)
