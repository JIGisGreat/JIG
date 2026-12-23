"""Converting a language model from safetensors (docs/ai/models/converting.md):
the quantizations, a model's folder checked, and Convert Model making one of JIG's models with
stand-ins for llama.cpp's converter and llama-quantize, run as the real ones are: the converter
by `convert_main.py` in the image runtime's Python (this Python, here), llama-quantize as the
build's program."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest
from helpers import make_ops
from test_model_sources import QWEN, make_gguf

from jig.operations import Invalid, NotFound, Unavailable
from jig.runtimes import architectures, builds, converting

# The converter's stand-in: it writes the GGUF file it's given (`made.gguf` beside it, or
# `mmproj.gguf` for `--mmproj`, and the LoRA converter's `adapter.gguf`) where it's told, saying
# how far it's got as tqdm does, or fails as the model folder's `fail` (or `fail.txt`, or
# `fail-mmproj` for a projector) says, unless it's empty, or waits as `wait-mmproj` says; what the
# folder held is kept beside it, in `listed`, its arguments in `args` and its variables' names in
# `env`.
CONVERTER = """
import os, pathlib, shutil, sys, time
args = sys.argv[1:]
lora = sys.argv[0].endswith("convert_lora_to_gguf.py")
model, out = pathlib.Path(args[-1] if lora else args[0]), args[args.index("--outfile") + 1]
here = pathlib.Path(__file__).parent
(here / "listed").write_text("\\n".join(sorted(p.name for p in model.iterdir())))
(here / "args").write_text("\\n".join(args))
(here / "env").write_text("\\n".join(sorted(os.environ)))
if "--base" in args:
    base = pathlib.Path(args[args.index("--base") + 1])
    (here / "base").write_text("\\n".join(sorted(p.name for p in base.iterdir())))
made = "adapter.gguf" if lora else "mmproj.gguf" if "--mmproj" in args else "made.gguf"
if "--mmproj" in args and (model / "wait-mmproj").exists():
    (model / "started").write_text("")
    time.sleep(60)
if "--mmproj" in args and (model / "fail-mmproj").exists():
    print("ValueError: vision_config / audio_config not found in hparams", flush=True)
    sys.exit(1)
fail = next((f for f in (model / "fail", model / "fail.txt") if f.exists()), model / "fail")
if fail.exists() and fail.read_text():
    print(fail.read_text(), flush=True)
    if "wait" in fail.read_text():
        (model / "started").write_text("")
        time.sleep(60)
    sys.exit(1)
(model / ("outtype-" + made)).write_text(args[args.index("--outtype") + 1])
if made == "made.gguf":
    (model / "outtype").write_text(args[args.index("--outtype") + 1])
sys.stderr.write("Writing:  50%|#    | 1/2\\rWriting: 100%|#####| 2/2\\n")
shutil.copyfile(here / made, out)
"""
# llama-quantize's: the file copied, a line for each tensor.
QUANTIZE = """#!PYTHON
import shutil, sys
for i in (1, 2):
    print(f"[ {i}/ 2] blk.{i}.weight - converting to q4_K .. size = 1 MiB -> 0.3 MiB")
