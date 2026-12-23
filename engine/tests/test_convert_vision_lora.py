"""A vision model's projector made beside it, and a LoRA adapter converted against its base
model's config (docs/ai/models/converting.md, #lora-adapters), from the files
folder and downloaded, by the stand-ins of `test_converting.py`."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from helpers import make_ops
from test_convert_downloads import a_repo, downloaded
from test_converting import installed, model_folder
from test_model_sources import make_gguf

from jig.operations import Invalid, NotFound, Unavailable
from jig.runtimes import converting

VISION = {
    "architectures": ["Qwen2_5_VLForConditionalGeneration"],
    "vision_config": {"depth": 32},
}
SMOLVLM = {
    "architectures": ["SmolVLMForConditionalGeneration"],
    "text_config": {"architectures": ["VLlama3ForCausalLM"]},
    "vision_config": {"hidden_size": 768},
}
ADAPTER = {
    "peft_type": "LORA",
    "lora_alpha": 16,
    "r": 8,
    "base_model_name_or_path": "Qwen/Qwen3-0.6B",
}
BASE = {"architectures": ["Qwen3ForCausalLM"], "hidden_size": 1024}
LLAMA_CPP = "data/runtimes/llama.cpp/convert"


def adapter_folder(tmp_path: Path, config: dict | None = None) -> Path:
    folder = tmp_path / "files/my-lora"
    folder.mkdir(parents=True)
    (folder / "adapter_config.json").write_text(json.dumps(config or ADAPTER))
    (folder / "adapter_model.safetensors").write_bytes(b"{}")
    return folder


def test_the_language_model_and_projector_are_found_as_the_converter_finds_them():
    assert converting.text_named(VISION) == "Qwen2_5_VLForConditionalGeneration"
    # SmolVLM's language model is converted as its text config names it.
    assert converting.text_named(SMOLVLM) == "VLlama3ForCausalLM"
    assert converting.sees(VISION) and converting.sees(SMOLVLM)
    assert not converting.sees({"architectures": ["Qwen3ForCausalLM"]})
    # The converter chooses by the vision config's own name, when it has one.
    named = {**VISION, "vision_config": {"architectures": ["NewVisionModel"]}}
    assert not converting.sees(named)
    # An audio model's projector isn't one that sees.
    assert not converting.sees({"architectures": ["Qwen2AudioForConditionalGeneration"]})
    # A text config's name is the converter's, unless the model's own is one it keeps.
    texted = {**VISION, "text_config": {"architectures": ["Qwen2ForCausalLM"]}}
    assert converting.text_named(texted) == "Qwen2ForCausalLM"
    kept = {**texted, "architectures": ["StepVLForConditionalGeneration"]}
    assert converting.text_named(kept) == "StepVLForConditionalGeneration"
    omni = {"architectures": ["X"], "thinker_config": {"text_config": {"architectures": ["Y"]}}}
    assert converting.text_named(omni) == "Y"


def test_a_vision_models_projector_is_made_beside_it(tmp_path):
    installed(tmp_path)
    folder = model_folder(tmp_path, "smolvlm")
    (folder / "config.json").write_text(json.dumps(SMOLVLM))
    ops = make_ops(tmp_path)
    seen: list[str] = []
    got = asyncio.run(
        ops.convert_model("smolvlm", "Q8_0", on_progress=lambda p: seen.append(p["step"]))
    )
    llm = tmp_path / "data/models/llm"
    assert sorted(p.name for p in llm.iterdir()) == [
        "smolvlm-Q8_0.gguf",
        "smolvlm-Q8_0.gguf.origin.json",
        "smolvlm-Q8_0.mmproj.gguf",
    ]
    assert (folder / "outtype-mmproj.gguf").read_text() == "f16"
    assert ops.runtime.projector(got["name"]) == llm / "smolvlm-Q8_0.mmproj.gguf"
    assert seen[-1] == "projector" and "quantize" in seen


@pytest.mark.parametrize("why", ["fails", "hears"])
def test_a_projector_that_cant_be_made_leaves_the_model_without_it(tmp_path, why):
    installed(tmp_path)
    folder = model_folder(tmp_path, "vl")
    (folder / "config.json").write_text(json.dumps(VISION))
    if why == "fails":
        (folder / "fail-mmproj").write_text("")
    else:
        hearing = {"general.architecture": "clip", "clip.has_audio_encoder": True}
        (tmp_path / LLAMA_CPP / "mmproj.gguf").write_bytes(make_gguf(hearing))
    ops = make_ops(tmp_path)
    got = asyncio.run(ops.convert_model("vl", "BF16"))
    assert ops.runtime.projector(got["name"]) is None
    assert not list((tmp_path / "data/models/llm").glob("*mmproj*"))
    said = "vision_config / audio_config" if why == "fails" else "for sound alone"
    assert any(said in str(e.get("message")) for e in ops.log.entries)


def test_stopped_while_its_projector_is_made_nothing_is_left(tmp_path):
    installed(tmp_path)
    folder = model_folder(tmp_path, "vl")
    (folder / "config.json").write_text(json.dumps(VISION))
    (folder / "wait-mmproj").write_text("")
    ops = make_ops(tmp_path)

    async def stop() -> None:
        task = asyncio.create_task(ops.convert_model("vl", "BF16"))
        while not (folder / "started").exists():
            await asyncio.sleep(0.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(asyncio.wait_for(stop(), 30))
    assert list((tmp_path / "data/models/llm").iterdir()) == []


def test_a_projector_left_by_another_conversion_isnt_put_beside_a_model(tmp_path):
    installed(tmp_path)
    model_folder(tmp_path, "text")
    llm = tmp_path / "data/models/llm"
    llm.mkdir(parents=True)
    (llm / "text-BF16.mmproj.gguf.part").write_bytes(b"old")
    ops = make_ops(tmp_path)
    got = asyncio.run(ops.convert_model("text", "BF16"))
    assert ops.runtime.projector(got["name"]) is None
    assert sorted(p.name for p in llm.iterdir()) == ["text-BF16.gguf", "text-BF16.gguf.origin.json"]


def test_a_lora_adapter_is_converted_against_its_bases_config(tmp_path):
    installed(tmp_path)
    folder = adapter_folder(tmp_path)
    base = model_folder(tmp_path, "Qwen3-0.6B")
    ops = make_ops(tmp_path)
    got = asyncio.run(ops.convert_model("my-lora", base="Qwen3-0.6B"))
    assert got["name"] == "my-lora-F16"
    llm = tmp_path / "data/models/llm"
    assert sorted(p.name for p in llm.iterdir()) == [
        "my-lora-F16.gguf",
        "my-lora-F16.gguf.origin.json",
    ]
    assert (folder / "outtype-adapter.gguf").read_text() == "f16"
    # Its base's config alone, not its weights, and nothing left of it after.
    assert (tmp_path / LLAMA_CPP / "base").read_text() == "config.json"
    assert (base / "model.safetensors").exists() and not list(
        (tmp_path / "data/tmp").glob("base-*")
    )
    models = asyncio.run(ops.local_models())["models"]
    assert [m["name"] for m in models] == ["my-lora-F16"]
    asyncio.run(ops.convert_model("my-lora", "q8_0", base="Qwen3-0.6B"))
    assert (folder / "outtype-adapter.gguf").read_text() == "q8_0"


def test_an_adapters_base_is_read_from_the_hub_when_not_given(tmp_path, monkeypatch):
    h = a_repo(monkeypatch, {})
    h.files["Qwen/Qwen3-0.6B"] = {
        "config.json": json.dumps(BASE).encode(),
        "model.safetensors": b"\0" * 9000,
    }
    installed(tmp_path)
    adapter_folder(tmp_path)
    ops = make_ops(tmp_path)
    asyncio.run(ops.convert_model("my-lora", "BF16"))
    assert ops.runtime.model("my-lora-BF16") is not None
    assert downloaded(h) == ["config.json"]


@pytest.mark.parametrize(
    ("config", "quantization", "error", "said"),
    [
        (ADAPTER, "Q4_K_M", Invalid, "made F32, F16, BF16, Q8_0: there's no Q4_K_M"),
        ({**ADAPTER, "peft_type": "IA3"}, "", Invalid, "the kind IA3"),
        ({**ADAPTER, "lora_alpha": None}, "", Invalid, "has no lora_alpha"),
        ({**ADAPTER, "base_model_name_or_path": "/work/base"}, "", Invalid, "isn't a repository"),
        ({**ADAPTER, "base_model_name_or_path": "o/gone"}, "", Unavailable, "config can't be read"),
    ],
)
def test_an_adapter_that_cant_be_converted_says_why(
    tmp_path, monkeypatch, config, quantization, error, said
):
    a_repo(monkeypatch, {})
    installed(tmp_path)
    adapter_folder(tmp_path, config)
    ops = make_ops(tmp_path)
    with pytest.raises(error, match=said):
        asyncio.run(ops.convert_model("my-lora", quantization))
    if error is Unavailable:  # a base given isn't asked of the hub
        with pytest.raises(NotFound, match="no folder nowhere"):
            asyncio.run(ops.convert_model("my-lora", base="nowhere"))
    assert list((tmp_path / "data/models/llm").iterdir()) == []


def test_download_and_convert_offers_and_makes_an_adapter(tmp_path, monkeypatch):
    h = a_repo(monkeypatch, {})
    h.files["o/my-lora"] = {
        "adapter_config.json": json.dumps(ADAPTER).encode(),
        "adapter_model.safetensors": b"{}" + b"\0" * 700,
        "README.md": b"# a LoRA",
    }
    h.files["Qwen/Qwen3-0.6B"] = {"config.json": json.dumps(BASE).encode()}
    installed(tmp_path)
    ops = make_ops(tmp_path)
    c = asyncio.run(ops.browse_models("hf.co/o/my-lora"))["convert"]
    assert c["adapter"] == {"base": "Qwen/Qwen3-0.6B"} and c["error"] is None
    assert c["architecture"] == "Qwen3ForCausalLM" and c["default"] == "F16"
    assert [q["name"] for q in c["quantizations"]] == ["F32", "F16", "BF16", "Q8_0"]
    with pytest.raises(Invalid, match="no Q4_K_M"):
        asyncio.run(ops.start_model_download("hf.co/o/my-lora", "Q4_K_M"))
    got = asyncio.run(ops.pull_model("hf.co/o/my-lora"))
    assert got["name"] == "my-lora-F16" and ops.runtime.model("my-lora-F16") is not None
    assert (tmp_path / LLAMA_CPP / "base").read_text() == "config.json"
    assert "README.md" not in downloaded(h)


def test_download_and_convert_makes_a_vision_models_projector(tmp_path, monkeypatch):
    h = a_repo(monkeypatch, {})
    h.files["o/vl"] = {
        "config.json": json.dumps(VISION).encode(),
        "preprocessor_config.json": b'{"image_mean": [0.5]}',
        "model.safetensors": b"{}" + b"\0" * 900,
        "tokenizer.json": b"{}",
    }
    installed(tmp_path)
    ops = make_ops(tmp_path)
    c = asyncio.run(ops.browse_models("hf.co/o/vl"))["convert"]
    assert c["sees"] and c["adapter"] is None
    got = asyncio.run(ops.pull_model("hf.co/o/vl", "Q4_K_M"))
    assert ops.runtime.projector(got["name"]) is not None
    assert "preprocessor_config.json" in downloaded(h)
