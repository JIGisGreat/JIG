"""A language model in safetensors downloaded and converted (docs/ai/models/converting.md):
a repository's offer read before anything's downloaded, the files converting needs
downloaded as models are, converted by the stand-ins of `test_converting.py`, and the download
deleted; its own code only when it's allowed, and what fails or stops going on."""

from __future__ import annotations

import asyncio
import json

import pytest
from helpers import make_ops
from model_hub import a_hub
from test_converting import installed

from jig.operations import Invalid, Unavailable
from jig.runtimes import convert_main, converting

REPO = "o/Qwen3-0.6B"
CONFIG = {"architectures": ["Qwen3ForCausalLM"], "model_type": "qwen3"}


def files(config: dict | None = None, more: dict[str, bytes] | None = None) -> dict[str, bytes]:
    """A repository of a language model in safetensors, two shards by its index, with Mistral's
    copy beside them, which isn't downloaded, nor anything else it has."""
    index = {"weight_map": {"a": "model-00001-of-00002.safetensors"}}
    index["weight_map"]["b"] = "model-00002-of-00002.safetensors"
    return {
        "config.json": json.dumps(config or CONFIG).encode(),
        "model.safetensors.index.json": json.dumps(index).encode(),
        "model-00001-of-00002.safetensors": b"{}" + b"\0" * 1000,
        "model-00002-of-00002.safetensors": b"{}" + b"\0" * 500,
        "consolidated.safetensors": b"\0" * 3000,
        "tokenizer.json": b"{}",
        "tokenizer_config.json": b'{"chat_template": "{{ messages }}"}',
        "README.md": b"# Qwen3",
        "pytorch_model.bin": b"\0" * 2000,
        "onnx/model.onnx": b"\0" * 10,
        **(more or {}),
    }


def a_repo(monkeypatch, repo_files: dict[str, bytes]):
    h = a_hub(monkeypatch)
    h.files[REPO] = repo_files
    return h


def downloaded(h) -> list[str]:
    return [r.url.path.rsplit("/", 1)[-1] for r in h.seen if "/resolve/" in r.url.path]


def test_a_repository_of_safetensors_offers_converting(tmp_path, monkeypatch):
    a_repo(monkeypatch, files())
    ops = make_ops(tmp_path)
    got = asyncio.run(ops.browse_models(f"hf.co/{REPO}"))
    c = got["convert"]
    assert got["models"] == [] and got["images"] == []
    assert c["name"] == "Qwen3-0.6B" and c["architecture"] == "Qwen3ForCausalLM"
    assert c["error"] is None and not c["own_code"] and c["default"] == "Q4_K_M"
    # Its shards, config, index and tokenizer: not Mistral's copy, the README or other formats.
    assert c["files"] == 6 and c["size"] == 1002 + 502 + sum(
        len(v) for k, v in files().items() if k.endswith(".json")
    )
    q = {x["name"]: x for x in c["quantizations"]}
    assert q["IQ2_M"]["imatrix"] and not q["Q4_K_M"]["imatrix"]
    assert not q["Q4_K_M"]["have"] and not q["Q4_K_M"]["downloading"]


def test_one_llama_cpp_cant_convert_says_so(tmp_path, monkeypatch):
    repo = files({"architectures": ["NewForCausalLM"]})
    del repo["consolidated.safetensors"]  # which may be an image model's file
    a_repo(monkeypatch, repo)
    ops = make_ops(tmp_path)
    c = asyncio.run(ops.browse_models(f"hf.co/{REPO}"))["convert"]
    assert "doesn't convert NewForCausalLM" in c["error"]
    with pytest.raises(Invalid, match="doesn't convert NewForCausalLM"):
        asyncio.run(ops.start_model_download(f"hf.co/{REPO}"))
    # Without an architecture, it isn't a language model: its files may be an image model's.
    a_repo(monkeypatch, files({"_class_name": "AutoencoderKL"}))
    got = asyncio.run(ops.browse_models(f"hf.co/{REPO}"))
    assert got.get("convert") is None and got["images"]