shutil.copyfile(sys.argv[1], sys.argv[2])
"""


def installed(tmp_path: Path, made: dict | None = None) -> None:
    """llama.cpp with the stand-ins, and PyTorch whose Python is this one."""
    llama = tmp_path / "data/runtimes/llama.cpp"
    (llama / "convert").mkdir(parents=True)
    (llama / builds.server()).write_text("")
    (llama / "runtime.json").write_text(json.dumps({"build": builds.BUILD, "label": "CPU"}))
    (llama / "convert/convert_hf_to_gguf.py").write_text(CONVERTER)
    (llama / "convert/convert_lora_to_gguf.py").write_text(CONVERTER)
    (llama / "convert/made.gguf").write_bytes(make_gguf(made or QWEN))
    seeing = {"general.architecture": "clip", "general.type": "mmproj"}
    (llama / "convert/mmproj.gguf").write_bytes(
        make_gguf(seeing | {"clip.has_vision_encoder": True})
    )
    adapter = {"general.architecture": "qwen3", "general.type": "adapter", "adapter.type": "lora"}
    (llama / "convert/adapter.gguf").write_bytes(make_gguf(adapter))
    quantize = llama / builds.quantizer()
    quantize.write_text(QUANTIZE.replace("PYTHON", sys.executable))
    quantize.chmod(0o755)
    pytorch = tmp_path / "data/runtimes/pytorch"
    (pytorch / "bin").mkdir(parents=True)
    (pytorch / "bin/python").symlink_to(sys.executable)
    (pytorch / "runtime.json").write_text(json.dumps({"build": "2", "label": "CPU"}))


def model_folder(tmp_path: Path, name: str = "Qwen3-0.6B", arch: str = "Qwen3ForCausalLM") -> Path:
    folder = tmp_path / "files" / name
    folder.mkdir(parents=True)
    (folder / "config.json").write_text(json.dumps({"architectures": [arch]}))
    (folder / "model.safetensors").write_bytes(b"{}")
    return folder


def test_the_quantizations_are_llama_quantizes():
    assert converting.QUANTIZATIONS_BUILD == builds.BUILD
    assert converting.quantization("").name == "Q4_K_M" == converting.quantization("q4_k_m").name
    assert {"Q8_0", "BF16", "F16", "F32", "IQ4_XS"} <= set(converting.QUANTIZATIONS)
    # Aliases and COPY aren't offered.
    assert not {"Q4_K", "COPY"} & set(converting.QUANTIZATIONS)
    with pytest.raises(converting.ConvertError, match="no quantization 'Q9'.*Q4_K_M"):
        converting.quantization("Q9")
    needing = {q for q, t in converting.QUANTIZATIONS.items() if t.imatrix}
    assert needing == {"IQ1_S", "IQ1_M", "IQ2_XXS", "IQ2_XS", "IQ2_S", "IQ2_M", "IQ3_XXS", "Q2_K_S"}
    with pytest.raises(converting.ConvertError, match="IQ2_M needs an importance matrix"):
        converting.quantization("iq2_m")
    # Those only for some models say so, and are made when asked.
    meant = {q: t.meant for q, t in converting.QUANTIZATIONS.items() if t.meant}
    assert meant == converting.MEANT and converting.quantization("tq1_0").meant == "low-bit"


def test_every_model_converted_is_one_llama_cpp_runs():
    assert architectures.converted_to("Qwen3ForCausalLM") == "qwen3"
    assert all(architectures.loads(a) for a in architectures.CONVERTED.values())


@pytest.mark.parametrize(
    ("change", "said"),
    [
        (lambda f: (f / "config.json").unlink(), "has no config.json"),
        (lambda f: (f / "config.json").write_text("{"), "config.json can't be read"),
        (lambda f: (f / "config.json").write_text("{}"), "names no architecture"),
        (lambda f: (f / "model.safetensors").unlink(), "has no safetensors files"),
        (
            lambda f: (f / "config.json").write_text('{"architectures": ["NewForCausalLM"]}'),
            "doesn't convert NewForCausalLM models",
        ),
    ],
)
def test_a_folder_that_cant_be_converted_says_why(tmp_path, change, said):
    folder = model_folder(tmp_path)
    assert converting.architecture(folder) == "Qwen3ForCausalLM"
    change(folder)
    with pytest.raises(converting.ConvertError, match=said):
        converting.architecture(folder)


def test_one_llama_cpp_doesnt_run_is_refused_before_converting(tmp_path, monkeypatch):
    monkeypatch.setitem(architectures.CONVERTED, "Qwen3ForCausalLM", "qwen9")
    with pytest.raises(converting.ConvertError, match="doesn't run Qwen3ForCausalLM"):
        converting.architecture(model_folder(tmp_path))


def test_convert_model_makes_one_of_jigs_models_quantized(tmp_path):
    installed(tmp_path)
    folder = model_folder(tmp_path)
    ops = make_ops(tmp_path)
    seen: list[dict] = []
    told: list[dict] = []
    ops.listeners.add(told.append)
    got = asyncio.run(ops.convert_model("Qwen3-0.6B", "q4_k_m", on_progress=seen.append))
    assert got["name"] == "Qwen3-0.6B-Q4_K_M" and got["value"] == "jig:Qwen3-0.6B-Q4_K_M"
    assert [e["finished"] for e in told if "finished" in e] == ["conversion"]
    llm = tmp_path / "data/models/llm"
    # The converter's BF16 file is gone; the quantized one is there, with where it came from.
    assert sorted(p.name for p in llm.iterdir()) == [
        "Qwen3-0.6B-Q4_K_M.gguf",
        "Qwen3-0.6B-Q4_K_M.gguf.origin.json",
    ]
    assert (folder / "outtype").read_text() == "bf16"
    origin = json.loads((llm / "Qwen3-0.6B-Q4_K_M.gguf.origin.json").read_text())
    assert origin["how"] == "converted" and origin["source"] == "Qwen3-0.6B"
    steps = [(p["step"], p["done"]) for p in seen]
    assert steps[0] == ("convert", None) and ("convert", 0.5) in steps and ("convert", 1.0) in steps
    assert steps[-1] == ("quantize", 1.0)
    assert [m["name"] for m in asyncio.run(ops.local_models())["models"]] == [got["name"]]
    # Its name is taken now.
    with pytest.raises(Invalid, match="already a model Qwen3-0.6B-Q4_K_M"):
        asyncio.run(ops.convert_model("Qwen3-0.6B", "Q4_K_M"))


def test_bf16_is_the_converters_own_named_as_asked(tmp_path):
    installed(tmp_path)
    folder = model_folder(tmp_path)
    (tmp_path / "data/runtimes/llama.cpp" / builds.quantizer()).unlink()  # not needed
    ops = make_ops(tmp_path)
    got = asyncio.run(ops.convert_model("Qwen3-0.6B", "BF16", "mine"))
    assert got["name"] == "mine" and (folder / "outtype").read_text() == "bf16"
    assert (tmp_path / "data/models/llm/mine.gguf").read_bytes() == make_gguf(QWEN)


def test_what_it_needs_is_said(tmp_path):
    folder = model_folder(tmp_path)
    ops = make_ops(tmp_path)
    with pytest.raises(NotFound, match="no folder elsewhere"):
        asyncio.run(ops.convert_model("elsewhere"))
    with pytest.raises(Invalid, match="needs an importance matrix"):
        asyncio.run(ops.convert_model("Qwen3-0.6B", "IQ1_S"))
    with pytest.raises(Unavailable, match="needs llama.cpp: install it"):
        asyncio.run(ops.convert_model("Qwen3-0.6B"))
    installed(tmp_path)
    (tmp_path / "data/runtimes/llama.cpp/convert/convert_hf_to_gguf.py").unlink()
    with pytest.raises(Unavailable, match="update llama.cpp"):
        asyncio.run(ops.convert_model("Qwen3-0.6B"))
    (tmp_path / "data/runtimes/llama.cpp/convert/convert_hf_to_gguf.py").write_text(CONVERTER)
    (tmp_path / "data/runtimes/pytorch/runtime.json").unlink()
    with pytest.raises(Unavailable, match="needs PyTorch"):
        asyncio.run(ops.convert_model("Qwen3-0.6B"))
    (tmp_path / "data/runtimes/pytorch/runtime.json").write_text("{}")
    for bad in ("a/b", ".hidden"):
        with pytest.raises(Invalid, match="isn't a model's name"):
            asyncio.run(ops.convert_model("Qwen3-0.6B", name=bad))
    assert not (folder / "outtype").exists()


@pytest.mark.parametrize(
    ("said", "error"),
    [
        ("ModuleNotFoundError: No module named 'sentencepiece'", "needs sentencepiece.*update"),
        (f"RuntimeError: {converting.REFUSED}", "loaded by its own code"),
        ("ValueError: Can not map tensor 'x'", "converter failed: ValueError: Can not map"),
    ],
)
def test_the_converter_failing_says_why_and_leaves_nothing(tmp_path, said, error):
    installed(tmp_path)
    folder = model_folder(tmp_path)
    (folder / "fail").write_text(f"Traceback (most recent call last):\n{said}")
    ops = make_ops(tmp_path)
    with pytest.raises(Unavailable, match=error):
        asyncio.run(ops.convert_model("Qwen3-0.6B"))
    assert list((tmp_path / "data/models/llm").iterdir()) == []


def test_a_file_llama_cpp_doesnt_run_is_deleted(tmp_path):
    installed(tmp_path, {**QWEN, "general.architecture": "qwen9"})
    model_folder(tmp_path)
    ops = make_ops(tmp_path)
    with pytest.raises(Unavailable, match="doesn't run qwen9 models"):
        asyncio.run(ops.convert_model("Qwen3-0.6B"))
    assert list((tmp_path / "data/models/llm").iterdir()) == []


def test_stopped_its_programs_are_and_its_files_deleted(tmp_path):
    installed(tmp_path)
    folder = model_folder(tmp_path)
    (folder / "fail").write_text("wait")
    ops = make_ops(tmp_path)

    async def stop() -> None:
        task = asyncio.create_task(ops.convert_model("Qwen3-0.6B"))
        while not (folder / "started").exists():
            await asyncio.sleep(0.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        # The name is free again, and nothing's left.
        assert not ops._conversions()

    asyncio.run(asyncio.wait_for(stop(), 30))
    assert list((tmp_path / "data/models/llm").iterdir()) == []
    assert not any((tmp_path / "data/tmp").glob("convert-*"))


def test_a_name_the_converter_would_read_as_a_template_is_refused(tmp_path):
    """It fills `{...}` in the name it's given, so its file would be put elsewhere."""
    installed(tmp_path)
    model_folder(tmp_path)
    ops = make_ops(tmp_path)
    with pytest.raises(Invalid, match="isn't a model's name"):
        asyncio.run(ops.convert_model("Qwen3-0.6B", name="m{}"))
    assert list((tmp_path / "data/models/llm").iterdir()) == []


def test_the_converter_is_given_none_of_the_users_variables(tmp_path, monkeypatch):
    installed(tmp_path)
    model_folder(tmp_path)
    ops = make_ops(tmp_path)
    secret = {"OPENAI_API_KEY": "sk", "HF_TOKEN": "hf", "PATH": "/bin", "LC_ALL": "C"}
    monkeypatch.setattr(ops, "environ", lambda: secret)
    asyncio.run(ops.convert_model("Qwen3-0.6B", "BF16"))
    names = (tmp_path / "data/runtimes/llama.cpp/convert/env").read_text().split()
    assert {"PATH", "LC_ALL", "HOME", "HF_HOME", "HF_HUB_OFFLINE"} <= set(names)
    assert not {"OPENAI_API_KEY", "HF_TOKEN"} & set(names)
