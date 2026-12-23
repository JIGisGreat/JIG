"""llama.cpp's converter (docs/ai/models/converting.md): what it converts, and
its scripts kept of the release's source beside the build as it's installed. Installing the
build itself is `test_runtimes.py`'s."""

from __future__ import annotations

import asyncio

import pytest
from helpers import make_ops
from test_runtimes import archive, llama, serve, source

from jig.runtimes import architectures


def test_the_converter_knows_its_models_by_their_config():
    assert architectures.converts("Qwen3ForCausalLM") and architectures.converts("LlamaForCausalLM")
    assert architectures.projects("Qwen2_5_VLForConditionalGeneration")
    assert not architectures.converts("Qwen2_5_VLVisionModel") and not architectures.converts("")
    # Named in its list of language models, but with no class to convert one.
    assert not architectures.converts("GraniteSpeechForConditionalGeneration")


def test_the_converter_is_kept_of_the_source_beside_the_build(tmp_path, monkeypatch):
    """Its scripts, the package they import, their `gguf` and the licence, and nothing else."""
    serve(monkeypatch, llama())
    ops = make_ops(tmp_path)
    asyncio.run(ops.install_runtime())
    convert = tmp_path / "data/runtimes/llama.cpp/convert"
    assert sorted(p.name for p in convert.iterdir()) == [
        "LICENSE",
        "conversion",
        "convert_hf_to_gguf.py",
        "convert_lora_to_gguf.py",
        "gguf-py",
    ]
    assert (convert / "gguf-py/gguf/__init__.py").is_file()
    assert ops.runtimes()[0]["update"] is False


def test_a_build_installed_without_its_converter_is_offered_again(tmp_path, monkeypatch):
    serve(monkeypatch, llama())
    ops = make_ops(tmp_path)
    asyncio.run(ops.install_runtime())
    folder = tmp_path / "data/runtimes/llama.cpp"
    for p in sorted((folder / "convert").rglob("*"), reverse=True):
        p.rmdir() if p.is_dir() else p.unlink()
    (folder / "convert").rmdir()
    assert ops.runtimes()[0]["update"] is True


@pytest.mark.parametrize(
    "code",
    [
        source({"LICENSE": b"MIT"}),
        archive("", {"a/convert_hf_to_gguf.py": (b"", 0o644), "b/x": (b"", 0o644)}),
        archive(
            "top",
            {"conversion/../../escaped": (b"x", 0o644), "convert_hf_to_gguf.py": (b"", 0o644)},
        ),
        None,  # not what was released
    ],
)
def test_a_source_that_cant_be_had_leaves_the_build_installed_without_it(
    tmp_path, monkeypatch, code
):
    """The source is the converter's alone, so the build is installed, offered Update, and
    nothing reaches outside it."""
    parts = llama()
    serve(monkeypatch, parts, code)
    if code is None:
        parts["source.tar.gz"] = source({"convert_hf_to_gguf.py": b"changed"})
    ops = make_ops(tmp_path)
    asyncio.run(ops.install_runtime())
    folder = tmp_path / "data/runtimes/llama.cpp"
    assert (folder / "llama-server").is_file() and not (folder / "convert").exists()
    assert not list(tmp_path.rglob("escaped"))
    r = ops.runtimes()[0]
    assert r["installed"]["label"] == "CPU" and r["update"] is True and r["error"] is None
    said = "checksum" if code is None else "Couldn't unpack"
    assert any(
        "without its converter" in str(e["message"]) and said in str(e["message"])
        for e in ops.log.entries
    )
    assert [p.name for p in folder.parent.iterdir()] == ["llama.cpp"]