def test_download_and_convert_makes_one_of_jigs_models(tmp_path, monkeypatch):
    h = a_repo(monkeypatch, files())
    installed(tmp_path)
    ops = make_ops(tmp_path)
    seen: list[dict] = []
    ops.listeners.add(seen.append)
    got = asyncio.run(ops.pull_model(f"hf.co/{REPO}", "q8_0"))
    assert got["name"] == "Qwen3-0.6B-Q8_0"
    assert [e["finished"] for e in seen if "finished" in e] == ["download"]
    llm = tmp_path / "data/models/llm"
    # What it was converted from is gone, and its note; the model is there, with where it's from.
    assert sorted(p.name for p in llm.iterdir()) == [
        "Qwen3-0.6B-Q8_0.gguf",
        "Qwen3-0.6B-Q8_0.gguf.origin.json",
    ]
    assert sorted(downloaded(h)) == sorted(
        ["config.json", "model.safetensors.index.json", "tokenizer.json"]
        + ["tokenizer_config.json", "model-00001-of-00002.safetensors"]
        + ["model-00002-of-00002.safetensors"]
        # The config read to offer it, and the index.
        + ["config.json", "model.safetensors.index.json"]
    )
    origin = json.loads((llm / "Qwen3-0.6B-Q8_0.gguf.origin.json").read_text())
    assert origin["how"] == "converted" and origin["source"] == f"hf.co/{REPO}"
    assert {f["path"] for f in origin["files"]} >= {"config.json", "tokenizer.json"}
    assert all(f["sha256"] for f in origin["files"])
    assert asyncio.run(ops.local_models())["downloads"] == []
    # Offered again, it's had; downloading it again is refused.
    q = asyncio.run(ops.browse_models(f"hf.co/{REPO}"))["convert"]["quantizations"]
    assert next(x for x in q if x["name"] == "Q8_0")["have"]
    with pytest.raises(Invalid, match="already a model Qwen3-0.6B-Q8_0"):
        asyncio.run(ops.start_model_download(f"hf.co/{REPO}", "Q8_0"))


def test_its_own_code_is_downloaded_and_run_only_when_allowed(tmp_path, monkeypatch):
    own = {"auto_map": {"AutoTokenizer": ["tok.MyTokenizer", None]}}
    h = a_repo(monkeypatch, files(more={"tokenizer_config.json": json.dumps(own).encode()}))
    h.files[REPO]["tok.py"] = b"raise SystemExit('ran')"
    installed(tmp_path)
    ops = make_ops(tmp_path)
    c = asyncio.run(ops.browse_models(f"hf.co/{REPO}"))["convert"]
    assert c["own_code"] and c["code"] == ["tok.py"]
    ran: list[bool] = []
    convert = converting.convert

    async def told(*args, **kwargs):
        ran.append(args[7] if len(args) > 7 else kwargs.get("own_code", False))
        return await convert(*args, **kwargs)

    monkeypatch.setattr(converting, "convert", told)
    listed = tmp_path / "data/runtimes/llama.cpp/convert/listed"
    # Not allowed (as Pull Model never is): its code isn't downloaded, nor run.
    asyncio.run(ops.pull_model(f"hf.co/{REPO}", "BF16"))
    assert ran == [False] and "tok.py" not in listed.read_text()
    assert "tok.py" not in downloaded(h)

    async def allowed():
        status = await ops.start_model_download(f"hf.co/{REPO}", "F16", own_code=True)
        await ops._downloaded(status["name"], None)

    asyncio.run(allowed())
    assert ran == [False, True] and "tok.py" in listed.read_text()


def test_the_converter_failing_keeps_the_download_to_go_on(tmp_path, monkeypatch):
    h = a_repo(monkeypatch, files(more={"fail.txt": b"ValueError: Can not map tensor 'x'"}))
    installed(tmp_path)
    ops = make_ops(tmp_path)
    with pytest.raises(Unavailable, match="converter failed: ValueError: Can not map"):
        asyncio.run(ops.pull_model(f"hf.co/{REPO}"))
    llm = tmp_path / "data/models/llm"
    kept = llm / "Qwen3-0.6B-Q4_K_M.convert"
    listed = asyncio.run(ops.local_models())["downloads"]
    assert [d["name"] for d in listed] == ["Qwen3-0.6B-Q4_K_M"] and not listed[0]["running"]
    assert "Can not map" in listed[0]["error"]
    # Gone on with, its files aren't downloaded again.
    (kept / "fail.txt").write_text("")
    before = len(downloaded(h))

    async def resume():
        ops.resume_model_download("Qwen3-0.6B-Q4_K_M")
        await ops._downloaded("Qwen3-0.6B-Q4_K_M", None)

    asyncio.run(resume())
    assert len(downloaded(h)) == before and not kept.exists()
    assert ops.runtime.model("Qwen3-0.6B-Q4_K_M") is not None


def test_pull_model_goes_on_with_one_begun(tmp_path, monkeypatch):
    """As a model's download: one that failed is gone on with, and one going is waited on."""
    h = a_repo(monkeypatch, files(more={"fail.txt": b"ValueError: no"}))
    installed(tmp_path)
    ops = make_ops(tmp_path)
    with pytest.raises(Unavailable):
        asyncio.run(ops.pull_model(f"hf.co/{REPO}"))
    kept = tmp_path / "data/models/llm/Qwen3-0.6B-Q4_K_M.convert"
    (kept / "fail.txt").write_text("")
    shards = downloaded(h).count("model-00001-of-00002.safetensors")
    got = asyncio.run(ops.pull_model(f"hf.co/{REPO}"))
    assert got["name"] == "Qwen3-0.6B-Q4_K_M" and not kept.exists()
    assert downloaded(h).count("model-00001-of-00002.safetensors") == shards


def test_a_download_is_waited_on_and_discarded_while_its_converting(tmp_path, monkeypatch):
    a_repo(monkeypatch, files(more={"fail.txt": b"wait"}))
    installed(tmp_path)
    ops = make_ops(tmp_path)
    name = "Qwen3-0.6B-Q4_K_M"
    started = tmp_path / f"data/models/llm/{name}.convert/started"

    async def discard() -> None:
        await ops.start_model_download(f"hf.co/{REPO}")
        while not started.exists():
            await asyncio.sleep(0.05)
        again = await ops.start_model_download(f"hf.co/{REPO}")
        assert again["name"] == name and again["running"]
        await ops.discard_model_download(name)
        assert not ops._conversions()

    asyncio.run(asyncio.wait_for(discard(), 30))
    assert list((tmp_path / "data/models/llm").iterdir()) == []
    assert asyncio.run(ops.local_models())["downloads"] == []


def test_a_download_to_convert_is_discarded_with_its_files(tmp_path, monkeypatch):
    a_repo(monkeypatch, files(more={"fail.txt": b"ValueError: no"}))
    installed(tmp_path)
    ops = make_ops(tmp_path)
    with pytest.raises(Unavailable):
        asyncio.run(ops.pull_model(f"hf.co/{REPO}"))
    asyncio.run(ops.discard_model_download("Qwen3-0.6B-Q4_K_M"))
    assert list((tmp_path / "data/models/llm").iterdir()) == []


def test_converting_needs_its_programs_before_downloading(tmp_path, monkeypatch):
    h = a_repo(monkeypatch, files())
    ops = make_ops(tmp_path)
    with pytest.raises(Unavailable, match="needs llama.cpp"):
        asyncio.run(ops.start_model_download(f"hf.co/{REPO}"))
    with pytest.raises(Invalid, match="needs an importance matrix"):
        asyncio.run(ops.start_model_download(f"hf.co/{REPO}", "IQ1_S"))
    assert "model-00001-of-00002.safetensors" not in downloaded(h)


def test_a_models_own_code_is_refused_unless_transformers_has_its_class():
    def resolve(trust_remote_code, model_name, has_local_code, has_remote_code, error=None):
        raise AssertionError("asked")

    untrusting = convert_main._untrusting(resolve)
    assert untrusting(True, "m", True, True) is False  # transformers' own class
    assert untrusting(True, "m", has_local_code=True, has_remote_code=False) is False
    with pytest.raises(RuntimeError, match=convert_main.REFUSED):
        untrusting(True, "m", False, True)
